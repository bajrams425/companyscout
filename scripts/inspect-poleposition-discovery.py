"""Read-only selection audit of the original unseeded run; never changes its order."""
import json,sys
from pathlib import Path
sys.path.insert(0,'/app')
from sqlalchemy import select
from app.db import DB,Run,Candidate
from app.candidates import priority

folder=Path('/reports');rid=json.loads((folder/'unseeded-overture-run.json').read_text())['id']
with DB() as db:
    run=db.get(Run,rid);candidates=list(db.scalars(select(Candidate).where(Candidate.run_id==rid)))
    ordered=sorted(candidates,key=lambda c:priority(c.data,run.config['profiles']))
    targets=[]
    for rank,c in enumerate(ordered,1):
        if 'poleposition' not in json.dumps(c.data).lower().replace('-','').replace(' ',''):continue
        targets.append({'priority_rank':rank,'source_id':c.source_id,'raw':c.data,'status':c.status})
    fields=('source','country','geography_mode','area_ids','profiles','legal_forms','max_candidates','max_websites','max_pages','refresh')
    result={'run_id':rid,'request_filters':{k:run.config.get(k) for k in fields},'started':run.started.isoformat(),
        'targets':targets,'source_metrics':run.dataset.get('source_metrics'),'priority_metadata':run.dataset.get('prioritisation')}
(folder/'discovery-target.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps([{'name':t['raw']['name'],'rank':t['priority_rank'],'priority':t['raw']['priority'],'decision':t['raw']['processing_decision']} for t in targets],ensure_ascii=True))
