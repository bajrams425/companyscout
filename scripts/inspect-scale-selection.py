"""Read-only, same-pool comparison with the pre-task priority tuple."""
import json,sys
from pathlib import Path
sys.path.insert(0,'/app')
from sqlalchemy import select
from app.db import DB,Run,Candidate
from app.candidates import profile_strength
from app.network import normalize_url
root=Path('/reports');result={}
def old_usable(record):
    for value in record.get('websites') or []:
        try:normalize_url(value);return True
        except (ValueError,TypeError):pass
    return False
with DB() as db:
    for city in ('berlin','hamburg','munich'):
        rid=json.loads((root/f'{city}-run.json').read_text())['id'];run=db.get(Run,rid)
        candidates=db.scalars(select(Candidate).where(Candidate.run_id==rid,Candidate.status!='suppressed')).all()
        ordered=sorted(candidates,key=lambda c:(c.data.get('operating_status')=='permanently_closed',not old_usable(c.data),-profile_strength(c.data,run.config['profiles']),-float(c.data.get('confidence') or 0),c.source_id))
        reference=[c.source_id for c in ordered if old_usable(c.data) and c.data.get('operating_status')!='permanently_closed'][:80]
        actual=[c for c in candidates if c.data.get('crawl_decision',{}).get('attempted')]
        ids={c.source_id for c in actual}
        source_counts={'overture_only':0,'osm_only':0,'agreement':0}
        for c in actual:
            sources={r['source_adapter'] for r in c.data.get('discovery_records') or [c.data]}
            source_counts['agreement' if {'overture','osm'}<=sources else ('osm_only' if 'osm' in sources else 'overture_only')]+=1
        result[city]={'actual_attempts':len(ids),'legacy_reference_top80':len(reference),'overlap':len(ids&set(reference)),
                      'new_order_only':len(ids-set(reference)),'actual_attempt_source_groups':source_counts,
                      'reference_ids':reference,'actual_ids':sorted(ids)}
(root/'selection-comparison.json').write_text(json.dumps(result),encoding='utf-8')
print(json.dumps({k:{x:v for x,v in value.items() if not x.endswith('_ids')} for k,value in result.items()}))
