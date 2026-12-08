"""Internal validation: freeze actual cohorts and requalify retained evidence.

No expected company facts are supplied. No new crawling is permitted in these
jobs. The immutable source snapshots, source dates and original runs survive.
"""
import sys,json,copy
sys.path.insert(0,'/app')
from app.db import DB,Run,Candidate
from app.jobs import enqueue
from app.qualification import QUALIFICATION_VERSION
from sqlalchemy import select

spec=json.load(sys.stdin);result={}
with DB() as db:
    parents={city:db.get(Run,rid) for city,rid in spec['parents'].items()}
    if any(not r or r.status not in ('completed','completed_with_warnings') for r in parents.values()):
        raise SystemExit('All original city runs must complete before source-evidence revalidation.')
    for city,parent in parents.items():
        config=copy.deepcopy(parent.config);config.update(refresh=False,evidence_replay_of=parent.id)
        dataset=copy.deepcopy(parent.dataset)
        dataset.pop('revalidated_by_run',None);dataset.pop('revalidation_policy',None)
        dataset['evidence_revalidation']={'source_run':parent.id,'qualification_version':QUALIFICATION_VERSION,
                                         'network_policy':'Retained source snapshots only; no new website fetches or discovery.',
                                         'original_counters':parent.counters,'original_finished':parent.finished.isoformat()}
        keys=('discovered','raw_candidates','selected','deferred','no_website','no_usable_website','closed_or_suspect')
        run=Run(user_id=parent.user_id,title=parent.title+' · evidence revalidation',config=config,dataset=dataset,
                counters={k:parent.counters.get(k,0) for k in keys})
        db.add(run);db.flush()
        parent.dataset={**parent.dataset,'revalidated_by_run':run.id,'revalidation_policy':QUALIFICATION_VERSION}
        for earlier in db.scalars(select(Run).where(Run.config['evidence_replay_of'].as_string()==parent.id)):
            if earlier.id!=run.id:
                earlier.dataset={**earlier.dataset,'revalidated_by_run':run.id,'revalidation_policy':QUALIFICATION_VERSION}
        for source in db.scalars(select(Candidate).where(Candidate.run_id==parent.id)):
            raw=copy.deepcopy(source.data)
            status='pending' if source.status=='done' else source.status
            if status=='pending':
                raw.pop('processing_decision',None);raw.pop('crawl_decision',None)
            db.add(Candidate(run_id=run.id,source_id=source.source_id,data=raw,status=status))
        result[city]={'id':run.id,'source_run':parent.id}
    db.commit()
    for value in result.values():
        run=db.get(Run,value['id']);run.job_id=enqueue(run)
    db.commit()
print(json.dumps(result))
