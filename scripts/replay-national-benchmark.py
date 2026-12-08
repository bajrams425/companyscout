"""Offline precision correction of real completed national candidate work.

No discovery or crawling: hash-verified retained crawler JSON goes through the
real extract/qualification/persist_result functions into NEW linked run rows.
Original runs/candidates/snapshots and source dates remain intact. Clone only.
"""
import argparse
import copy
from datetime import datetime,timezone
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import time

MAX_RAW_BYTES=64*1024**2
FLAGS=('outreach_enable_prospects','outreach_outbound_delivery_enabled','outreach_automatic_delivery_enabled','outreach_mailbox_access_enabled')


def serialized(value):return json.dumps(value,sort_keys=True,ensure_ascii=False,default=str,separators=(',',':'))
def value_hash(value):return hashlib.sha256(serialized(value).encode()).hexdigest()


def correction_paths(root,prefix=None):
    root=Path(root)
    if prefix is None:return {'state':root/'precision-correction-state.json','checkpoint':root/'correction-checkpoint.json','map':root/'correction-map.json'}
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,47}',prefix) or prefix in ('benchmark','correction','original','original-live'):
        raise ValueError('Correction state prefix must be a distinct safe lowercase audit label, not an original/source filename.')
    return {key:root/(prefix+'-'+suffix+'.json') for key,suffix in (('state','state'),('checkpoint','checkpoint'),('map','map'))}


def require_safe_resources(root):
    path=Path(root)/'resource-current.json'
    if not path.is_file() or time.time()-path.stat().st_mtime>120:raise RuntimeError('Fresh resource monitor required for offline replay.')
    observed=json.loads(path.read_text(encoding='utf-8-sig'))
    if observed.get('safe') is not True or observed.get('critical') or observed.get('host_available_mib',0)<512:
        raise RuntimeError('Resource floor prevents further offline processing; completed results remain resumable.')


def save(path,data):
    path=Path(path);temporary=path.with_suffix(path.suffix+'.tmp')
    temporary.write_text(json.dumps(data,ensure_ascii=False,indent=2,default=str),encoding='utf-8');temporary.replace(path)


def read_capture(root,item):
    root=Path(root).resolve();path=(root/item['path']).resolve()
    if root not in path.parents or not path.is_file():raise RuntimeError('Capture path is missing or outside the retained audit root.')
    if not item.get('copied_after_production_subprocess'):raise RuntimeError('Capture is not identified as a copied real production child result.')
    if path.stat().st_size!=item['gzip_bytes'] or item['raw_bytes']>MAX_RAW_BYTES:raise RuntimeError('Capture size does not match its bounded index.')
    h=hashlib.sha256();blocks=[];used=0
    with gzip.open(path,'rb') as stream:
        for block in iter(lambda:stream.read(1024**2),b''):
            used+=len(block)
            if used>MAX_RAW_BYTES or used>item['raw_bytes']:raise RuntimeError('Capture expands beyond its indexed/resource limit.')
            h.update(block);blocks.append(block)
    if used!=item['raw_bytes'] or h.hexdigest()!=item['raw_sha256']:raise RuntimeError('Capture integrity check failed; no replay from unverified raw data.')
    value=json.loads(b''.join(blocks))
    if not isinstance(value,dict) or not isinstance(value.get('pages'),list):raise RuntimeError('Crawler capture has an unexpected structure.')
    return value


def capture_index(root):
    result={}
    with (Path(root)/'source-capture-index.jsonl').open(encoding='utf-8-sig') as stream:
        for line in stream:
            item=json.loads(line)
            if item.get('module')!='app.crawler':continue
            token=item.get('candidate_generation_token','')
            match=re.fullmatch(r'([0-9a-f-]{36})-(\d+)',token)
            if not match:raise RuntimeError('Crawler capture token cannot be linked conservatively to its original candidate.')
            key=(item['run_id'],match.group(1));generation=int(match.group(2))
            result.setdefault(key,[]).append({**item,'capture_generation':generation})
    return result


def select_capture(index,run_id,candidate_id,generation):
    values=[v for v in index.get((run_id,candidate_id),[]) if v['capture_generation']<=generation]
    return max(values,key=lambda v:(v['capture_generation'],v.get('copied_at',''))) if values else None


CRAWL_DECISION_FIELDS=('attempted','skip_reason','errors','requests','page_count','url_rejections')


def known_prior_office_overwrite(current,raw,snapshot,prior,prior_raw,current_capture,prior_capture):
    """Explain ONLY an exact historical same-run qualified-office metadata copy.

    Both raw inputs must already have passed read_capture's hash/size/path gates.
    This proves recorded pre-fix grouping, not independent legal-company identity.
    It never changes website facts, role/email fields or qualification criteria.
    """
    if not snapshot or snapshot['outcome']!='qualified':return None
    if current['run_id']!=prior['run_id'] or current['run_id']!=snapshot['run_id'] or current['id']==prior['id'] or prior.get('status')!='done':return None
    recorded=current['data'].get('crawl_decision') or {};peer=prior['data'].get('crawl_decision') or {}
    expected=recorded.get('page_count')
    if type(expected) is not int or expected==len(raw.get('pages') or []):return None
    inherited={k:v for k,v in (snapshot['data'].get('crawl') or {}).items() if k in CRAWL_DECISION_FIELDS}
    if serialized(recorded)!=serialized(peer) or serialized(recorded)!=serialized(inherited):return None
    order=current['data'].get('queue_order');earlier=prior['data'].get('queue_order')
    if type(order) is not int or type(earlier) is not int or earlier>=order:return None
    try:
        current_time=datetime.fromisoformat(current_capture['copied_at'].replace('Z','+00:00'))
        prior_time=datetime.fromisoformat(prior_capture['copied_at'].replace('Z','+00:00'))
    except (KeyError,TypeError,ValueError):return None
    if prior_time>=current_time or prior_capture['capture_generation']>current_capture['capture_generation']:return None
    contributors=set(snapshot['data'].get('candidate_ids') or [])
    def ids(row):return {row['source_id'],*(row['data'].get('source_ids') or [])}
    if not contributors.intersection(ids(current)) or not contributors.intersection(ids(prior)):return None
    if current['source_id']==prior['source_id'] or len(prior_raw.get('pages') or [])!=expected:return None
    if any(k in recorded and recorded[k]!=prior_raw.get(k) for k in ('requests','errors')):return None
    prior_urls={p.get('url') for p in prior_raw.get('pages') or [] if isinstance(p,dict)}
    if not prior_urls.intersection(snapshot['data'].get('legal_notice_urls') or []):return None
    return {'reason':'proven_historical_qualified_same_company_office_metadata_overwrite',
            'original_snapshot_id':snapshot['id'],'original_recorded_company_id':snapshot['company_id'],
            'current_original_candidate_id':current['id'],'prior_original_candidate_id':prior['id'],
            'current_queue_order':order,'prior_queue_order':earlier,'old_recorded_crawl_decision':copy.deepcopy(recorded),
            'authoritative_current_raw_page_count':len(raw['pages']),'authoritative_current_raw_requests':raw.get('requests'),
            'authoritative_current_raw_errors':copy.deepcopy(raw.get('errors')),'prior_raw_page_count':len(prior_raw['pages']),
            'current_capture_raw_sha256':current_capture['raw_sha256'],'prior_capture_raw_sha256':prior_capture['raw_sha256'],
            'scope':'Explains frozen pre-fix pipeline metadata only; current extraction/qualification uses the unchanged hash-verified current raw crawl.'}


def install_no_http():
    """Physical process-level HTTP/mail traps; PostgreSQL remains available."""
    def deny(*args,**kwargs):raise RuntimeError('Offline replay forbids HTTP/mail transport; no source request may be made.')
    import httpx,urllib.request,http.client,smtplib,imaplib,socket
    httpx.Client.request=deny;httpx.AsyncClient.request=deny;httpx.Client.send=deny;httpx.AsyncClient.send=deny
    urllib.request.urlopen=deny;urllib.request.OpenerDirector.open=deny;http.client.HTTPConnection.connect=deny;http.client.HTTPSConnection.connect=deny
    smtplib.SMTP=deny;smtplib.SMTP_SSL=deny;imaplib.IMAP4=deny;imaplib.IMAP4_SSL=deny
    original_connect=socket.create_connection
    def database_only(address,*args,**kwargs):
        if address[0]=='db' and int(address[1])==5432:return original_connect(address,*args,**kwargs)
        return deny()
    socket.create_connection=database_only


def original_digest(db,run_ids):
    from sqlalchemy import select
    from app.db import Run,Candidate,Snapshot
    digest=hashlib.sha256()
    for model,condition in ((Run,Run.id.in_(run_ids)),(Candidate,Candidate.run_id.in_(run_ids)),(Snapshot,Snapshot.run_id.in_(run_ids))):
        for row in db.scalars(select(model).where(condition).order_by(model.id)).yield_per(20):
            digest.update((model.__tablename__+'|'+serialized({c.name:getattr(row,c.name) for c in model.__table__.columns})+'\n').encode())
    return digest.hexdigest()


def execute(args,lock_proof):
    root=Path(args.audit)
    if os.environ.get('SCOUT_NATIONAL_REPLAY_ISOLATED')!='1':raise RuntimeError('Explicit isolated replay flag required; never run against production.')
    helper_spec=importlib.util.spec_from_file_location('national_contact_safety',Path(__file__).with_name('national-benchmark-contacts.py'))
    helper=importlib.util.module_from_spec(helper_spec);helper_spec.loader.exec_module(helper)
    helper.validate_isolation(json.loads((root/'context.json').read_text(encoding='utf-8-sig')),json.loads((root/'backup/restore-verification.json').read_text(encoding='utf-8-sig')))
    checkpoint_path=root/'benchmark-checkpoint.json';checkpoint_sha=helper.digest(checkpoint_path)
    original=json.loads(checkpoint_path.read_text(encoding='utf-8-sig'))
    reason=(root/'STOP').read_text(encoding='utf-8-sig').strip() if (root/'STOP').is_file() else None
    proof={**lock_proof,'explicit_terminal_stop':args.terminal_stop,'stop_file_reason':reason}
    if args.terminal_stop and not reason:raise RuntimeError('A retained explicit STOP reason is required.')
    run_ids=helper.terminal_run_ids(original,proof)
    from sqlalchemy import select,func
    from app.db import DB,Run,Candidate,Snapshot,Company,uid,now
    from app.config import settings
    from app.extraction import extract,EXTRACTOR_VERSION
    from app.qualification import requalify
    from app.jobs import persist_result
    from app.candidates import source_ids
    from app import outreach
    if any(getattr(settings,key) is not False for key in FLAGS):raise RuntimeError('All sending/access flags must remain false.')
    if EXTRACTOR_VERSION!=args.extractor_version:raise RuntimeError('Exact reviewed correction extractor version is not installed.')
    paths=correction_paths(root,args.state_prefix);captures=capture_index(root);capture_index_sha=helper.digest(root/'source-capture-index.jsonl');state_path=paths['state']
    if not state_path.exists() and any(paths[k].exists() for k in ('checkpoint','map')):raise RuntimeError('Correction output artifacts exist without their state; refuse to overwrite another cohort.')
    state=json.loads(state_path.read_text(encoding='utf-8-sig')) if state_path.exists() else {'schema':'Actual national retained-source precision correction','status':'pending','runs':{},'candidate_modes':{},'created_at':now().isoformat()}
    if state.get('extractor_version') not in (None,EXTRACTOR_VERSION):raise RuntimeError('An older correction checkpoint uses a different extractor; preserve it and use a distinct audit directory.')
    if state.get('original_checkpoint_sha256') not in (None,checkpoint_sha):raise RuntimeError('The original source cohort checkpoint changed; do not rewrite an earlier correction cohort.')
    state.update(status='running',state_prefix=args.state_prefix,extractor_version=EXTRACTOR_VERSION,original_checkpoint_sha256=checkpoint_sha,source_capture_index_sha256=capture_index_sha,
                 no_new_discovery=True,new_network_requests=0,new_website_attempts=0,source_dates_rewritten=False)
    corrected={'created':now().isoformat(),'selection_sha256':original['selection_sha256'],'runs':{},'active_run':None,'round_active':None,
               'completed_stages':[],'source_live_checkpoint':'benchmark-checkpoint.json','offline_correction':True,
               'coverage_note':'Retained evidence correction only. Original live discovery/crawl statistics belong exclusively to original run IDs; replay is not another investigation or source sample.'}
    with DB() as db:
        row=outreach.sender(db)
        if not row or not row.paused or not row.emergency_stop or not outreach.mailbox_disconnected(row):raise RuntimeError('Paused/disconnected/emergency safeguards required.')
        if db.scalar(select(func.count()).select_from(outreach.Message).where(outreach.Message.accepted_at!=None))!=3:raise RuntimeError('Original three accepted messages must remain unchanged.')
        before=original_digest(db,run_ids)
        for rid in run_ids:
            run=db.get(Run,rid)
            if not run or not run.title.startswith('National2026:'+original['selection_sha256'][:10]+':') or run.status not in ('completed','completed_with_warnings','cancelled','failed','interrupted'):raise RuntimeError('Original national run scope is invalid or still active.')
    if state.get('original_frozen_tables_sha256_before') not in (None,before):raise RuntimeError('Original frozen source rows changed since the correction checkpoint.')
    state['original_frozen_tables_sha256_before']=before;save(state_path,state)
    install_no_http()
    try:
        for municipality,entry in original['runs'].items():
            rid=entry['id']
            require_safe_resources(root)
            with DB() as db:
                source=db.get(Run,rid);config=copy.deepcopy(source.config)
                config.update(evidence_replay_of=rid,national_correction_of=rid,offline_correction=True,correction_label=args.state_prefix,new_network_requests=0,new_website_attempts=0)
                link=state['runs'].get(rid)
                if link:target=db.get(Run,link['correction_run_id'])
                else:
                    target=Run(id=uid(),user_id=source.user_id,title=(source.title[:95]+':retained-correction:'+rid[:8])[:160],status='running',phase='offline_replay',
                        config=config,dataset={'release':source.dataset.get('release'),'offline_correction':True,'original_live_run_id':rid,'original_status':source.status,
                            'original_generation':source.generation,'raw_candidates':0,'raw_by_source':{},'new_discovery':False,
                            'retained_original_dataset':copy.deepcopy(source.dataset)},counters={'requests':0,'websites_attempted':0,'new_network_requests':0,'new_website_attempts':0},
                        warnings=['Offline correction of saved source evidence; zero new discovery/crawling. Original source run/candidates/snapshots are retained.',
                                  'Deferred original candidates remain unassessed; correction completion is not completion of live research.'],created=now(),started=now(),heartbeat=now())
                    db.add(target);db.flush()
                    for c in db.scalars(select(Candidate).where(Candidate.run_id==rid).order_by(Candidate.id)).yield_per(20):
                        data=copy.deepcopy(c.data);data['national_correction']={'original_run_id':rid,'original_candidate_id':c.id,'original_status':c.status,'original_data_sha256':value_hash(c.data)}
                        if c.status not in ('done','suppressed') and not data.get('processing_decision'):data['processing_decision']='not_processed_original_run_'+source.status
                        db.add(Candidate(id=uid(),run_id=target.id,source_id=c.source_id,data=data,status='suppressed' if c.status=='suppressed' else 'pending' if c.status=='done' else 'deferred'))
                    db.commit();state['runs'][rid]={'correction_run_id':target.id,'original_generation':source.generation,'original_status':source.status,'config_sha256':value_hash(config)};save(state_path,state)
                if not target or target.config.get('national_correction_of')!=rid:raise RuntimeError('Correction checkpoint does not identify a new linked run.')
                target_id=target.id;source_generation=source.generation
                target.status='running';target.phase='offline_replay';target.error=None;target.heartbeat=now();db.commit()
                for completed in db.scalars(select(Candidate).where(Candidate.run_id==target_id,Candidate.status=='done')).yield_per(20):
                    retained=completed.data.get('national_correction') or {}
                    if completed.id not in state['candidate_modes'] and retained.get('mode'):
                        state['candidate_modes'][completed.id]={'original_candidate_id':retained['original_candidate_id'],'source_id':completed.source_id,
                            'mode':retained['mode'],'outcome':retained.get('extracted_outcome'),'source_raw_sha256':retained.get('source_raw_sha256'),'recovered_from_persisted_completed_candidate':True}
                pending=list(db.scalars(select(Candidate.id).where(Candidate.run_id==target_id,Candidate.status=='pending').order_by(Candidate.id)))
                snapshot_links={}
                for snap in db.scalars(select(Snapshot).where(Snapshot.run_id==rid)).yield_per(20):
                    for sid in snap.data.get('candidate_ids') or []:snapshot_links.setdefault(sid,[]).append(snap.id)
            for cid in pending:
                require_safe_resources(root)
                with DB() as db:
                    copied=db.get(Candidate,cid);link=copied.data['national_correction'];source_candidate=db.get(Candidate,link['original_candidate_id'])
                    candidate=copy.deepcopy(source_candidate.data)
                    if value_hash(candidate)!=link['original_data_sha256']:raise RuntimeError('Original discovery candidate changed; no silent resampling allowed.')
                    captured=select_capture(captures,rid,source_candidate.id,source_generation)
                    snapshot_ids=set(v for sid in source_ids(candidate) for v in snapshot_links.get(sid,[]))
                    saved=db.get(Snapshot,next(iter(snapshot_ids))) if len(snapshot_ids)==1 else None
                    if captured:
                        crawl=read_capture(root,captured);mode='hash_verified_original_crawl_reextracted'
                        recorded=candidate.get('crawl_decision') or {}
                        discrepancy=None
                        if recorded.get('page_count') is not None and recorded['page_count']!=len(crawl['pages']):
                            current={'id':source_candidate.id,'run_id':rid,'source_id':source_candidate.source_id,'status':source_candidate.status,'data':candidate}
                            snapshot={'id':saved.id,'run_id':saved.run_id,'company_id':saved.company_id,'outcome':saved.outcome,'data':saved.data} if saved else None
                            if saved:
                                contributors=set(saved.data.get('candidate_ids') or [])
                                for peer in db.scalars(select(Candidate).where(Candidate.run_id==rid,Candidate.status=='done',Candidate.id!=source_candidate.id)).yield_per(20):
                                    if not contributors.intersection(source_ids(peer.data)):continue
                                    prior_capture=select_capture(captures,rid,peer.id,source_generation)
                                    if not prior_capture:continue
                                    prior_raw=read_capture(root,prior_capture)
                                    discrepancy=known_prior_office_overwrite(current,crawl,snapshot,
                                        {'id':peer.id,'run_id':rid,'source_id':peer.source_id,'status':peer.status,'data':peer.data},prior_raw,captured,prior_capture)
                                    if discrepancy:break
                            if not discrepancy:raise RuntimeError('Raw page count differs from frozen candidate metadata without exact prior-office overwrite proof.')
                        # A verified app.crawler child capture proves this original
                        # attempt occurred. Retain its own errors/requests/pages;
                        # never copy a proved prior-office decision over raw facts.
                        crawl['attempted']=True
                        from app.candidates import website_info
                        crawl['url_rejections']=website_info(candidate)[1]
                        if not discrepancy and 'skip_reason' in recorded:crawl['skip_reason']=copy.deepcopy(recorded['skip_reason'])
                        data=extract(candidate,crawl,config['profiles'],config['legal_forms'],config)
                    elif saved:
                        data=requalify(saved.data,candidate,config);mode='retained_structured_requalified_not_reextracted'
                    elif (candidate.get('crawl_decision') or {}).get('skip_reason') in ('missing_website','rejected_url','source_closed'):
                        crawl={**(candidate.get('crawl_decision') or {}),'pages':[]};mode='recorded_no_website_source_decision_reprocessed'
                        data=extract(candidate,crawl,config['profiles'],config['legal_forms'],config)
                    else:
                        changed=copy.deepcopy(copied.data);changed['processing_decision']='retained_evidence_missing_or_ambiguous';copied.data=changed;copied.status='deferred';db.commit()
                        state['candidate_modes'][cid]={'original_candidate_id':source_candidate.id,'mode':'deferred_no_unambiguous_retained_evidence'};save(state_path,state);continue
                    data['cache_reused']=True;data['evidence_replay_of']=rid
                    data['evidence_mode']=mode;data['processed_at']=now().isoformat()
                    data['national_correction']={'original_live_run_id':rid,'original_candidate_id':source_candidate.id,'original_snapshot_ids':sorted(snapshot_ids),
                        'mode':mode,'source_capture':captured,'new_network_requests':0,'new_website_attempts':0,'processing_extractor_version':EXTRACTOR_VERSION}
                    if captured and discrepancy:data['national_correction']['historical_crawl_metadata_discrepancy']=discrepancy
                    provenance=copy.deepcopy(copied.data);provenance['national_correction']={**provenance['national_correction'],'mode':mode,
                        'source_raw_sha256':captured.get('raw_sha256') if captured else None,'extracted_outcome':data['outcome']}
                    copied.data=provenance;db.commit()
                persist_result(target_id,cid,data)
                state['candidate_modes'][cid]={'original_candidate_id':source_candidate.id,'source_id':source_candidate.source_id,'mode':mode,'outcome':data['outcome'],'source_raw_sha256':captured.get('raw_sha256') if captured else None}
                save(state_path,state)
            with DB() as db:
                target=db.get(Run,target_id);target.status='completed_with_warnings';target.phase='completed';target.finished=now();target.heartbeat=now()
                target.counters={**target.counters,'requests':0,'websites_attempted':0,'new_network_requests':0,'new_website_attempts':0,
                                 'deferred':db.scalar(select(func.count()).select_from(Candidate).where(Candidate.run_id==target_id,Candidate.status=='deferred'))}
                db.commit()
            corrected['runs'][municipality]={**entry,'id':target_id,'original_live_run_id':rid}
            state['runs'][rid]['finished_at']=now().isoformat();save(state_path,state);save(paths['checkpoint'],corrected)
            print(serialized({'event':'offline_correction_complete','original_run_id':rid,'correction_run_id':target_id,'remaining_network_budget_used':0}),flush=True)
        with DB() as db:
            after=original_digest(db,run_ids)
            if before!=after:raise RuntimeError('Original frozen run/candidate/snapshot rows changed during replay.')
            if db.scalar(select(func.count()).select_from(outreach.Message).where(outreach.Message.accepted_at!=None))!=3:raise RuntimeError('Accepted sending history changed during replay.')
        if helper.digest(checkpoint_path)!=checkpoint_sha:raise RuntimeError('Original resumable checkpoint bytes changed.')
        if helper.digest(root/'source-capture-index.jsonl')!=capture_index_sha:raise RuntimeError('Retained source capture index changed during offline replay.')
        state.update(status='complete',finished_at=now().isoformat(),original_frozen_tables_sha256_after=after,
                     original_frozen_tables_unchanged=True,original_checkpoint_bytes_unchanged=True,external_http_mail_traps=True)
        save(state_path,state);save(paths['checkpoint'],corrected)
        save(paths['map'],{'status':'complete','extractor_version':EXTRACTOR_VERSION,'runs':state['runs'],
            'original_checkpoint_sha256':checkpoint_sha,'correction_checkpoint_sha256':helper.digest(paths['checkpoint']),
            'correction_state_sha256':helper.digest(state_path),'source_capture_index_sha256':capture_index_sha,
            'original_frozen_tables_sha256':before,'new_network_requests':0,'new_website_attempts':0,
            'statistics_scope':'A–E exclusively original live IDs; corrected F–N exclusively linked correction IDs. Never sum replayed companies/attempts as new research.'})
        print(serialized({'status':'complete','correction_runs':len(state['runs']),'candidate_modes':dict(__import__('collections').Counter(v['mode'] for v in state['candidate_modes'].values())),'new_network_requests':0}),flush=True)
    except BaseException as exc:
        with DB() as db:
            for source_id,linked in state.get('runs',{}).items():
                target=db.get(Run,linked['correction_run_id'])
                if target and target.status=='running' and target.config.get('national_correction_of')==source_id:
                    target.status='failed';target.phase='offline_replay_failed';target.error=type(exc).__name__+': '+str(exc);target.finished=now()
            db.commit()
        state.update(status='incomplete',error=type(exc).__name__+': '+str(exc),stopped_at=now().isoformat());save(state_path,state);raise


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--audit',default='/audit');parser.add_argument('--terminal-stop',action='store_true')
    parser.add_argument('--extractor-version',required=True,help='Exact reviewed precision-fix version; mismatch fails closed')
    parser.add_argument('--state-prefix',help='New immutable correction artifact label, for example precision-v8; default preserves the original7 filenames')
    args=parser.parse_args()
    if os.name!='posix':raise RuntimeError('Run only in the dedicated Linux benchmark worker environment.')
    import fcntl
    with (Path(args.audit)/'controller.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError as exc:raise RuntimeError('Active research controller; offline correction must wait.') from exc
        execute(args,{'controller_lock_acquired_exclusive':True,'acquired_at':datetime.now(timezone.utc).isoformat(),'process_id':os.getpid()})


if __name__=='__main__':main()
