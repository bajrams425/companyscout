"""Read-only, frozen-cohort audit. No discovery or crawling is performed."""
import json,sys
from pathlib import Path
sys.path.insert(0,'/app')
from sqlalchemy import select
from app.db import DB,Run,Candidate,Snapshot

out=Path('/data/discovery-optimisation');out.mkdir(exist_ok=True,parents=True)
with DB() as db:
    runs=[]
    for run in db.scalars(select(Run).order_by(Run.created)):
        if run.config.get('source') not in ('overture','both','osm') or not run.dataset.get('discovery_complete'):continue
        candidates=list(db.scalars(select(Candidate).where(Candidate.run_id==run.id,Candidate.status!='suppressed')))
        if len(candidates)<40:continue
        snaps=list(db.scalars(select(Snapshot).where(Snapshot.run_id==run.id)))
        runs.append({'id':run.id,'title':run.title,'config':{k:v for k,v in run.config.items() if k!='csv_text'},'dataset':{k:v for k,v in run.dataset.items() if k not in ('collection','taxonomy')},'counters':run.counters,
                     'candidates':[{'id':c.id,'source_id':c.source_id,'status':c.status,'data':c.data} for c in candidates],
                     'snapshots':[{'company_id':s.company_id,'outcome':s.outcome,'data':s.data} for s in snaps]})
(out/'frozen-cohorts.json').write_text(json.dumps(runs,ensure_ascii=False,default=str),encoding='utf-8')
print(json.dumps([{'id':r['id'],'title':r['title'],'n':len(r['candidates']),'attempts':r['counters'].get('websites_attempted'),'qualified':r['counters'].get('qualified')} for r in runs],ensure_ascii=True))
