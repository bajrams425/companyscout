"""Read existing run filters; inspect real local OSM through the adapter."""
import json
import sys
sys.path.insert(0,'/app')
from pathlib import Path
from app.db import DB, Run
from app.osm_discovery import discover
from app.candidates import merge_candidates, website_info, canonical_domain

with DB() as db:
    config=dict(db.get(Run,'a851af04-56cd-4ba9-b3cf-df434d9f3d41').config)
    config['max_candidates']=1000
    result=discover({'config':config})
Path('/reports/osm-evaluation.json').write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8')
old=json.loads(Path('/data-reports/discovery-validation/final-candidates.json').read_text(encoding='utf-8-sig'))
o=[c['raw'] for c in old['candidates']]
merged=merge_candidates(o+result['candidates'],config['profiles'])
print(json.dumps({'osm':result['metrics'],'overture_sample':len(o),'merged':len(merged),'new_usable':sum(c['source_adapter']=='osm' and bool(website_info(c)[0]) for c in merged),'domain_overlap':len({canonical_domain(u) for c in o for u in c.get('websites') or []}&{canonical_domain(u) for c in result['candidates'] for u in c.get('websites') or []})},ensure_ascii=False))
