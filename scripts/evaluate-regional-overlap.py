"""Bounded discovery-only overlap check; no company websites are requested."""
import json
import sys
from pathlib import Path
sys.path.insert(0,'/app')
from app.db import DB,Run
from app.discovery import discover
from app.sources import resolve_release,taxonomy
from app.candidates import merge_candidates,website_info,canonical_domain

with DB() as db:
    original=db.get(Run,'a851af04-56cd-4ba9-b3cf-df434d9f3d41')
    config=dict(original.config);release=original.dataset['release']
config['max_candidates']=1000
dataset=resolve_release(release);dataset['taxonomy']=taxonomy()
result=discover({'config':config,'dataset':dataset})
osm_report=json.loads(Path('/reports/osm.json').read_text(encoding='utf-8'))
osm=[r for c in osm_report['candidates'] for r in c['source_records']]
merged=merge_candidates(result['candidates']+osm,config['profiles'])
def domains(records):return {canonical_domain(url) for c in records for url in website_info(c)[0]}-{None}
o_domains=domains(result['candidates']);osm_domains=domains(osm)
cross=[c for c in merged if {r['source_adapter'] for r in c['discovery_records']}=={'osm','overture'}]
osm_new=[c for c in merged if c['source_adapter']=='osm' and not any(r['source_adapter']=='overture' for r in c['discovery_records'])]
summary={'release':release,'source_ceiling':1000,'overture_candidates':len(result['candidates']),
         'overture_unique_domains':len(o_domains),'osm_candidates':len(osm),'osm_unique_domains':len(osm_domains),
         'overlapping_domains':len(o_domains & osm_domains),'additional_osm_domains':len(osm_domains-o_domains),
         'cross_source_groups':len(cross),'osm_only_groups':len(osm_new),
         'osm_only_usable_groups':sum(bool(website_info(c)[0]) for c in osm_new),
         'osm_groups_with_usable_unseen_domains':sum(bool(domains([c])) and not bool(domains([c]) & o_domains) for c in osm_new),
         'metrics':result['metrics']}
Path('/reports/regional-overlap.json').write_text(json.dumps({'summary':summary,'overture_candidates':result['candidates'],'cross_source_groups':cross},ensure_ascii=False),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False))
