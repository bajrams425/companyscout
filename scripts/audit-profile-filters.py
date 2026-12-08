"""Read-only saved-filter diagnosis. No discovery, crawling or DB mutation."""
import hashlib,json,sys
from pathlib import Path
sys.path.insert(0,'/app')
from sqlalchemy import select,func
from shapely.geometry import shape,Point
from app.db import DB,Run,Profile,Candidate,Snapshot,Company

def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,default=str,ensure_ascii=False).encode()).hexdigest()
folder=Path('/data/filter-diagnosis');folder.mkdir(exist_ok=True,parents=True)
with DB() as db:
    db.connection().exec_driver_sql('SET TRANSACTION READ ONLY')
    profiles=[{'id':p.id,'name':p.name,**p.config} for p in db.scalars(select(Profile).order_by(Profile.name))]
    target_run=db.get(Run,'2935c30b-ea2d-4ae0-8e49-2fd5802d5657')
    if target_run is None:raise ValueError('Supplied run not found.')
    saved=[]
    for rid in ('b96ee598-87dc-41ed-915a-45142faa94e7','d326669a-dca5-4331-87be-3d3e243bf530',target_run.id):
        r=db.get(Run,rid)
        if r is None:continue
        candidates=list(db.scalars(select(Candidate).where(Candidate.run_id==rid).order_by(Candidate.source_id)))
        snapshots=list(db.scalars(select(Snapshot).where(Snapshot.run_id==rid).order_by(Snapshot.id)))
        targets=[c for c in candidates if 'poleposition' in json.dumps(c.data).casefold().replace('-','').replace(' ','')]
        saved.append({'id':r.id,'title':r.title,'status':r.status,'config':{k:v for k,v in r.config.items() if k!='csv_text'},
                      'dataset':{k:v for k,v in r.dataset.items() if k not in ('collection','taxonomy')},'counters':r.counters,
                      'targets':[{'source_id':c.source_id,'status':c.status,'data':c.data} for c in targets],
                      'candidate_count':len(candidates),'snapshot_count':len(snapshots),
                      'integrity':{'run':digest({'config':r.config,'dataset':r.dataset,'counters':r.counters,'status':r.status,'warnings':r.warnings,'error':r.error}),
                                   'candidates':digest([(c.id,c.source_id,c.status,c.data) for c in candidates]),
                                   'snapshots':digest([(s.id,s.company_id,s.outcome,s.rank,s.data) for s in snapshots])}})
    record=next(c['data'] for r in saved for c in r['targets'] if c['source_id']=='8639ff9a-f514-4a95-84f3-1b14e32ace98')
    tax=record['taxonomy'];categories={tax.get('primary'),*(tax.get('hierarchy') or []),*(tax.get('alternates') or [])}
    checks=[]
    for r in saved:
        keys={k for p in r['config']['profiles'] for k in p['taxonomy']}
        checks.append({'run_id':r['id'],'searched_categories':sorted(keys),'category_intersection':sorted(categories&keys),
                       'point_inside':shape(r['config']['geometry']).covers(Point(record['coordinates'])),
                       'geometry_sha256':digest(r['config']['geometry']),'release':r['dataset'].get('release')})
    counts={cls.__tablename__:db.scalar(select(func.count()).select_from(cls)) for cls in (Run,Candidate,Snapshot,Company)}
    result={'profiles':profiles,'runs':saved,'filter_checks':checks,'row_counts':counts,
            'active_runs':[{'id':r.id,'title':r.title,'status':r.status} for r in db.scalars(select(Run).where(Run.status.in_(['running','queued'])))]}
name=sys.argv[1] if len(sys.argv)>1 else 'before.json'
(folder/name).write_text(json.dumps(result,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
print(json.dumps({'profiles':profiles,'filter_checks':checks,'runs':[{'id':r['id'],'title':r['title'],'counters':r['counters'],'profiles':[(p['name'],p['taxonomy']) for p in r['config']['profiles']],'source_metrics':r['dataset'].get('source_metrics'),'target_count':len(r['targets'])} for r in saved],'active_runs':result['active_runs']},ensure_ascii=True))
