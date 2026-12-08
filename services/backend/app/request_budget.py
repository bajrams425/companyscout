"""Account for interrupted crawls without pretending unknown requests are zero."""
import json
from pathlib import Path
from .config import settings


def charged(counters):
    return counters.get('requests',0)+counters.get('uncertain_request_ceiling',0)


def recover_inflight(run,completed_attempts=None):
    counters=dict(run.counters);flight=counters.pop('inflight',None)
    if flight:
        root=(settings.data_dir/'checkpoints'/run.id).resolve();path=Path(flight['stats_path']).resolve()
        if not path.is_relative_to(root):raise ValueError('Crawl checkpoint lies outside its run directory.')
        limit=flight['request_limit'];observed=None
        if path.exists():
            try:observed=int(json.loads(path.read_text())['requests'])
            except (ValueError,KeyError,TypeError):pass
        if observed is not None and not 0<=observed<=limit:raise ValueError('Invalid crawl request checkpoint count.')
        if observed is None:counters['uncertain_request_ceiling']=counters.get('uncertain_request_ceiling',0)+limit
        else:counters['requests']=counters.get('requests',0)+observed
        counters['unfinished_attempts']=counters.get('unfinished_attempts',0)+1
        events=list(counters.get('recovered_crawls',[]));events.append({'candidate_id':flight['candidate_id'],'observed_requests':observed,'unknown_request_ceiling':limit if observed is None else 0})
        counters['recovered_crawls']=events[-1000:]
        path.unlink(missing_ok=True)
    if completed_attempts is not None:
        # Old workers did not persist in-flight checkpoints. Conservatively
        # reserve the configured maximum for each uncheckpointed attempt.
        missing=max(0,counters.get('websites_attempted',0)-completed_attempts-counters.get('unfinished_attempts',0))
        if missing:
            counters['unfinished_attempts']=counters.get('unfinished_attempts',0)+missing
            counters['uncertain_request_ceiling']=counters.get('uncertain_request_ceiling',0)+missing*min(70,run.config['max_pages']*3+6)
    run.counters=counters
