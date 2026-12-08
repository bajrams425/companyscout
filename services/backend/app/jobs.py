import ctypes
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from datetime import timedelta
from pathlib import Path
import psutil
from redis import Redis
from rq import Queue
from rq.serializers import JSONSerializer
from sqlalchemy import select, text, func
from .config import settings
from .db import DB, engine, Run, Candidate, Company, Snapshot, Export, now
from .sources import resolve_release, taxonomy
from .discovery import import_csv
from .candidates import merge_candidates, priority, priority_details, website_info, source_ids,saved_order
from .extraction import extract, identity_key,EXTRACTOR_VERSION
from .privacy import privacy_lock, fingerprint, suppressed, scrub
from .exporting import generate_export
from .request_budget import charged,recover_inflight


def queue():
    return Queue('research',connection=Redis.from_url(settings.valkey_url),serializer=JSONSerializer)


def enqueue(run):
    job_id=f'{run.id}-{run.generation}'
    queue().enqueue('app.jobs.execute',run.id,run.generation,job_id=job_id,job_timeout=settings.run_seconds+120,result_ttl=86400,failure_ttl=604800)
    return job_id


class Cancelled(Exception): pass


def child_setup():
    # Linux parent-death signal also kills the crawler if RQ's workhorse is SIGKILLed.
    parent=os.getppid()
    ctypes.CDLL(None).prctl(1,signal.SIGKILL)
    if os.getppid()!=parent: os.kill(os.getpid(),signal.SIGKILL)


def terminate(proc):
    if proc.poll() is None:
        try: os.killpg(proc.pid,signal.SIGTERM)
        except ProcessLookupError: pass
        try: proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            try: os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError: pass
            proc.wait(timeout=5)


def child(module,args,run_id,seconds,memory_mb,temp_dir):
    proc=subprocess.Popen([sys.executable,'-m',module,*map(str,args)],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,start_new_session=True,preexec_fn=child_setup)
    started=time.monotonic();peak=0;parent_peak=0;cpu=0
    try:
        while proc.poll() is None:
            with DB() as db:
                run=db.get(Run,run_id)
                if run.cancel_requested or run.status!='running': raise Cancelled()
                run.heartbeat=now(); db.commit()
            if time.monotonic()-started>seconds: raise TimeoutError(f'{module} exceeded {seconds}s process deadline.')
            try:
                process=psutil.Process(proc.pid);rss=process.memory_info().rss
                peak=max(peak,rss);parent_peak=max(parent_peak,psutil.Process().memory_info().rss)
                times=process.cpu_times();cpu=max(cpu,times.user+times.system)
                if rss>memory_mb*1024**2: raise RuntimeError(f'{module} exceeded memory budget.')
            except psutil.NoSuchProcess: pass
            if sum(p.stat().st_size for p in Path(temp_dir).rglob('*') if p.is_file())>300*1024**2: raise RuntimeError('Child temporary disk budget exceeded.')
            time.sleep(0.5)
        err=proc.stderr.read().decode(errors='replace')[-2500:]
        if proc.returncode: raise RuntimeError(f'{module} failed: {err}')
    finally:
        terminate(proc)
        proc.stderr.close()
        with DB() as db:
            run=db.get(Run,run_id)
            if run:
                counters=dict(run.counters)
                counters['sampled_peak_child_rss_mb']=round(max(counters.get('sampled_peak_child_rss_mb',0),peak/1024**2),1)
                counters['sampled_peak_parent_rss_mb']=round(max(counters.get('sampled_peak_parent_rss_mb',0),parent_peak/1024**2),1)
                counters['sampled_child_cpu_seconds']=round(counters.get('sampled_child_cpu_seconds',0)+cpu,2)
                run.counters=counters;db.commit()


def merge_offices(current, incoming,merge_people=False):
    data=json.loads(json.dumps(incoming))
    if current.get('unattributed_identity_invalidated'):return data
    for key in ('locations','evidence','candidate_ids','sources','conflicts','published_legal_names','published_legal_addresses'):
        for item in current.get(key,[]):
            if item not in data.setdefault(key,[]): data[key].append(item)
    from .quality import phone_key
    from .decision_makers import _company_switchboards
    switchboards=_company_switchboards(data)
    contacts={}
    for item in [*current.get('contacts',[]),*data.get('contacts',[])]:
        key=(item['kind'],phone_key(item['value']) if item['kind']=='phone' else item['value'].casefold())
        prior=contacts.get(key)
        if prior is None or (prior.get('association')!='conflicting_link_target' and item.get('association') in ('company','conflicting_link_target')):contacts[key]=item
        elif item.get('association')=='published_person_contact' and prior.get('association')!='conflicting_link_target' and key[1] not in switchboards:
            # A fresh named-line proof corrects an older broad contact pass.
            # Retained legal/central evidence still preserves a company number.
            contacts[key]=item
    data['contacts']=list(contacts.values())
    if merge_people:
        # Same-run office evidence can contain different members of the same
        # legal company's leadership. Keep all source claims; canonical contact
        # attribution handles conflicts without choosing a mailbox silently.
        for role in current.get('roles',[]):
            if role not in data.setdefault('roles',[]):data['roles'].append(role)
    if current.get('profile_rules')==data.get('profile_rules'):
        for field in ('profiles','services'):
            data[field]=list(dict.fromkeys([*data.get(field,[]),*current.get(field,[])]))
    from .claims import reconcile_claims
    reconcile_claims(data)
    from .decision_makers import annotate_decision_makers
    annotate_decision_makers(data)
    return data


def persist_result(run_id,candidate_id,data):
    with DB() as db:
        privacy_lock(db)
        candidate=db.get(Candidate,candidate_id)
        fps=suppressed(db)
        key=identity_key(data,candidate.source_id)
        if fingerprint(key) in fps or any(fingerprint(sid) in fps for sid in source_ids(candidate.data)):
            candidate.status='suppressed'; candidate.data={'suppressed':True}; db.commit(); return
        data=scrub(data,fps)
        # Candidate audit records describe this incoming attempt/cache use,
        # even when a stronger office wins the merged company snapshot below.
        incoming_crawl_decision=json.loads(json.dumps({k:v for k,v in (data.get('crawl') or {}).items()
            if k in ('attempted','skip_reason','errors','requests','page_count','url_rejections')}))
        incoming_cache_reused=bool(data.get('cache_reused'))
        if data.get('entity_attribution_reason'):
            for prior in db.scalars(select(Company).where(Company.suppressed==False)):
                if prior.identity_key!=key and set(prior.data.get('candidate_ids',[])).intersection(source_ids(candidate.data)):
                    invalid=dict(prior.data);invalid['unattributed_identity_invalidated']=True
                    invalid['identity_match']=False;invalid['candidate_ids']=[]
                    invalid['conflicts']=invalid.get('conflicts',[])+[{'field':'legal_identity','context':data['entity_attribution_reason']}]
                    prior.data=invalid
        company=db.scalar(select(Company).where(Company.identity_key==key))
        if company is None:
            company=Company(identity_key=key,data=data); db.add(company); db.flush()
        elif company.suppressed:
            candidate.status='suppressed'; db.commit(); return
        else:
            company.data=merge_offices(company.data,data)
            company.collected=__import__('datetime').datetime.fromisoformat(data['collected'])
        from .decision_makers import decision_makers_for
        company.data={**company.data,'decision_makers':decision_makers_for(company.data,company.id)}
        data={**data,'decision_makers':decision_makers_for(data,company.id)}
        snap=db.scalar(select(Snapshot).where(Snapshot.run_id==run_id,Snapshot.company_id==company.id))
        if snap:
            data=merge_offices(snap.data,data,merge_people=True)
            # A qualifying office stays qualified when another record provides less evidence.
            if snap.outcome=='qualified' and data['outcome']!='qualified' and not data.get('conflicts'):
                prior=merge_offices(data,snap.data,merge_people=True); data=prior
            data['decision_makers']=decision_makers_for(data,company.id)
            snap.data=data; snap.outcome=data['outcome']; snap.rank=data['rank']
        else: db.add(Snapshot(run_id=run_id,company_id=company.id,data=data,outcome=data['outcome'],rank=data['rank']))
        raw=dict(candidate.data)
        raw['crawl_decision']=incoming_crawl_decision
        raw['processing_decision']='cache_reused' if incoming_cache_reused else (raw['crawl_decision'].get('skip_reason') or ('website_fetched' if raw['crawl_decision'].get('page_count') else 'website_attempt_failed'))
        candidate.data=raw
        candidate.status='done'
        run=db.get(Run,run_id)
        db.flush()
        counters=dict(run.counters)
        counters.update(processed=db.scalar(select(func.count()).select_from(Candidate).where(Candidate.run_id==run_id,Candidate.status.in_(['done','suppressed']))),
                        qualified=db.scalar(select(func.count()).select_from(Snapshot).where(Snapshot.run_id==run_id,Snapshot.outcome=='qualified')),
                        needs_review=db.scalar(select(func.count()).select_from(Snapshot).where(Snapshot.run_id==run_id,Snapshot.outcome=='needs_review')),
                        excluded=db.scalar(select(func.count()).select_from(Snapshot).where(Snapshot.run_id==run_id,Snapshot.outcome=='excluded')))
        run.counters=counters; run.heartbeat=now(); db.commit()


def execute(run_id,generation):
    # A second accidental worker cannot run another research task concurrently.
    with engine.connect() as lock:
        lock.execute(text('SELECT pg_advisory_lock(74218)'))
        try: _execute(run_id,generation)
        finally: lock.execute(text('SELECT pg_advisory_unlock(74218)'))


def _execute(run_id,generation):
    started=time.monotonic()
    with DB() as db:
        run=db.get(Run,run_id)
        if not run or generation!=run.generation or run.status!='queued': return
        if run.cancel_requested:
            run.status='cancelled'; run.finished=now(); db.commit(); return
        privacy_lock(db)
        completed_attempts=sum(c.status=='done' and c.data.get('processing_decision')!='cache_reused' and bool((c.data.get('crawl_decision') or {}).get('attempted')) for c in db.scalars(select(Candidate).where(Candidate.run_id==run_id)))
        recover_inflight(run,completed_attempts)
        for export in db.scalars(select(Export).where(Export.run_id==run_id,Export.valid==True)):
            export.valid=False
            # A retry/continuation makes the old download obsolete, but is not
            # permission to destroy the historical workbook. Privacy/suppression
            # paths retain their separate explicit revocation/deletion rules.
        run.status='running'; run.phase='discovery'; run.started=run.started or now(); run.heartbeat=now(); db.commit()
        config=run.config
    try:
        with tempfile.TemporaryDirectory(prefix='scout-') as tmp:
            folder=Path(tmp)
            with DB() as db:
                run=db.get(Run,run_id)
                discovered=run.dataset.get('discovery_complete',False)
                if config.get('evidence_replay_of') and not discovered:
                    raise ValueError('Evidence replay requires a frozen discovery dataset; no discovery or website requests are allowed.')
            if not discovered:
                if config['source']=='csv':
                    candidates=import_csv(config['csv_text'],config['max_candidates'])
                    dataset={'release':None,'adapter':'authorised CSV','discovery_complete':True}
                elif config['source'] in ('overture','both'):
                    with DB() as db:
                        run=db.get(Run,run_id)
                        prior=run.dataset.get('release')
                    dataset=resolve_release(prior or settings.overture_release)
                    dataset['taxonomy']=taxonomy()
                    with DB() as db:
                        run=db.get(Run,run_id); run.dataset=dataset; db.commit()
                    inp=folder/'discovery.json'; out=folder/'candidates.json'
                    inp.write_text(json.dumps({'config':config,'dataset':dataset}),encoding='utf-8')
                    child('app.discovery',[inp,out],run_id,settings.discovery_seconds,settings.discovery_memory_mb,folder)
                    result=json.loads(out.read_text(encoding='utf-8'))
                    candidates=result['candidates']; dataset.update(metrics=result['metrics'],discovery_complete=True)
                else:
                    candidates=[]; dataset={'adapter':'OpenStreetMap / Geofabrik','release':None}
                source_metrics={}
                if config['source'] in ('overture','both'): source_metrics['overture']=dataset['metrics']
                if config['source'] in ('osm','both'):
                    from .osm_discovery import selected_regions
                    regions=selected_regions(config)
                    with DB() as db:
                        run=db.get(Run,run_id); run.dataset={**dataset,'osm_extracts':regions}; db.commit()
                    inp=folder/'osm-input.json'; out=folder/'osm-candidates.json'
                    inp.write_text(json.dumps({'config':config,'osm_regions':regions}),encoding='utf-8')
                    child('app.osm_discovery',[inp,out],run_id,settings.discovery_seconds,settings.discovery_memory_mb,folder)
                    result=json.loads(out.read_text(encoding='utf-8'))
                    candidates.extend(result['candidates']); source_metrics['osm']=result['metrics']
                    dataset['osm_extracts']=[{k:v for k,v in r.items() if k!='geometry'} for r in regions]
                raw_count=len(candidates)
                dataset['source_metrics']=source_metrics
                dataset['raw_by_source']={s:sum(c.get('source_adapter')==s for c in candidates) for s in ('overture','osm','csv')}
                candidates=merge_candidates(candidates,config['profiles'])
                with DB() as db:
                    cache_index={}
                    for company in db.scalars(select(Company).where(Company.suppressed==False,Company.collected>now()-timedelta(days=settings.cache_days))):
                        facts=company.data
                        if facts.get('profile_rules')!=config['profiles']:continue
                        for sid in facts.get('candidate_ids',[]):
                            previous=cache_index.get(sid)
                            stamp=lambda item:(item.get('collected') or '',item.get('qualification_version') or '',bool(item.get('identity_match') and not item.get('conflicts')))
                            if previous is None or stamp(facts)>stamp(previous):cache_index[sid]=facts
                for c in candidates:
                    facts=next((cache_index[sid] for sid in source_ids(c) if sid in cache_index),None)
                    if facts:
                        c['cache_hint']={'identity':bool(facts.get('identity_match') and facts.get('legal_name') and not facts.get('conflicts')),
                                         'profile':bool(facts.get('profiles') and not facts.get('conflicts')),'collected':facts.get('collected'),
                                         'failed_crawl':bool(facts.get('crawl',{}).get('attempted') and not facts.get('crawl',{}).get('page_count'))}
                    c['priority']=priority_details(c,config['profiles'])
                candidates.sort(key=lambda c:priority(c,config['profiles']))
                selected=candidates[:config['max_candidates']]
                dataset['prioritisation']={'version':priority_details({},config['profiles'])['version'],'cache_clues_in_pool':sum(bool(c.get('cache_hint')) for c in candidates),
                                           'cache_clues_selected':sum(bool(c.get('cache_hint')) for c in selected),
                                           'source_agreement_selected':sum(c['priority']['signals']['source_agreement']>0 for c in selected),
                                           'keyword_clues_selected':sum(c['priority']['signals']['profile_keywords']>0 for c in selected),
                                           'usable_urls_selected':sum(bool(website_info(c)[0]) for c in selected)}
                dataset.update(discovery_complete=True,raw_candidates=raw_count,deduplicated_candidates=len(candidates),deduplication_merges=raw_count-len(candidates))
                with DB() as db:
                    privacy_lock(db)
                    fps=suppressed(db)
                    for index,c in enumerate(candidates):
                        c['queue_order']=index+1
                        skip=any(fingerprint(sid) in fps for sid in source_ids(c))
                        deferred=index>=config['max_candidates']
                        if deferred:c['processing_decision']='candidate_limit'
                        if not db.scalar(select(Candidate.id).where(Candidate.run_id==run_id,Candidate.source_id==c['source_id'])):
                            db.add(Candidate(run_id=run_id,source_id=c['source_id'],data={'suppressed':True} if skip else c,status='suppressed' if skip else ('deferred' if deferred else 'pending')))
                    run=db.get(Run,run_id); run.dataset=dataset
                    if config['source']=='csv':
                        import hashlib
                        clean_config=dict(run.config)
                        clean_config['csv_sha256']=hashlib.sha256((clean_config.get('csv_text') or '').encode()).hexdigest()
                        clean_config['csv_text']=None
                        run.config=clean_config
                    run.counters={**run.counters,'discovered':len(candidates),'raw_candidates':raw_count,'selected':min(len(candidates),config['max_candidates']),
                                  'deferred':max(0,len(candidates)-config['max_candidates']),'no_website':sum(not c.get('websites') for c in candidates),
                                  'no_usable_website':sum(not website_info(c)[0] for c in candidates),
                                  'closed_or_suspect':sum(c.get('operating_status') not in (None,'open') for c in candidates)}
                    if not candidates: run.warnings=run.warnings+['No candidates found. Coverage is incomplete; this does not establish that no matching businesses exist.']
                    db.commit()
            with DB() as db:
                run=db.get(Run,run_id); run.phase='crawling'; db.commit()
                pending=db.scalars(select(Candidate).where(Candidate.run_id==run_id,Candidate.status=='pending')).all()
                pending.sort(key=lambda c:saved_order(c.data))
                ids=[c.id for c in pending]
                crawl_cache={}
                if not config.get('refresh') and not config.get('evidence_replay_of'):
                    from .crawler import CRAWLER_VERSION
                    wanted={sid for c in pending for sid in source_ids(c.data)}
                    recent=select(Company).where(Company.suppressed==False,Company.collected>now()-timedelta(days=settings.cache_days),
                        Company.data['extractor_version'].as_string()==EXTRACTOR_VERSION,
                        Company.data['crawl']['crawler_version'].as_string()==CRAWLER_VERSION).order_by(Company.collected.desc())
                    # Bound retained facts to this queue. Read the cache once per
                    # batch, including when hundreds of candidates are deferred.
                    for company in db.scalars(recent).yield_per(50):
                        facts=company.data
                        if facts.get('profile_rules')!=config['profiles'] or facts.get('crawl',{}).get('skip_reason')=='website_limit':continue
                        for sid in wanted.intersection(facts.get('candidate_ids',[])):crawl_cache.setdefault(sid,facts)
                replay_id=config.get('evidence_replay_of')
                replay_cache={}
                if replay_id:
                    parent=db.get(Run,replay_id)
                    if not parent or parent.status not in ('completed','completed_with_warnings'):
                        raise ValueError('Evidence replay requires a completed source run.')
                    for key in ('source','country','geography_mode','area_ids','geometry','profiles','legal_forms','max_candidates','target_results','max_websites','max_pages'):
                        if config.get(key)!=parent.config.get(key):raise ValueError('Evidence replay must preserve the source cohort filters and limits.')
                    for snap in db.scalars(select(Snapshot).where(Snapshot.run_id==replay_id,Snapshot.outcome!='suppressed')):
                        for sid in snap.data.get('candidate_ids',[]):replay_cache[sid]=snap.data
            for cid in ids:
                if time.monotonic()-started>settings.run_seconds: raise TimeoutError('Global research deadline reached; retry resumes saved checkpoints.')
                with DB() as db:
                    run=db.get(Run,run_id)
                    if run.cancel_requested or run.status!='running' or run.generation!=generation: raise Cancelled()
                    # Metadata/cache/deferral work also counts as live work. A
                    # large saved queue must not trigger stale-worker recovery.
                    run.heartbeat=now();db.commit()
                    if run.counters.get('qualified',0)>=config['target_results']:
                        run.counters={**run.counters,'crawl_stop_reason':'target_reached'}
                        run.warnings=run.warnings+['Target reached; remaining discovered candidates were not crawled.']; db.commit(); break
                    if charged(run.counters)>=settings.request_budget:
                        run.counters={**run.counters,'crawl_stop_reason':'request_budget'}
                        run.warnings=run.warnings+['Global request budget reached.']; db.commit(); break
                    candidate=db.get(Candidate,cid).data
                    if any(fingerprint(sid) in suppressed(db) for sid in source_ids(candidate)):
                        record=db.get(Candidate,cid); record.status='suppressed'; record.data={'suppressed':True}; db.commit(); continue
                    cached=None
                    if replay_id:
                        cached=next((replay_cache[sid] for sid in source_ids(candidate) if sid in replay_cache),None)
                        if cached is None:raise ValueError('No retained source snapshot for this candidate; evidence replay will not fetch or inject facts.')
                    elif not config['refresh']:
                        # Exact contributing place IDs only; never domain identity.
                        cached=next((crawl_cache[sid] for sid in source_ids(candidate) if sid in crawl_cache),None)
                if cached:
                    # Requalify against this run's filters using saved facts; evidence dates remain original.
                    from .qualification import requalify
                    # Reused website facts keep their original dates, while
                    # newly corroborating map records retain their own sources.
                    discovery_facts=extract(candidate,{'pages':[],'errors':[],'requests':0},config['profiles'],config['legal_forms'],config)
                    data=requalify(merge_offices(discovery_facts,cached),candidate,config)
                    data['cache_reused']=True
                    if replay_id:data['evidence_replay_of']=replay_id
                    data['candidate_ids']=list(dict.fromkeys(data.get('candidate_ids',[])+source_ids(candidate)))
                else:
                    crawl={'pages':[],'errors':[],'requests':0}
                    urls,rejected=website_info(candidate)
                    crawl['url_rejections']=rejected
                    with DB() as db:
                        run=db.get(Run,run_id); attempts=run.counters.get('websites_attempted',0)
                        remaining_requests=settings.request_budget-charged(run.counters)
                    if urls and attempts>=config['max_websites'] and candidate.get('operating_status')!='permanently_closed':
                        with DB() as db:
                            record=db.get(Candidate,cid);raw=dict(record.data);raw['processing_decision']='website_limit'
                            record.data=raw;record.status='deferred';db.commit()
                        continue
                    if urls and attempts<config['max_websites'] and candidate.get('operating_status')!='permanently_closed':
                        checkpoint=settings.data_dir/'checkpoints'/run_id/f'{cid}-{generation}.stats'
                        checkpoint.parent.mkdir(parents=True,exist_ok=True)
                        request_limit=min(70,config['max_pages']*3+6,remaining_requests)
                        with DB() as db:
                            run=db.get(Run,run_id); run.counters={**run.counters,'websites_attempted':attempts+1,
                                'inflight':{'candidate_id':cid,'request_limit':request_limit,'stats_path':str(checkpoint)}}; db.commit()
                        out=folder/'crawl.json'; out.unlink(missing_ok=True)
                        try:
                            child('app.crawler',[urls[0],config['max_pages'],out,request_limit,checkpoint],run_id,min(settings.company_seconds,settings.run_seconds-int(time.monotonic()-started)),512,folder)
                            crawl=json.loads(out.read_text(encoding='utf-8')) if out.exists() else {'pages':[],'errors':['Crawler returned no pages.'],'requests':0}
                        except (RuntimeError,TimeoutError) as e:
                            stats_path=checkpoint
                            partial=json.loads(stats_path.read_text()) if stats_path.exists() else {}
                            crawl={'pages':[],'errors':[str(e)],'requests':partial.get('requests',0),'bytes':partial.get('bytes',0)}
                        finally:
                            out.unlink(missing_ok=True)
                    elif urls:
                        crawl['skip_reason']='source_closed' if candidate.get('operating_status')=='permanently_closed' else 'website_limit'
                        crawl['errors']=['Candidate reported permanently closed.' if crawl['skip_reason']=='source_closed' else 'Configured website-attempt limit reached.']
                    elif rejected:
                        crawl.update(skip_reason='rejected_url',errors=['No usable website URL: '+ '; '.join(x['reason'] for x in rejected)])
                    else:
                        crawl.update(skip_reason='missing_website',errors=['No website supplied by discovery source.'])
                    crawl['attempted']=bool(urls and attempts<config['max_websites'] and candidate.get('operating_status')!='permanently_closed')
                    crawl['url_rejections']=rejected
                    data=extract(candidate,crawl,config['profiles'],config['legal_forms'],config)
                    with DB() as db:
                        run=db.get(Run,run_id); counters=dict(run.counters)
                        counters['requests']=counters.get('requests',0)+crawl.get('requests',0)
                        flight=counters.pop('inflight',None)
                        counters['websites_with_pages']=counters.get('websites_with_pages',0)+int(bool(crawl.get('pages')))
                        counters['unavailable_or_missing']=counters.get('unavailable_or_missing',0)+int(not bool(crawl.get('pages')))
                        counters['pages']=counters.get('pages',0)+len(crawl.get('pages',[]))
                        run.counters=counters
                        if crawl.get('errors'): run.warnings=(run.warnings+[f"{candidate.get('name') or candidate['source_id']}: "+'; '.join(crawl['errors'])[:600]])[-200:]
                        db.commit()
                        if flight:Path(flight['stats_path']).unlink(missing_ok=True)
                persist_result(run_id,cid,data)
            with DB() as db:
                run=db.get(Run,run_id)
                if run.cancel_requested or run.status!='running' or run.generation!=generation: raise Cancelled()
                from .continuation import progress
                info=progress(db,run)
                run.counters={**run.counters,'elapsed_seconds':round(run.counters.get('elapsed_seconds',0)+time.monotonic()-started,2),
                              'last_batch_seconds':round(time.monotonic()-started,2),'remaining':info['remaining'],'deferred':info['deferred']}
                run.phase='export'; run.status='completed_with_warnings' if run.warnings else 'completed'; run.finished=now(); run.heartbeat=now(); db.commit()
            generate_export(run_id)
            with DB() as db:
                run=db.get(Run,run_id); run.phase='finished'; db.commit()
    except Cancelled:
        with DB() as db:
            run=db.get(Run,run_id)
            if run.generation==generation:recover_inflight(run);db.commit()
            if run.generation==generation and run.status=='running':
                run.status='cancelled'; run.phase='stopped'; run.finished=now(); db.commit()
    except BaseException as e:
        with DB() as db:
            run=db.get(Run,run_id)
            if run.generation==generation:recover_inflight(run);db.commit()
            if run.generation==generation and run.status=='running':
                run.status='interrupted' if isinstance(e,(KeyboardInterrupt,SystemExit)) else 'failed'; run.error=str(e)[:4000]; run.phase='stopped'; run.finished=now(); db.commit()
        if isinstance(e,(KeyboardInterrupt,SystemExit)): raise


def recover():
    with DB() as db:
        for run in db.scalars(select(Run).where(Run.status=='running')):
            if not run.heartbeat or run.heartbeat<now()-timedelta(seconds=90):
                run.status='interrupted'; run.error='Worker heartbeat expired. Resume to continue saved checkpoints.'; run.finished=now()
        db.commit()
        for run in db.scalars(select(Run).where(Run.status=='queued')):
            from rq.job import Job
            if not run.job_id or not Job.exists(run.job_id,connection=queue().connection):
                run.job_id=enqueue(run)
        db.commit()
