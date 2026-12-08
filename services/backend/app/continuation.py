"""Continue frozen discovery queues without repeating completed validations."""
from sqlalchemy import select,func
from .db import Candidate,Snapshot,now
from .candidates import saved_order
from .config import settings
from .request_budget import charged


def progress(db,run):
    records=list(db.scalars(select(Candidate).where(Candidate.run_id==run.id)))
    available=[c for c in records if c.status!='suppressed']
    legacy=[c for c in available if c.status=='done' and (c.data.get('crawl_decision') or {}).get('skip_reason')=='website_limit']
    remaining=sum(c.status in ('pending','deferred') for c in available)+len(legacy)
    return {'discovered':len(available),'remaining':remaining,'deferred':sum(c.status=='deferred' for c in available)+len(legacy),
            'attempted_candidates':sum(bool((c.data.get('crawl_decision') or {}).get('attempted')) and c.data.get('processing_decision')!='cache_reused' for c in available),
            'cached_candidates':sum(c.data.get('processing_decision')=='cache_reused' for c in available),
            'processed':sum(c.status=='done' for c in available)-len(legacy),'suppressed':len(records)-len(available),
            'can_continue':remaining>0 and not run.config.get('evidence_replay_of') and charged(run.counters)<settings.request_budget and run.counters.get('websites_attempted',0)<1000 and sum(c.status=='done' for c in available)-len(legacy)<1000}


def prepare_continuation(db,run,body):
    if run.status not in ('completed','completed_with_warnings','cancelled','interrupted','failed'):
        raise ValueError('Only stopped runs can continue.')
    if not run.dataset.get('discovery_complete') or run.config.get('evidence_replay_of'):
        raise ValueError('Continuation needs a saved discovery pool, not an evidence replay.')
    info=progress(db,run)
    if not info['can_continue']:raise ValueError('No eligible candidates remain, or the cumulative safety ceiling was reached.')
    records=list(db.scalars(select(Candidate).where(Candidate.run_id==run.id,Candidate.status!='suppressed')))
    # Legacy runs stored website-budget skips as done review snapshots. They have
    # never been assessed. Reopen only these; keep every actual completed crawl.
    for index,c in enumerate(sorted(records,key=lambda c:saved_order(c.data))):
        data=dict(c.data);data.setdefault('queue_order',index+1)
        if c.status=='done' and (data.get('crawl_decision') or {}).get('skip_reason')=='website_limit':
            c.status='deferred';data['processing_decision']='website_limit'
        c.data=data
    waiting=sorted([c for c in records if c.status in ('pending','deferred')],key=lambda c:saved_order(c.data))
    reopened={sid for c in waiting for sid in c.data.get('source_ids',[c.source_id])}
    for snap in db.scalars(select(Snapshot).where(Snapshot.run_id==run.id)):
        if snap.data.get('crawl',{}).get('skip_reason')=='website_limit' and reopened.intersection(snap.data.get('candidate_ids',[])):db.delete(snap)
    processed=info['processed']+info['suppressed']
    capacity=min(body.additional_candidates,1000-processed)
    for index,c in enumerate(waiting):
        c.status='pending' if index<capacity else 'deferred'
    config=dict(run.config)
    previous={k:config.get(k) for k in ('max_candidates','max_websites','target_results')}
    config.update(max_candidates=min(1000,processed+capacity),max_websites=min(1000,run.counters.get('websites_attempted',0)+body.additional_websites),
                  target_results=min(1000,max(config['target_results'],run.counters.get('qualified',0)+capacity)))
    config['target_results']=min(config['target_results'],config['max_candidates'])
    run.config=config
    db.flush()
    counts={key:db.scalar(select(func.count()).select_from(Snapshot).where(Snapshot.run_id==run.id,Snapshot.outcome==key)) for key in ('qualified','needs_review','excluded')}
    run.counters={**run.counters,**counts,'processed':processed,'deferred':max(0,len(waiting)-capacity),'selected':processed+min(capacity,len(waiting))}
    run.counters.pop('crawl_stop_reason',None)
    event={'generation':run.generation+1,'requested':now().isoformat(),'previous_limits':previous,'additional_candidates':capacity,'additional_websites':body.additional_websites,
           'remaining_before':len(waiting),'requests_before':run.counters.get('requests',0),'attempts_before':run.counters.get('websites_attempted',0)}
    run.dataset={**run.dataset,'continuations':[*run.dataset.get('continuations',[]),event]}
    run.status='queued';run.phase='queued';run.error=None;run.cancel_requested=False;run.finished=None;run.generation+=1
