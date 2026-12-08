"""Read-only, bounded package of explicit real CompanyScout research run IDs.

Run inside the backend environment with DATABASE_URL pointing at the authorised
benchmark DB. No crawler, discovery, contact sync, export job or delivery runs.
Styled XLSX inputs must be actual authenticated application downloads, listed in
--workbook-index. This script copies and hashes them; it does not author XLSX.
"""
import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
import sys
import time

VERSION='2026-11-20.1'
MAX_ROW_BYTES=16*1024**2
MAX_WORKBOOK_BYTES=20*1024**2
MAX_INDEX_COMPARISONS=1000000
MIN_FREE_BYTES=1024**3
MAX_PACKAGE_BYTES=2*1024**3


def json_text(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,default=str,separators=(',',':'))


def csv_safe(value):
    value='' if value is None else json_text(value) if isinstance(value,(dict,list,tuple)) else str(value)
    return "'"+value if re.match(r'^[\s\ufeff]*[=+\-@]',value) else value


def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024**2),b''):h.update(chunk)
    return h.hexdigest()


def selected_run_ids(explicit,checkpoint=None):
    """Scope is explicit IDs or a supplied benchmark checkpoint, never all DB runs."""
    saved=[]
    if checkpoint:
        data=json.loads(Path(checkpoint).read_text(encoding='utf-8-sig'))
        if not isinstance(data.get('runs'),dict):raise ValueError('Checkpoint must contain the national runner runs map.')
        saved=[row.get('id') for row in data['runs'].values() if isinstance(row,dict)]
        if any(not isinstance(value,str) or not value for value in saved):raise ValueError('Checkpoint contains an invalid run ID.')
    result=list(explicit or saved)
    if not result:raise ValueError('Explicit run IDs or a nonempty benchmark checkpoint are required.')
    if len(result)!=len(set(result)):raise ValueError('Repeated run IDs would duplicate observations.')
    if saved and any(value not in saved for value in result):raise ValueError('Explicit run ID is outside the supplied benchmark checkpoint.')
    return result


def workbook_inputs(path):
    path=Path(path)
    paths=sorted(path.glob('*.json')) if path.is_dir() else [path]
    result=[]
    for part in paths:
        data=json.loads(part.read_text(encoding='utf-8-sig'))
        items=data.get('workbooks') if isinstance(data,dict) and 'workbooks' in data else [data] if isinstance(data,dict) and data.get('run_id') else data
        if not isinstance(items,list) or any(not isinstance(item,dict) for item in items):raise ValueError('Workbook index must contain actual downloaded-export metadata objects.')
        for item in items:
            item=dict(item)
            source=Path(item.get('path') or '')
            item['path']=str(source if source.is_absolute() else part.parent/source)
            result.append(item)
    return result


def source_mode(data,run_config):
    if run_config.get('evidence_replay_of'):return 'retained_evidence_replay'
    if data.get('cache_reused'):return 'cached_extraction'
    crawl=data.get('crawl') or {}
    if crawl.get('attempted') and crawl.get('page_count',len(crawl.get('page_manifest') or [])):return 'fresh_live_crawl'
    if crawl.get('attempted'):return 'fresh_live_attempt_no_pages'
    return 'no_website_evidence_assessed'


def company_identity(data):
    from app.benchmark import benchmark_identity
    return benchmark_identity(data)


def corroborated_identity(data):
    from app.benchmark import benchmark_identity_corroborated
    return benchmark_identity_corroborated(data)


def same_company(a,b):
    from app.benchmark import same_benchmark_company
    return same_benchmark_company(a,b)


def identity_keys(kind,record):
    from app.benchmark import norm,registry
    if kind=='candidate':
        keys=[('source',str(s)) for s in record.get('source_ids') or []]
        if norm(record.get('name')):keys.append(('name',norm(record['name'])))
        return keys
    keys=[]
    if all(registry(record)):keys.append(('registry',json_text(registry(record))))
    if norm(record.get('name')):keys.append(('name',norm(record['name'])))
    return keys


class IdentityIndex:
    """Disk-backed, pairwise conservative groups, with explicit comparison cap."""
    def __init__(self,path):
        self.db=sqlite3.connect(path);self.comparisons=0
        self.db.executescript('''
          PRAGMA journal_mode=DELETE; PRAGMA temp_store=FILE; PRAGMA cache_size=-8192;
          CREATE TABLE members(kind TEXT,group_id TEXT,record_id TEXT,record TEXT,PRIMARY KEY(kind,record_id));
          CREATE INDEX group_members ON members(kind,group_id);
          CREATE TABLE keys(kind TEXT,key_type TEXT,key_value TEXT,group_id TEXT,PRIMARY KEY(kind,key_type,key_value,group_id));
          CREATE TABLE companies(seq INTEGER PRIMARY KEY,record_id TEXT UNIQUE,group_id TEXT,run_id TEXT,company_id TEXT,outcome TEXT,investigated INTEGER,corroborated INTEGER,source_mode TEXT);
          CREATE TABLE persons(company_record_id TEXT,person_key TEXT,identified INTEGER,relevant INTEGER,published INTEGER,generated INTEGER,uncertain INTEGER,priority TEXT,PRIMARY KEY(company_record_id,person_key));
          CREATE TABLE websites(domain TEXT PRIMARY KEY,attempted INTEGER,accessed INTEGER,evidence_accessed INTEGER);
          CREATE TABLE sources(source_key TEXT PRIMARY KEY);
        ''')

    def add(self,kind,record_id,record,predicate):
        keys=identity_keys(kind,record);possible=set()
        for key_type,key_value in keys:
            possible.update(r[0] for r in self.db.execute('SELECT group_id FROM keys WHERE kind=? AND key_type=? AND key_value=?',(kind,key_type,key_value)))
        group=None
        for candidate in sorted(possible):
            supported=True
            for row in self.db.execute('SELECT record FROM members WHERE kind=? AND group_id=?',(kind,candidate)):
                self.comparisons+=1
                if self.comparisons>MAX_INDEX_COMPARISONS:raise ValueError('Identity grouping comparison budget exhausted; preserve partial package and use smaller partitions.')
                if not predicate(record,json.loads(row[0])):supported=False;break
            if supported:group=candidate;break
        group=group or kind+'-'+hashlib.sha256(record_id.encode()).hexdigest()[:24]
        self.db.execute('INSERT OR IGNORE INTO members VALUES(?,?,?,?)',(kind,group,record_id,json_text(record)))
        for key_type,key_value in keys:self.db.execute('INSERT OR IGNORE INTO keys VALUES(?,?,?,?)',(kind,key_type,key_value,group))
        return group

    def summary(self):
        self.db.commit()
        self.db.execute('''CREATE TEMP VIEW chosen_companies AS SELECT * FROM
          (SELECT *,ROW_NUMBER() OVER(PARTITION BY group_id ORDER BY investigated DESC,seq DESC) AS ordinal FROM companies)
          WHERE ordinal=1''')
        scalar=lambda sql:self.db.execute(sql).fetchone()[0]
        people=lambda where:scalar('SELECT COUNT(DISTINCT p.person_key) FROM persons p JOIN chosen_companies c ON c.record_id=p.company_record_id WHERE '+where)
        relevant="c.outcome='qualified' AND p.relevant=1"
        identified="c.outcome='qualified' AND p.identified=1"
        total=people(relevant);pub=people(relevant+' AND p.published=1')
        gen=people(relevant+' AND p.published=0 AND p.generated=1')
        uncertain=people(relevant+' AND p.published=0 AND p.generated=0 AND p.uncertain=1')
        identified_total=people(identified);identified_pub=people(identified+' AND p.published=1')
        identified_gen=people(identified+' AND p.published=0 AND p.generated=1')
        identified_uncertain=people(identified+' AND p.published=0 AND p.generated=0 AND p.uncertain=1')
        return {'raw_distinct_source_ids':scalar('SELECT COUNT(*) FROM sources'),
                'deduplicated_claimed_candidate_groups':scalar("SELECT COUNT(DISTINCT group_id) FROM members WHERE kind='candidate'"),
                'company_snapshot_observations':scalar('SELECT COUNT(*) FROM companies'),
                'page_evaluated_snapshot_observations':scalar('SELECT COUNT(*) FROM companies WHERE investigated=1'),
                'pipeline_qualified_snapshot_observations':scalar("SELECT COUNT(*) FROM companies WHERE outcome='qualified'"),
                'pipeline_qualified_observations_without_strict_target_identity_support':scalar("SELECT COUNT(*) FROM companies WHERE outcome='qualified' AND (investigated=0 OR corroborated=0)"),
                'conservative_unique_company_groups':scalar('SELECT COUNT(*) FROM chosen_companies'),
                'website_evidence_evaluated_unique_groups':scalar('SELECT COUNT(*) FROM chosen_companies WHERE investigated=1'),
                'actually_investigated_unique_corroborated_companies':scalar('SELECT COUNT(*) FROM chosen_companies WHERE investigated=1 AND corroborated=1'),
                'strict_identity_supported_qualified_company_groups':scalar("SELECT COUNT(*) FROM chosen_companies WHERE outcome='qualified' AND investigated=1 AND corroborated=1"),
                'pipeline_qualified_candidate_groups_without_strict_identity_support':scalar("SELECT COUNT(*) FROM chosen_companies WHERE outcome='qualified' AND (investigated=0 OR corroborated=0)"),
                'unique_usable_website_domains':scalar('SELECT COUNT(*) FROM websites'),
                'unique_website_domains_attempted':scalar('SELECT COUNT(*) FROM websites WHERE attempted=1'),
                'unique_website_domains_accessed':scalar('SELECT COUNT(*) FROM websites WHERE accessed=1'),
                'unique_website_domains_with_retained_page_evidence':scalar('SELECT COUNT(*) FROM websites WHERE evidence_accessed=1'),
                'unique_group_outcomes':dict(self.db.execute('SELECT outcome,COUNT(*) FROM chosen_companies GROUP BY outcome')),
                'qualified_groups_with_relevant_people':scalar("SELECT COUNT(DISTINCT c.group_id) FROM chosen_companies c JOIN persons p ON c.record_id=p.company_record_id WHERE c.outcome='qualified' AND p.relevant=1"),
                'qualified_groups_with_published_individual_email':scalar("SELECT COUNT(DISTINCT c.group_id) FROM chosen_companies c JOIN persons p ON c.record_id=p.company_record_id WHERE c.outcome='qualified' AND p.relevant=1 AND p.published=1"),
                'qualified_groups_with_generated_suggestions_only':scalar("SELECT COUNT(*) FROM chosen_companies c WHERE c.outcome='qualified' AND EXISTS(SELECT 1 FROM persons p WHERE p.company_record_id=c.record_id AND p.relevant=1 AND p.generated=1) AND NOT EXISTS(SELECT 1 FROM persons p WHERE p.company_record_id=c.record_id AND p.relevant=1 AND p.published=1)"),
                'qualified_identified_decision_makers':identified_total,'qualified_relevant_decision_makers':total,
                'qualified_identified_published_individual_email_people':identified_pub,
                'qualified_identified_generated_unverified_people':identified_gen,
                'qualified_identified_uncertain_email_people':identified_uncertain,
                'qualified_identified_without_individual_email_people':identified_total-identified_pub-identified_gen-identified_uncertain,
                'identified_published_individual_email_percent':round(100*identified_pub/identified_total,2) if identified_total else None,
                'qualified_relevant_published_individual_email_people':pub,'qualified_relevant_generated_unverified_people':gen,
                'qualified_relevant_uncertain_email_people':uncertain,'qualified_relevant_without_individual_email_people':total-pub-gen-uncertain,
                'published_individual_email_percent':round(100*pub/total,2) if total else None,
                'generated_unverified_percent':round(100*gen/total,2) if total else None,
                'published_or_suggested_unverified_percent':round(100*(pub+gen)/total,2) if total else None,
                'identity_comparisons':self.comparisons}


class Output:
    def __init__(self,folder):self.folder=folder;self.handles={};self.rows=Counter();self.writers={};self.bytes=0
    def emit(self,kind,value,csv_columns=None):
        encoded=(json_text(value)+'\n').encode('utf-8')
        if len(encoded)>MAX_ROW_BYTES:raise ValueError('A record exceeds the16MiB serialization limit; partial files retained.')
        if kind not in self.handles:self.handles[kind]=(self.folder/(kind+'.jsonl')).open('wb')
        self.handles[kind].write(encoded);self.rows[kind]+=1;self.bytes+=len(encoded)
        if csv_columns:
            if kind not in self.writers:
                stream=(self.folder/(kind+'.csv')).open('w',encoding='utf-8-sig',newline='')
                writer=csv.writer(stream);writer.writerow(csv_columns);self.writers[kind]=(stream,writer)
            self.writers[kind][1].writerow([csv_safe(value.get(c)) for c in csv_columns])
    def close(self):
        for stream in self.handles.values():stream.close()
        for stream,_ in self.writers.values():stream.close()


def candidate_record(candidate):
    data=candidate if isinstance(candidate,dict) else candidate.data
    from app.candidates import source_ids
    return {k:data.get(k) for k in ('name','legal_name','websites','coordinates','addresses','register_court','register_type','register_number')}|{'source_ids':source_ids(data)}


def safely_same_candidate(a,b):
    from app.candidates import same_identity
    from app.benchmark import norm
    # Stable source IDs identify claimed map records only, not proven entities.
    if set(a.get('source_ids') or []).intersection(b.get('source_ids') or []) and norm(a.get('name'))==norm(b.get('name')):return True
    return same_identity(a,b)


def publication_dates(person,state):
    """Use selected-email proof dates only, never the role/company timestamp."""
    email=str(state.get('email') or '').casefold();dates=[]
    proofs=state.get('email_publication_evidence') or person.get('evidence') or []
    for proof in proofs:
        if not isinstance(proof,dict):continue
        value=proof.get('value');field=proof.get('field')
        literal=value.get('email') if isinstance(value,dict) and field=='roles' else value.get('value') if isinstance(value,dict) else value
        if str(literal or '').casefold()!=email or field not in ('roles.email','roles','contacts','individual_email_publication'):continue
        if proof.get('url') and state.get('email_source_url') and proof['url']!=state['email_source_url']:continue
        date=proof.get('retrieved') or proof.get('collected_at') or proof.get('collected')
        if date and str(date) not in dates:dates.append(str(date))
    return dates


def comparison_person_eligible(company_outcome,person):
    """Primary provider cohort: all identified tiers, with relevance separate."""
    return company_outcome=='qualified' and person.get('is_decision_maker') is True


def package(args):
    from sqlalchemy import select,func,text
    from app.db import DB,Run,Snapshot,Company,Candidate,OutreachContact,OutreachAddress,OutreachMessage,OutreachEvent,OutreachSender
    from app.config import settings
    from app.assessment import assessment
    from app.benchmark import domain,read_table,norm
    from app.candidates import website_info
    from app.decision_makers import decision_makers_for
    from app.exporting import _export_people,_person_key
    from app.outreach import export_address_state
    from app.email_dashboard import load_dashboard
    from app.privacy import scrub,suppressed
    flags=('outreach_enable_prospects','outreach_outbound_delivery_enabled','outreach_automatic_delivery_enabled','outreach_mailbox_access_enabled')
    if any(getattr(settings,k) for k in flags):raise ValueError('All server-side delivery and mailbox access flags must remain false.')
    folder=Path(args.output).resolve()
    if folder.exists() and any(folder.iterdir()):raise ValueError('Output must be a new or empty directory; existing artifacts are never overwritten.')
    folder.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(folder).free<MIN_FREE_BYTES:raise ValueError('Less than1GiB available before export; no expansion allowed.')
    started=time.monotonic();output=Output(folder);index=IdentityIndex(folder/'identity-index.sqlite')
    manifest={'schema':'CompanyScout national benchmark package','version':VERSION,'status':'incomplete',
              'created_at':datetime.now(timezone.utc).isoformat(),'run_ids':args.run_id,'read_only_database':True,
              'source':'Actual retained production pipeline snapshots/candidates; no manual result injection or new research performed by this packager.',
              'limits':{'query_batch':20,'max_record_bytes':MAX_ROW_BYTES,'max_package_bytes':MAX_PACKAGE_BYTES,'minimum_free_bytes':MIN_FREE_BYTES,
                        'max_workbook_bytes':MAX_WORKBOOK_BYTES,'max_identity_comparisons':MAX_INDEX_COMPARISONS,
                        'max_operational_contacts':1000,'max_operational_addresses':10000,'max_operational_messages':10000,'max_operational_events':30000},
              'workbooks':[],'runs':[],'raw_source_observations':0,'selected_candidate_observations':0,
              'selected_candidates_run_counter_total':0,'deferred_candidate_observations':0,'website_attempt_snapshot_observations':0,'website_attempts_run_counter_total':0,'source_mode_observations':{},
              'delivery_flags':{k:False for k in flags},'dropcontact_comparison':'pending_no_authorised_reference_supplied',
              'definitions':{'actually_investigated_unique_corroborated_companies':'Unique pairwise-conservative legal-identity groups with website pages evaluated, explicit legal name/form, identity_match and no unresolved identity conflicts. Strong identity is complete court/type/number or full legal name+domain+published address. Raw/deferred/blocked-only records never satisfy this target count.',
                 'unique_group_outcomes':'Latest selected observation with assessed website evidence preferred over metadata-only deferral; ties follow explicitly supplied run order. Original observations remain separately exported.',
                 'qualification_scope':'Pipeline-qualified snapshots remain their genuine accepted outcomes. They are not independently proven unique legal companies: the stricter national target identity count is a separate denominator. Pipeline-qualified records can exceed the strict identity-supported target count without changing qualification standards.',
                 'conservative_unique_company_groups':'Mixed reporting groups: strong legal-identity groups plus unresolved Company-ID groups. Only actually_investigated_unique_corroborated_companies satisfies the strict national target, and strict_identity_supported_qualified_company_groups is its qualified subset.',
                 'candidate_groups':'Claimed source-business groups using stable source record IDs or existing pairwise candidate identity rules; never proof of legal identity.',
                 'website_attempts':'Run counters preserve all charged attempt observations, including interrupted work. Unique attempted/accessed domains use recorded first usable candidate URL and crawl decision; cached historical successes are counted separately as retained-page evidence.',
                 'person_denominator':'Relevant person-company relationships in chosen qualified company snapshots, recomputed with existing source-bound production helpers. Multiple addresses per person never increase covered-person counts.',
                 'workbooks':'Copied actual authenticated/RQ application exports, not recreated by this script. Default Companies contains qualified only; include-review scope is retained explicitly.',
                 'csv':'UTF-8 BOM; formula-triggering leading values receive an apostrophe. JSONL retains exact safe retained values.',
                 'unknown':'Missing remains null/empty; no registry verification, SMTP probing, sending or deliverability check.'}}
    source_modes=Counter();seq=0
    try:
        with DB() as db:
            db.execute(text('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY'))
            senders=list(db.scalars(select(OutreachSender)))
            if any(not s.paused or not s.emergency_stop for s in senders):raise ValueError('Every configured sender must remain paused with emergency stop enabled.')
            manifest['sender_state']='no_sender_configured' if not senders else 'all_paused_emergency_stop'
            for model,limit in ((OutreachContact,1000),(OutreachAddress,10000),(OutreachMessage,10000),(OutreachEvent,30000)):
                if db.scalar(select(func.count()).select_from(model))>limit:raise ValueError('Operational readmodel safety cap exceeded; use a separately reviewed scoped helper before packaging.')
            fingerprints=suppressed(db)
            dashboard_rows={r['id']:r for r in load_dashboard(db)[0]} if db.scalar(select(func.count()).select_from(OutreachContact)) else {}
            for run_id in args.run_id:
                run=db.get(Run,run_id)
                if not run:raise ValueError('Explicit run ID not found: '+run_id)
                if run.status not in ('completed','completed_with_warnings','cancelled','failed','interrupted'):raise ValueError('Only terminal or interrupted run checkpoints may be packaged: '+run_id)
                config={k:v for k,v in run.config.items() if k!='csv_text'}
                config=scrub(config,fingerprints) if fingerprints else config
                run_entry={'run_id':run.id,'status':run.status,'created':run.created,'started':run.started,'finished':run.finished,'config':config,'dataset':run.dataset,'counters':run.counters,'warnings':run.warnings}
                output.emit('runs',run_entry);manifest['runs'].append({'run_id':run.id,'generation':run.generation,'status':run.status,'counters':run.counters,'dataset_source_metrics':run.dataset.get('source_metrics')})
                manifest['raw_source_observations']+=int(run.dataset.get('raw_candidates') or 0)
                manifest['selected_candidates_run_counter_total']+=int(run.counters.get('selected') or 0)
                manifest['website_attempts_run_counter_total']+=int(run.counters.get('websites_attempted') or 0)
                for candidate in db.scalars(select(Candidate).where(Candidate.run_id==run_id).order_by(Candidate.id)).yield_per(20):
                    if candidate.status=='suppressed':
                        output.emit('candidates',{'run_id':run.id,'candidate_id':candidate.id,'status':'suppressed','data':{'suppressed':True}});continue
                    data=scrub(candidate.data,fingerprints) if fingerprints else candidate.data
                    c=candidate_record(data);group=index.add('candidate',candidate.id,c,safely_same_candidate)
                    usable=website_info(data)[0]
                    for website in usable:
                        host=domain(website)
                        if host:index.db.execute('INSERT OR IGNORE INTO websites VALUES(?,0,0,0)',(host,))
                    decision=data.get('crawl_decision') or {}
                    fresh_candidate=not run.config.get('evidence_replay_of') and data.get('processing_decision')!='cache_reused'
                    if usable and fresh_candidate and decision.get('attempted'):
                        index.db.execute('UPDATE websites SET attempted=1,accessed=MAX(accessed,?),evidence_accessed=MAX(evidence_accessed,?) WHERE domain=?',(int(bool(decision.get('page_count'))),int(bool(decision.get('page_count'))),domain(usable[0])))
                    for raw in data.get('discovery_records') or [data]:
                        source_id=raw.get('source_id') or raw.get('id')
                        if source_id:index.db.execute('INSERT OR IGNORE INTO sources VALUES(?)',(str(raw.get('source_adapter') or 'unknown')+'|'+str(source_id),))
                    decision=data.get('processing_decision')
                    deferred=candidate.status in ('pending','deferred') or decision in ('website_limit','candidate_limit')
                    manifest['deferred_candidate_observations']+=int(deferred)
                    manifest['selected_candidate_observations']+=int(decision!='candidate_limit')
                    output.emit('candidates',{'run_id':run.id,'candidate_id':candidate.id,'source_id':candidate.source_id,'candidate_group_id':group,'status':candidate.status,'deferred':deferred,'data':data})
                query=select(Snapshot).join(Company).where(Snapshot.run_id==run_id,Company.suppressed==False,Snapshot.outcome!='suppressed').order_by(Snapshot.company_id)
                for snap in db.scalars(query).yield_per(20):
                    data=scrub(snap.data,fingerprints) if fingerprints else snap.data
                    info=assessment(data);investigated=info['status']=='assessed';corroborated=corroborated_identity(data)
                    record_id=run.id+':'+snap.id;identity=company_identity(data)
                    if corroborated:group=index.add('company',record_id,identity,same_company)
                    else:group='unresolved-company-'+snap.company_id
                    seq+=1;mode=source_mode(data,run.config);source_modes[mode]+=1
                    index.db.execute('INSERT INTO companies VALUES(?,?,?,?,?,?,?,?,?)',(seq,record_id,group,run.id,snap.company_id,snap.outcome,int(investigated),int(corroborated),mode))
                    crawl=data.get('crawl') or {};attempted=bool(crawl.get('attempted')) and mode in ('fresh_live_crawl','fresh_live_attempt_no_pages')
                    manifest['website_attempt_snapshot_observations']+=int(attempted)
                    website_domain=domain(data.get('website') or '')
                    if website_domain:index.db.execute('INSERT INTO websites VALUES(?,?,?,?) ON CONFLICT(domain) DO UPDATE SET attempted=MAX(attempted,excluded.attempted),accessed=MAX(accessed,excluded.accessed),evidence_accessed=MAX(evidence_accessed,excluded.evidence_accessed)',(website_domain,int(attempted),int(investigated and attempted),int(investigated)))
                    company={'record_id':record_id,'run_id':run.id,'snapshot_id':snap.id,'company_id':snap.company_id,'company_group_id':group,
                             'outcome':snap.outcome,'assessment':info,'website_evidence_evaluated':investigated,'identity_corroborated':corroborated,'source_mode':mode,
                             'legal_name':data.get('legal_name'),'website':data.get('website'),'legal_form':data.get('legal_form'),'profiles':data.get('profiles'),
                             'selected_profiles':run.config.get('profiles'),'area_ids':run.config.get('area_ids'),'general_emails':[c.get('value') for c in data.get('contacts') or [] if c.get('kind')=='email' and c.get('association')=='company'],
                             'reasons':data.get('reasons'),'conflicts':data.get('conflicts'),'collected':data.get('collected'),'data':data}
                    output.emit('companies',company,['record_id','run_id','snapshot_id','company_id','company_group_id','outcome','website_evidence_evaluated','identity_corroborated','source_mode','legal_name','website','legal_form','profiles','area_ids','general_emails','reasons','conflicts','collected'])
                    if snap.outcome=='qualified':
                        output.emit('comparison-companies',{k:company[k] for k in ('company_id','legal_name','website')}|identity,
                                    ['company_id','legal_name','website','address','court','reg_type','reg_number'])
                    if snap.outcome=='needs_review' or data.get('conflicts'):output.emit('review-conflicts',{k:company[k] for k in ('record_id','company_id','outcome','assessment','reasons','conflicts')})
                    raw_people=decision_makers_for(data,snap.company_id)
                    states={(snap.company_id,_person_key(p)):export_address_state(db,snap.company_id,p,p.get('email'),dashboard_rows=dashboard_rows) for p in raw_people}
                    for person in _export_people(data,snap.company_id,states):
                        state=states.get((snap.company_id,_person_key(person))) or {}
                        published=bool(state.get('email') and state.get('generate') is False)
                        generated=bool(state.get('email') and state.get('generate') is True)
                        uncertain=bool(not published and not generated and (person.get('email_candidates') or state.get('email_candidates') or state.get('email_status') in ('needs_verification','needs_review')))
                        person_key=hashlib.sha256((group+'|'+norm(person.get('name'))).encode()).hexdigest()
                        index.db.execute('INSERT OR REPLACE INTO persons VALUES(?,?,?,?,?,?,?,?)',(record_id,person_key,int(person.get('is_decision_maker') is True),int(person.get('is_relevant_decision_maker') is True),int(published),int(generated),int(uncertain),person.get('priority')))
                        contact_id=db.scalar(select(OutreachContact.id).where(OutreachContact.company_id==snap.company_id,OutreachContact.person_id==person.get('person_id'))) if person.get('person_id') else None
                        email_dates=publication_dates(person,state)
                        person_row={'record_id':record_id+':'+str(person.get('person_id')),'company_record_id':record_id,'run_id':run.id,'snapshot_id':snap.id,'company_id':snap.company_id,'company_group_id':group,
                                    'person_id':person.get('person_id'),'contact_id':contact_id,'person_group_id':person_key,'company_outcome':snap.outcome,'source_mode':mode,
                                    'name':person.get('name'),'published_position':person.get('title'),'published_positions':person.get('titles'),'priority':person.get('priority'),
                                    'is_decision_maker':person.get('is_decision_maker'),'is_relevant_decision_maker':person.get('is_relevant_decision_maker'),'business_profile_relevance':person.get('business_profile_relevance'),
                                    'individual_email':state.get('email'),'generate':state.get('generate'),'email_classification':'publicly_attributed_work_email' if published else 'generated_unverified' if generated else 'needs_verification' if uncertain else 'not_found',
                                    'email_source_url':state.get('email_source_url'),'email_collected':email_dates[0] if len(email_dates)==1 else None,'email_source_dates':email_dates,
                                    'sent_count':state.get('sent_count'),'do_not_contact':state.get('do_not_contact'),'reason':state.get('reason'),'person':person,'operational_state':state}
                        output.emit('decision-makers',person_row,['record_id','company_record_id','run_id','snapshot_id','company_id','person_id','contact_id','person_group_id','company_outcome','source_mode','name','published_position','priority','is_decision_maker','is_relevant_decision_maker','business_profile_relevance','individual_email','generate','email_classification','email_source_url','email_collected','sent_count','do_not_contact','reason'])
                        if comparison_person_eligible(snap.outcome,person):
                            fields=['company_id','person_id','name','published_position','individual_email','generate','email_classification','email_source_url','email_collected','is_decision_maker','is_relevant_decision_maker']
                            output.emit('comparison-people',{k:person_row[k] for k in fields},fields)
                    if seq%20==0:
                        index.db.commit()
                        if shutil.disk_usage(folder).free<MIN_FREE_BYTES or output.bytes>MAX_PACKAGE_BYTES:raise ValueError('Package disk budget reached; partial output retained without claiming completion.')
            manifest['metrics']=index.summary()
            manifest['source_mode_observations']=dict(source_modes)
            db.rollback()  # read-only transaction; never commit application data
        output.close()
        if args.workbook_index:
            items=workbook_inputs(args.workbook_index)
            generations={r['run_id']:r['generation'] for r in manifest['runs']}
            for item in items:
                if item.get('run_id') not in args.run_id:raise ValueError('Workbook is outside the explicit selected runs.')
                if item.get('generation') is not None and item['generation']!=generations[item['run_id']]:continue
                if item.get('download_http_status') not in (None,200):raise ValueError('Workbook metadata does not report a successful authenticated download.')
                source=Path(item['path']).resolve()
                if not source.is_file() or source.suffix.lower()!='.xlsx' or source.stat().st_size>MAX_WORKBOOK_BYTES:raise ValueError('Workbook absent, unsupported or over20MiB; no replacement generated.')
                if item.get('sha256') and item['sha256']!=digest(source):raise ValueError('Authenticated-download hash does not match supplied workbook.')
                if item.get('bytes') is not None and item['bytes']!=source.stat().st_size:raise ValueError('Authenticated-download byte count does not match supplied workbook.')
                company_rows,meta=read_table(source,'Companies')
                if len(company_rows)>500:raise ValueError('A workbook exceeds the500qualified-company partition limit.')
                if any(r.get('Qualification status')!='qualified' for r in company_rows):raise ValueError('Default Companies worksheet contains a nonqualified result.')
                if meta['formula_cells_ignored_or_flagged']:raise ValueError('Workbook contains formulas; expected literal application export.')
                details,_=read_table(source,'Run details')
                if not any(r.get('Setting')=='Run ID' and r.get('Value')==item['run_id'] for r in details):raise ValueError('Workbook does not contain the declared run ID.')
                name='CompanyScout-'+item['run_id']+'.xlsx';target=folder/name
                if target.exists():raise ValueError('Repeated workbook run ID; no artifact overwritten.')
                shutil.copyfile(source,target)
                manifest['workbooks'].append({'run_id':item['run_id'],'generation':item.get('generation'),'export_id':item.get('export_id'),'download_http_status':item.get('download_http_status'),'path':name,'bytes':target.stat().st_size,'sha256':digest(target),'qualified_company_rows':len(company_rows)})
            manifest['styled_export_status']='complete_for_selected_runs' if {r['run_id'] for r in manifest['workbooks']}==set(args.run_id) else 'partial_selected_runs_missing_workbook'
        else:manifest['styled_export_status']='pending_actual_authenticated_downloads'
        manifest['status']='complete';manifest['duration_seconds']=round(time.monotonic()-started,3)
        manifest['files']=[{'path':p.name,'bytes':p.stat().st_size,'sha256':digest(p)} for p in sorted(folder.iterdir()) if p.is_file() and p.name!='manifest.json']
        manifest['total_file_bytes']=sum(f['bytes'] for f in manifest['files'])
        if manifest['total_file_bytes']>MAX_PACKAGE_BYTES:raise ValueError('Final package exceeds the2GiB output budget.')
        (folder/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
        return manifest
    except BaseException as exc:
        output.close();manifest.update(status='incomplete',error=type(exc).__name__+': '+str(exc),duration_seconds=round(time.monotonic()-started,3))
        (folder/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
        raise
    finally:index.db.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id',action='append',help='Explicit terminal/interrupted real research run ID; repeat in intended snapshot precedence order')
    parser.add_argument('--checkpoint',help='National runner benchmark-checkpoint.json; IDs must be within this runs map')
    parser.add_argument('--output',required=True,help='New/empty package directory; existing files are never overwritten')
    parser.add_argument('--workbook-index',help='Local JSON index/file or metadata directory for already downloaded real application XLSX exports')
    args=parser.parse_args()
    try:args.run_id=selected_run_ids(args.run_id,args.checkpoint)
    except ValueError as exc:parser.error(str(exc))
    result=package(args)
    print(json.dumps({'status':result['status'],'metrics':result['metrics'],'styled_export_status':result['styled_export_status']},ensure_ascii=False))


if __name__=='__main__':main()
