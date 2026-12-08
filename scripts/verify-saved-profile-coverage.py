"""Replay the exact production SQL over the entire saved real Overture pool.

No provider request, company crawl, run creation or result persistence. Input is
all retained Overture source records, not a manually inserted target company.
"""
import ast,copy,inspect,json,sys
from pathlib import Path
sys.path.insert(0,'/app')
import duckdb
import pyarrow as pa
from shapely.geometry import Point,shape
from sqlalchemy import select
from app.db import DB,Run,Candidate,Profile
from app import discovery
from app.candidates import priority,priority_details,merge_candidates
from app.osm_discovery import matched_tags

folder=Path('/data/filter-diagnosis');folder.mkdir(exist_ok=True,parents=True)
with DB() as db:
    db.connection().exec_driver_sql('SET TRANSACTION READ ONLY')
    saved=db.get(Run,'d326669a-dca5-4331-87be-3d3e243bf530');recent=db.get(Run,'2935c30b-ea2d-4ae0-8e49-2fd5802d5657')
    records={r['source_id']:r for c in db.scalars(select(Candidate).where(Candidate.run_id==saved.id)) for r in c.data.get('discovery_records') or [c.data] if r.get('source_adapter')=='overture'}
    osm_records={r['source_id']:r for c in db.scalars(select(Candidate).where(Candidate.run_id==saved.id)) for r in c.data.get('discovery_records') or [c.data] if r.get('source_adapter')=='osm'}
    assert len(records)==saved.dataset['raw_by_source']['overture']==874
    assert saved.dataset['source_metrics']['overture']['omitted_by_source_cap']==0
    assert saved.config['geometry']==recent.config['geometry'] and saved.dataset['release']==recent.dataset['release']
    profiles={p.name:{'id':p.id,'name':p.name,**p.config} for p in db.scalars(select(Profile))}
    original_ids={c.source_id for c in db.scalars(select(Candidate).where(Candidate.run_id==recent.id))}
    geometry=recent.config['geometry']
taxonomy=pa.struct([('primary',pa.string()),('hierarchy',pa.list_(pa.string())),('alternates',pa.list_(pa.string()))])
schema=pa.schema([('id',pa.string()),('taxonomy',taxonomy),('bbox',pa.struct([('xmin',pa.float64()),('ymin',pa.float64())]))])
table=pa.Table.from_pylist([{'id':r['source_id'],'taxonomy':r['taxonomy'],'bbox':r['bbox']} for r in records.values()],schema=schema)
tree=ast.parse(inspect.getsource(discovery.discover))
query=next(n.value.value for n in ast.walk(tree) if isinstance(n,ast.Assign) and isinstance(n.value,ast.Constant) and isinstance(n.value.value,str) and n.value.value.lstrip().startswith('SELECT * FROM regional WHERE'))
polygon=shape(geometry);w,s,e,n=polygon.bounds
con=duckdb.connect(config={'memory_limit':'256MB','threads':'1'});con.register('regional',table)
cases=[['Marketing consulting'],['IT consulting','Marketing consulting'],['Marketing agencies & services'],['IT consulting','Marketing agencies & services'],
       ['Process automation & IT consulting'],['Marketing agencies & services','Process automation & IT consulting'],['Validation · Marketing agencies'],['Validation · Process automation']]
output=[]
for names in cases:
    selected=[profiles[name] for name in names];keys=sorted({k for p in selected for k in p['taxonomy']})
    matches=[records[row[0]] for row in con.execute(query,[w,e,s,n,keys,keys,keys]).fetchall() if polygon.covers(Point(records[row[0]]['coordinates']))]
    ordered=sorted(matches,key=lambda r:priority(r,selected));ids={r['source_id'] for r in ordered}
    target=next((r for r in ordered if r['source_id']=='8639ff9a-f514-4a95-84f3-1b14e32ace98'),None)
    if names==['IT consulting','Marketing consulting']:assert ids==original_ids,'Saved production UI run and replay disagree.'
    osm_matches=[]
    for raw in osm_records.values():
        strength=matched_tags(raw.get('osm_tags') or {},selected)
        if strength:
            mapped=copy.deepcopy(raw);mapped['osm_profile_strength']=strength;osm_matches.append(mapped)
    combined={}
    for limit in (200,1000):
        merged=merge_candidates([*ordered[:limit],*osm_matches],selected)
        position=next((index+1 for index,c in enumerate(merged) if '8639ff9a-f514-4a95-84f3-1b14e32ace98' in c.get('source_ids',[])),None)
        combined[str(limit)]={'retained_deduplicated':len(merged),'target_queue_rank_before_cache':position,'within_processing_cap':position is not None and position<=limit}
    output.append({'profiles':names,'categories':keys,'matches':len(matches),'target_present':target is not None,'osm_matches':len(osm_matches),'combined':combined,
                   'target_source_rank_before_cache_and_dedup':ordered.index(target)+1 if target else None,
                   'within_source_cap_200':bool(target and target in ordered[:200]),'within_source_cap_1000':bool(target and target in ordered[:1000]),
                   'priority':priority_details(target,selected) if target else None})
con.close()
result={'method':'Exact production SQL, all 874 frozen real Overture records; zero HTTP requests and zero database mutations',
        'release':saved.dataset['release'],'matched_user_run_ids_exactly':True,'query':query,'checks':output}
(folder/'coverage-replay.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(output,ensure_ascii=True))
