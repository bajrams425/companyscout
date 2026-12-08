"""Read-only persisted candidate/snapshot diagnostic export; no crawl or mutation."""
import json
import sys
import uuid
sys.path.insert(0,'/app')
from sqlalchemy import select
from app.db import DB,Run,Candidate,Snapshot
rid=str(uuid.UUID(sys.argv[1]))
with DB() as db:
    run=db.get(Run,rid)
    if not run:raise SystemExit('Run not found')
    snapshots=db.scalars(select(Snapshot).where(Snapshot.run_id==rid)).all()
    report={'run':{'id':run.id,'title':run.title,'status':run.status,'created':run.created.isoformat(),'finished':run.finished.isoformat() if run.finished else None,'config':{k:v for k,v in run.config.items() if k not in ('geometry','csv_text')},'counters':run.counters,'warnings':run.warnings,'error':run.error,'dataset':{k:v for k,v in run.dataset.items() if k not in ('collection','taxonomy')}},'candidates':[]}
    for candidate in db.scalars(select(Candidate).where(Candidate.run_id==rid).order_by(Candidate.source_id)):
        report['candidates'].append({'id':candidate.id,'status':candidate.status,'raw':candidate.data,'results':[s.data for s in snapshots if candidate.source_id in s.data.get('candidate_ids',[])]})
    print(json.dumps(report,ensure_ascii=False,default=str))
