"""Reproducible five-company refresh from saved genuine discovery candidates.

Run inside the backend container. Default only prepares the sample; --start
creates one bounded production-worker run. No extracted facts are injected.
"""
import argparse
import copy
import hashlib
import json
import re
from pathlib import Path
from sqlalchemy import select
from app.db import DB, Run, Snapshot, Candidate
from app.config import settings
from app.candidates import source_ids, website_info

PARENT = 'd326669a-dca5-4331-87be-3d3e243bf530'
FOLDER = settings.data_dir / 'executive-validation'


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()


def historical(db):
    parent = db.get(Run, PARENT)
    return {
        'run': digest({'config': parent.config, 'dataset': parent.dataset, 'counters': parent.counters, 'status': parent.status}),
        'snapshots': {s.id: digest({'data': s.data, 'outcome': s.outcome, 'rank': s.rank}) for s in db.scalars(select(Snapshot).where(Snapshot.run_id == PARENT))},
        'candidates': {c.id: digest({'data': c.data, 'status': c.status}) for c in db.scalars(select(Candidate).where(Candidate.run_id == PARENT))},
    }


def main():
    global FOLDER
    parser = argparse.ArgumentParser()
    parser.add_argument('--start', action='store_true')
    parser.add_argument('--verify-history', action='store_true')
    parser.add_argument('--revision', help='New explicit artifact/checkpoint suffix; an existing checkpoint is never crawled again.')
    args = parser.parse_args()
    if args.revision:
        if not re.fullmatch(r'[a-z][a-z0-9-]{1,30}',args.revision):raise SystemExit('Invalid local validation revision.')
        FOLDER=settings.data_dir/('executive-validation-'+args.revision)
    FOLDER.mkdir(exist_ok=True)
    baseline_path = FOLDER / 'baseline.json'
    with DB() as db:
        if args.verify_history:
            before = json.loads(baseline_path.read_text())['historical_hashes']
            result = {'historical_source_run_unchanged': before == historical(db), 'snapshots_checked': len(before['snapshots']), 'candidates_checked': len(before['candidates'])}
            (FOLDER / 'history-verification.json').write_text(json.dumps(result, indent=2))
            print(json.dumps(result))
            if not result['historical_source_run_unchanged']:
                raise SystemExit('Historical source data changed.')
            return
        parent = db.get(Run, PARENT)
        if not baseline_path.exists():
            candidates = list(db.scalars(select(Candidate).where(Candidate.run_id == PARENT)))
            snapshots = list(db.scalars(select(Snapshot).where(Snapshot.run_id == PARENT, Snapshot.outcome == 'qualified').order_by(Snapshot.company_id)))
            eligible = []
            for s in snapshots:
                d = s.data
                matches = sorted([c for c in candidates if set(source_ids(c.data)).intersection(d.get('candidate_ids', [])) and website_info(c.data)[0]], key=lambda c: c.source_id)
                if matches and d.get('roles') and d.get('identity_match') and not d.get('conflicts'):
                    eligible.append((s, matches[0]))
            selected = []
            for has_legacy_email, ceiling in ((True, 2), (False, 3)):
                group = [(s, c) for s, c in eligible if any(p.get('email') for p in s.data.get('roles', [])) == has_legacy_email]
                if len(group) < ceiling:
                    raise SystemExit('Insufficient frozen records for predetermined sample strata.')
                for s, c in group[:ceiling]:
                    selected.append({'company_id': s.company_id, 'snapshot_id': s.id, 'legacy_role_email_stratum': has_legacy_email,
                                     'name': s.data.get('legal_name'), 'candidate': c.data, 'data': s.data})
            baseline = {'parent_run_id': PARENT, 'method': 'Company-ID ascending; two with legacy role email, three without; evidenced management, matched identity, no stored conflicts, usable source URL.',
                        'population_qualified': len(snapshots), 'historical_hashes': historical(db), 'selection': selected}
            baseline_path.write_text(json.dumps(baseline, indent=2, ensure_ascii=False, default=str))
        baseline = json.loads(baseline_path.read_text())
        if not args.start:
            print(json.dumps({'prepared': len(baseline['selection']), 'companies': [s['name'] for s in baseline['selection']]}))
            return
        checkpoint = FOLDER / 'run.json'
        if checkpoint.exists():
            print(checkpoint.read_text())
            return
        if db.scalar(select(Run.id).where(Run.status.in_(['queued', 'running']))):
            raise SystemExit('Another research run is active; validation was not started.')
        config = copy.deepcopy(parent.config)
        config.update(title='Executive contacts · bounded five-company refresh', max_candidates=5, target_results=5, max_websites=5,
                      max_pages=12, include_review=True, refresh=True)
        config.pop('evidence_replay_of', None)
        dataset = copy.deepcopy(parent.dataset)
        dataset.update(discovery_complete=True, control_frozen_from=PARENT, control_sample_size=5,
                       control_note='Five genuine saved candidates; discovery not rerun, contacts freshly crawled by ordinary production worker.')
        dataset.pop('continuations', None)
        run = Run(user_id=parent.user_id, title=config['title'], config=config, dataset=dataset,
                  counters={'discovered': 5, 'raw_candidates': 5, 'selected': 5, 'deferred': 0})
        db.add(run)
        db.flush()
        for index, item in enumerate(baseline['selection'], 1):
            candidate = copy.deepcopy(item['candidate'])
            for key in ('crawl_decision', 'processing_decision', 'cache_hint'):
                candidate.pop(key, None)
            candidate['queue_order'] = index
            db.add(Candidate(run_id=run.id, source_id=candidate['source_id'], data=candidate, status='pending'))
        db.commit()
        from app.jobs import enqueue
        run.job_id = enqueue(run)
        db.commit()
        value = {'id': run.id, 'parent_run_id': PARENT}
        checkpoint.write_text(json.dumps(value, indent=2))
        print(json.dumps(value))


if __name__ == '__main__':
    main()
