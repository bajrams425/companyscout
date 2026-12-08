"""Copy one eligible frozen run using a read-only, repeatable-read transaction.

No API status helpers, source requests, queues or production mutations are used.
The output is internal input to the reporting assembler, not a raw-data claim.
"""
import copy
import hashlib
import json
import sys
from pathlib import Path
from sqlalchemy import select
from app.db import DB, Run, Candidate, Snapshot, Company, now
from app.candidates import source_ids
from app.privacy import suppressed, fingerprint, scrub


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,default=str).encode()).hexdigest()


def clean(data,fps):
    if not fps:return copy.deepcopy(data)
    # Existing suppression semantics on a copy only. Do not turn historical
    # roles into newly derived decision-maker records for this reporting task.
    stored=copy.deepcopy(data.get('decision_makers'))
    out=scrub(data,fps)
    out.pop('decision_makers',None)
    if stored is not None:
        wrapper=scrub({'contacts':[],'roles':[],'evidence':[],'stored_named_contacts':stored},fps)
        out['decision_makers']=wrapper.get('stored_named_contacts',[])
    return out


def main():
    destination=Path(sys.argv[1])
    destination.parent.mkdir(parents=True,exist_ok=True)
    with DB() as db:
        db.connection().exec_driver_sql('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        possible=[]
        for r in db.scalars(select(Run).order_by(Run.created.desc())):
            if any(p.get('name')=='Marketing agencies & services' for p in r.config.get('profiles',[])) and any(a.get('name')=='Hannover' for a in r.config.get('areas',[])):
                possible.append(r)
        if not possible:raise ValueError('No saved Hannover run contains the required ordinary profile.')
        run=possible[0]
        if run.status in ('running','queued'):raise ValueError('Latest eligible run is active; no job was interrupted. Retry reporting after it stops.')
        cs=list(db.scalars(select(Candidate).where(Candidate.run_id==run.id).order_by(Candidate.id)))
        ss=list(db.scalars(select(Snapshot).where(Snapshot.run_id==run.id).order_by(Snapshot.id)))
        companies={c.id:c for c in db.scalars(select(Company).where(Company.id.in_([s.company_id for s in ss])))}
        fps=suppressed(db)
        original={'run':{'id':run.id,'title':run.title,'status':run.status,'phase':run.phase,'created':run.created,'started':run.started,'finished':run.finished,
                         'config':{k:v for k,v in run.config.items() if k!='csv_text'},'dataset':{k:v for k,v in run.dataset.items() if k not in ('collection','taxonomy')},
                         'counters':run.counters,'warnings':run.warnings,'error':run.error},
                  'candidates':[{'id':c.id,'source_id':c.source_id,'status':c.status,'data':c.data} for c in cs],
                  'snapshots':[{'id':s.id,'company_id':s.company_id,'outcome':s.outcome,'rank':s.rank,'data':s.data} for s in ss]}
        before=digest(original)
        omitted_c=omitted_s=0; candidates=[];snapshots=[]
        for c in cs:
            if c.status=='suppressed' or c.data.get('suppressed') or any(fingerprint(v) in fps for v in source_ids(c.data)):
                omitted_c+=1;continue
            data=clean(c.data,fps)
            children=[]
            for child in data.get('discovery_records') or []:
                if any(fingerprint(v) in fps for v in source_ids(child)):continue
                children.append(child)
            if 'discovery_records' in data:data['discovery_records']=children
            candidates.append({'id':c.id,'source_id':c.source_id,'status':c.status,'data':data})
        for s in ss:
            company=companies.get(s.company_id)
            if s.outcome=='suppressed' or s.data.get('suppressed') or not company or company.suppressed or fingerprint(company.identity_key) in fps:
                omitted_s+=1;continue
            snapshots.append({'id':s.id,'company_id':s.company_id,'outcome':s.outcome,'rank':s.rank,'data':clean(s.data,fps)})
        # Check that reporting transforms did not mutate the original copied
        # values. MVCC gives all tables one database snapshot without blocking
        # a worker; a separate final capture verifies the live source again.
        after=digest(original)
        result={'captured_at':now().isoformat(),'selection':{'method':'Newest saved Hannover run with the exact frozen Marketing agencies & services profile.',
                 'eligible_runs':[{'id':r.id,'created':r.created.isoformat(),'status':r.status} for r in possible],
                 'poleposition_present':any('poleposition' in json.dumps(c['data']).casefold().replace('-','') for c in candidates)},
                'run':original['run'],'candidates':candidates,'snapshots':snapshots,
                'integrity':{'before_sha256':before,'after_sha256':after,'equal':before==after,'transaction':'REPEATABLE READ, READ ONLY',
                             'candidate_rows_before':len(cs),'snapshot_rows_before':len(ss)},
                'suppression':{'candidates_omitted':omitted_c,'results_omitted':omitted_s,'records_scrubbed':len(fps)>0,
                               'note':'Suppressed rows are excluded; contact suppression reapplied only to copied payloads. No current-company enrichment or newly derived contacts are imported.'}}
        if before!=after:raise ValueError('Internal source copy changed during reporting.')
        # Never include runtime settings, accounts, sessions or connection data.
        forbidden=('database_url','valkey_url','session_secret','password_hash','authorization','csrf','access_token','refresh_token')
        def check(value):
            if isinstance(value,dict):
                for k,v in value.items():
                    if str(k).casefold() in forbidden:raise ValueError('Credential-like key refused in package input.')
                    check(v)
            elif isinstance(value,list):
                for item in value:check(item)
        check(result)
        destination.write_text(json.dumps(result,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
        print(json.dumps({'run_id':run.id,'capture':str(destination),'candidates':len(candidates),'results':len(snapshots),'suppression':result['suppression'],'sha256':before}))


if __name__=='__main__':main()
