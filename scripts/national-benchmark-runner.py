"""Checkpointed live research via the existing authenticated API, never a mail route.

Run only in the dedicated, restored benchmark stack. Research facts are produced
by app.jobs/extraction; this script does not insert candidates or extraction.
"""
import argparse
import hashlib
import json
import os
import sys
import time
import zipfile
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from sqlalchemy import select

sys.path.insert(0, '/app')

from app.auth import new_session
from app.config import settings
from app.db import DB, Export, Run, Session, Snapshot, User, now
from app.request_budget import charged
from app.assessment import assessment
from app.benchmark import benchmark_identity, benchmark_identity_corroborated, same_benchmark_company, norm, registry


def save(path, value):
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
    temporary.replace(path)


def measured(run_ids):
    """Conservative target count: actual pages plus non-place-only legal identity.

    Source-only/fallback identity cannot prove distinct legal companies. Such
    results stay in the exported candidate/evaluation denominators separately.
    """
    groups = []; index = {}; outcomes = Counter(); fetched_records = 0; cached_records = 0
    with DB() as db:
        for snap in db.scalars(select(Snapshot).where(Snapshot.run_id.in_(run_ids)).order_by(Snapshot.run_id, Snapshot.id)).yield_per(50):
            data = snap.data
            outcomes[snap.outcome] += 1
            crawl = data.get('crawl') or {}
            if data.get('cache_reused'): cached_records += 1
            if crawl.get('page_count', len(crawl.get('page_manifest') or [])) < 1:
                continue
            fetched_records += 1
            if assessment(data)['status'] != 'assessed' or not benchmark_identity_corroborated(data):
                continue
            identity = benchmark_identity(data)
            reg = registry(identity); keys = []
            if all(reg): keys.append(('register', *reg))
            if all(identity.get(k) for k in ('name', 'domain', 'address')):
                keys.append(('name_domain_address', norm(identity['name']), identity['domain'], norm(identity['address'])))
            possible = sorted(set().union(*(index.get(k, set()) for k in keys)))
            chosen = next((i for i in possible if all(same_benchmark_company(identity, prior) for prior in groups[i])), None)
            if chosen is None: chosen = len(groups); groups.append([identity])
            elif identity not in groups[chosen]: groups[chosen].append(identity)
            for key in keys: index.setdefault(key, set()).add(chosen)
    return {'unique_identity_supported_investigations': len(groups),
            'page_backed_result_records': fetched_records,
            'cached_result_records': cached_records, 'outcome_records': dict(outcomes)}


class SafetyStop(RuntimeError):
    pass


def restore_areas(plan, state, frame):
    """Restore the contact-blind reserve order without changing the frozen plan."""
    selected = list(plan['selected'])
    used = {a['id'] for a in selected}
    if len(used) != len(selected):
        raise SafetyStop('Duplicate municipality in the frozen selection.')
    reserves = {a['id']: a for a in frame['reserves']}
    activated = state.get('activated_reserves', [])
    if not isinstance(activated, list) or len(set(activated)) != len(activated):
        raise SafetyStop('Invalid/duplicate activated reserve checkpoint.')
    for area_id in activated:
        if area_id in used or area_id not in reserves:
            raise SafetyStop('Unknown/already-selected reserve in checkpoint.')
        selected.append({**reserves[area_id], 'stratum': 'unclassified_additional_municipality'})
        used.add(area_id)
    if any(r.get('area_id') not in used for r in state.get('runs', {}).values()):
        raise SafetyStop('A checkpoint run has no frozen or activated municipality.')
    return selected


def prepare_round(state, stage):
    if state.get('round_stage') != stage:
        if state.get('round_active') or state.get('active_run'):
            raise SafetyStop('An unfinished batch must be recovered in its original stage.')
        state['round_stage'] = stage
        state['round_completed_areas'] = []
        state['round_attempted_batch'] = False
    state.setdefault('round_completed_areas', [])
    state.setdefault('round_attempted_batch', False)


def validate_restore(proof, context):
    if not all((proof.get('status') == 'PASS', proof.get('table_parity') is True,
                proof.get('same_exported_snapshot') is True,
                proof.get('baseline_manifest_matches_preservation_before') is True,
                proof.get('clone_empty_before_restore') is True,
                proof.get('clone_target_container') == 'companyscout-national-20261120-db-1')):
        raise SafetyStop('A passing, isolated and parity-verified backup restore is required.')
    if not all((context.get('project') == 'companyscout-national-20261120',
                context.get('port') == 3105, context.get('all_mail_flags') is False,
                context.get('mailbox_secrets_mounted') is False,
                context.get('original_volume_read_only') is True,
                context.get('provider_traps') is True)):
        raise SafetyStop('Dedicated benchmark isolation context is missing or unsafe.')


def validate_workbook(path):
    """Reject interrupted or unrelated ZIP downloads before preserving an XLSX."""
    try:
        with zipfile.ZipFile(path) as workbook:
            required = {'[Content_Types].xml', 'xl/workbook.xml'}
            if not required.issubset(workbook.namelist()) or workbook.testzip() is not None:
                raise ValueError('Missing XLSX members or corrupt ZIP member.')
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        raise SafetyStop('Downloaded export is not an intact XLSX workbook.') from error


def validate_startup_resources(resource):
    try:
        safe = (float(resource['host_available_mib']) >= 512
                and int(resource['guest_available_bytes']) >= 2 * 1024**3
                and float(resource['host_commit_percent']) < 88)
    except (KeyError, TypeError, ValueError):
        safe = False
    if not safe:
        raise SafetyStop('Startup resource gate requires host >=512 MiB, guest >=2 GiB and commit <88%.')


def store_download(destination, blocks):
    temporary = destination.with_suffix('.xlsx.part')
    with temporary.open('wb') as output:
        for block in blocks:
            output.write(block)
    validate_workbook(temporary)
    temporary.replace(destination)


def tree_bytes(paths):
    total = 0
    for folder in paths:
        if folder.exists():
            for path in folder.rglob('*'):
                if path.is_symlink():
                    raise SafetyStop('Unexpected symlink in a bounded benchmark data directory.')
                if path.is_file(): total += path.stat().st_size
    return total


def usage_from_runs(runs):
    usage = {'website_attempts': 0, 'company_http_requests': 0,
             'discovery_parquet_bytes': 0, 'discovery_uncertain_byte_ceiling': 0}
    for run in runs:
        counters = run.get('counters') or {}
        usage['website_attempts'] += counters.get('websites_attempted', 0)
        usage['company_http_requests'] += charged(counters) + (counters.get('inflight') or {}).get('request_limit', 0)
        dataset = run.get('dataset') or {}
        metrics = (dataset.get('source_metrics') or {}).get('overture') or dataset.get('metrics') or {}
        if metrics and not metrics.get('cache_hit'):
            usage['discovery_parquet_bytes'] += metrics.get('bytes_downloaded', 0)
        elif dataset.get('release') and not dataset.get('discovery_complete'):
            # A failed/in-flight discovery may not have committed actual range
            # metrics. Reserve its full unchanged production byte ceiling.
            usage['discovery_uncertain_byte_ceiling'] += settings.discovery_bytes
    usage['discovery_parquet_bytes'] += usage['discovery_uncertain_byte_ceiling']
    return usage


def global_usage(root, run_ids):
    with DB() as db:
        runs = [dict(r) for r in db.execute(select(Run.counters, Run.dataset).where(Run.id.in_(run_ids))).mappings()]
        export_ids = list(db.scalars(select(Export.id).where(Export.run_id.in_(run_ids))))
    usage = usage_from_runs(runs)
    usage['cached_source_bytes'] = tree_bytes([settings.data_dir / name for name in ('extracts', 'osm', 'osm-regional')])
    usage['generated_export_bytes'] = sum((settings.data_dir / 'exports' / (str(value) + '.xlsx')).stat().st_size
        for value in export_ids if (settings.data_dir / 'exports' / (str(value) + '.xlsx')).is_file())
    usage['generated_export_bytes'] += tree_bytes([root / 'workbooks'])
    usage['captured_source_bytes'] = tree_bytes([root / 'source-captures'])
    return usage


def validate_execution_budget(budget, usage, research=True, moment=None):
    for metric in ('website_attempts', 'company_http_requests', 'discovery_parquet_bytes',
                   'cached_source_bytes', 'generated_export_bytes', 'captured_source_bytes'):
        maximum = budget.get('max_' + metric)
        if type(maximum) is not int or maximum <= 0:
            raise SafetyStop('Missing/invalid explicit global execution budget: ' + metric)
        if usage.get(metric, 0) > maximum:
            raise SafetyStop('Global execution budget exceeded: ' + metric)
    if budget.get('max_child_temporary_bytes') != 300 * 1024**2:
        raise SafetyStop('Temporary budget must match the existing production 300 MiB child limit.')
    limit = budget.get('elapsed_time_limit_seconds')
    if research and limit is not None:
        if type(limit) is not int or limit <= 0 or not budget.get('live_research_started_at'):
            raise SafetyStop('A positive authorized time limit and original live-research start are required.')
        try:
            start = datetime.fromisoformat(budget['live_research_started_at'])
            deadline = start + timedelta(seconds=limit)
            declared = datetime.fromisoformat(budget['live_research_deadline_at'])
            if start.tzinfo is None or declared != deadline: raise ValueError('Deadline mismatch')
            if (moment or datetime.now(timezone.utc)) >= deadline:
                raise SafetyStop('Authorized live-research window expired; no further crawling permitted.')
        except (KeyError, TypeError, ValueError) as error:
            raise SafetyStop('Invalid authorized live-research deadline.') from error


def bounded_increment(requested, budget, usage, new_discovery=False):
    validate_execution_budget(budget, usage)
    remaining_attempts = budget['max_website_attempts'] - usage.get('website_attempts', 0)
    # Eight pages retain the actual production min(70,pages*3+6) request ceiling.
    remaining_requests = budget['max_company_http_requests'] - usage.get('company_http_requests', 0)
    allowed = min(requested, remaining_attempts, remaining_requests // 30)
    if allowed < 1:
        raise SafetyStop('No global website/request budget remains for another bounded batch.')
    if new_discovery:
        if budget['max_discovery_parquet_bytes'] - usage.get('discovery_parquet_bytes', 0) < settings.discovery_bytes:
            raise SafetyStop('No full bounded initial-discovery range-byte reservation remains.')
        if budget['max_cached_source_bytes'] - usage.get('cached_source_bytes', 0) < settings.discovery_bytes:
            raise SafetyStop('Insufficient conservative cache headroom for a new source partition.')
    return allowed


def execute(args):
    root = Path(args.audit)
    validate_restore(json.loads((root / 'backup/restore-verification.json').read_text(encoding='utf-8-sig')),
                     json.loads((root / 'context.json').read_text(encoding='utf-8-sig')))
    if settings.data_dir != Path('/data') or settings.app_origin != 'http://localhost:3105' or settings.overture_release != '2026-11-18.0':
        raise RuntimeError('Dedicated benchmark configuration and pinned release required.')
    if any(getattr(settings, key) for key in (
        'outreach_enable_prospects', 'outreach_outbound_delivery_enabled',
        'outreach_automatic_delivery_enabled', 'outreach_mailbox_access_enabled')):
        raise SafetyStop('All mailbox and delivery flags must be disabled.')
    if settings.outreach_secrets_dir.exists() and any(settings.outreach_secrets_dir.iterdir()):
        raise SafetyStop('Benchmark must not contain mailbox credentials.')
    plan = json.loads((root / 'geography-selection.json').read_text(encoding='utf-8-sig'))
    checkpoint = root / 'benchmark-checkpoint.json'
    state = json.loads(checkpoint.read_text()) if checkpoint.exists() else {
        'created': now().isoformat(), 'selection_sha256': plan['selection_sha256'],
        'runs': {}, 'completed_stages': [], 'events': [], 'real_emails_sent': 0}
    if state['selection_sha256'] != plan['selection_sha256']:
        raise RuntimeError('The frozen geographic plan changed; refusing a new population.')
    frame = json.loads((root / 'municipality-frame.json').read_text(encoding='utf-8-sig'))
    plan['selected'] = restore_areas(plan, state, frame)
    targets = {'A': 100, 'B': 500, 'C': 2000, 'D': 22413}
    target = targets[args.stage]
    prior = ['A', 'B', 'C', 'D'][:['A', 'B', 'C', 'D'].index(args.stage)]
    if any(stage not in state['completed_stages'] for stage in prior):
        raise RuntimeError('Previous measured stage acceptance is required.')
    session_id = None
    with DB() as db:
        names = [n.strip() for n in settings.outreach_admin_users.split(',')]
        actor = db.scalar(select(User).where(User.username.in_(names)).order_by(User.username))
        if actor is None: raise RuntimeError('Existing restored administrator required.')
        token, session = new_session(db, actor); session_id = session.id
        session.expires = now() + timedelta(hours=12); db.commit()
    client = httpx.Client(base_url='http://127.0.0.1:8000', trust_env=False, timeout=90,
                         cookies={'scout_session': token},
                         headers={'x-csrf-token': session.csrf, 'Origin': settings.app_origin})
    active_id = state.get('active_run')

    def api(path, body=None):
        response = client.post('/api' + path, json=body) if body is not None else client.get('/api' + path)
        if response.status_code >= 400:
            raise RuntimeError(f'API {path} HTTP {response.status_code}: {response.text[:1000]}')
        return response.json()

    def gate(in_flight=False, startup=False, research=True):
        if (root / 'STOP').exists(): raise SafetyStop('Explicit benchmark STOP file present.')
        path = root / 'resource-current.json'
        if not path.exists() or time.time() - path.stat().st_mtime > 120:
            raise SafetyStop('Host resource monitor is absent/stale; no blind expansion permitted.')
        resource = json.loads(path.read_text(encoding='utf-8-sig'))
        budget = json.loads((root / 'execution-budget.json').read_text(encoding='utf-8-sig'))
        usage = global_usage(root, [r['id'] for r in state['runs'].values()])
        validate_execution_budget(budget, usage, research=research)
        state['global_budget_usage'] = usage
        state['execution_budget_sha256'] = hashlib.sha256((root / 'execution-budget.json').read_bytes()).hexdigest()
        if startup:
            # The monitor owns live platform-specific measurements. Do not start
            # research under the weaker sustained-run floor.
            validate_startup_resources(resource)
        if not resource.get('safe') and (not in_flight or resource.get('critical')):
            raise SafetyStop('Resource gate: ' + '; '.join(resource.get('reasons') or ['unsafe']))
        status = api('/outreach/status')
        if not all(status.get(k) for k in ('paused', 'emergency_stop', 'mailbox_disconnected')):
            raise SafetyStop('Paused/disconnected/emergency safeguards changed.')
        if any(status.get(k) for k in ('outbound_delivery_enabled', 'automatic_delivery_enabled',
                                      'mailbox_access_enabled', 'prospect_sending_enabled')):
            raise SafetyStop('A server-side mailbox or delivery flag changed.')

    def capture_export(run_id, generation):
        gate(in_flight=True, research=False)
        with DB() as db: generation = db.get(Run, run_id).generation
        destination = root / 'workbooks' / f'{run_id}-generation-{generation}.xlsx'
        budget = json.loads((root / 'execution-budget.json').read_text(encoding='utf-8-sig'))
        if not destination.exists() and state['global_budget_usage']['generated_export_bytes'] + 40 * 1024**2 > budget['max_generated_export_bytes']:
            raise SafetyStop('Insufficient global export headroom for the actual workbook and its audit copy.')
        exp = api(f'/runs/{run_id}/export', {})
        for _ in range(180):
            if exp.get('status') == 'ready': break
            gate(in_flight=True, research=False)
            time.sleep(1)
            exp = api(f'/runs/{run_id}/export', {})
        if not exp.get('url'): raise RuntimeError('Actual RQ XLSX export not ready.')
        folder = root / 'workbooks'; folder.mkdir(exist_ok=True)
        destination = folder / f'{run_id}-generation-{generation}.xlsx'
        if not destination.exists():
            with client.stream('GET', exp['url']) as response:
                response.raise_for_status()
                store_download(destination, response.iter_bytes(1024 * 1024))
        validate_workbook(destination)
        with destination.open('rb') as stream: sha = hashlib.file_digest(stream, 'sha256').hexdigest()
        metadata_path = destination.with_suffix('.json')
        if metadata_path.exists():
            previous = json.loads(metadata_path.read_text(encoding='utf-8'))
            if any(previous.get(k) != v for k, v in (
                ('run_id', run_id), ('generation', generation), ('sha256', sha))):
                raise SafetyStop('An archived workbook or its provenance changed; refusing to overwrite it.')
            return
        save(metadata_path, {'run_id': run_id, 'generation': generation,
             'export_id': exp.get('url', '').rsplit('/', 1)[-1], 'path': str(destination),
             'bytes': destination.stat().st_size, 'sha256': sha, 'download_http_status': 200})

    try:
        gate(startup=True)
        if args.stage in state['completed_stages']:
            print(json.dumps({'event': 'stage_already_complete', 'stage': args.stage,
                              'measurement': measured([r['id'] for r in state['runs'].values()])}), flush=True)
            return
        prepare_round(state, args.stage)
        save(checkpoint, state)
        round_number = state.get('round_number', 0)
        while True:
            # The frozen round traverses all strata before a stage can pass.
            # No priority/company/person completeness influences municipality selection.
            attempted_batch = state['round_attempted_batch']
            for area in plan['selected']:
                key = area['id'] + '|overture'
                if key in state['round_completed_areas']:
                    continue
                gate()
                title = f"National2026:{plan['selection_sha256'][:10]}:{area['id']}:overture"
                run_id = state['runs'].get(key, {}).get('id')
                recovered_from_title = False
                if run_id is None:
                    with DB() as db:
                        existing = list(db.scalars(select(Run).where(Run.title == title).order_by(Run.created)))
                        if len(existing) > 1:
                            raise SafetyStop('Duplicate municipal run titles require diagnosis; refusing an arbitrary choice.')
                        if existing:
                            run_id = existing[0].id
                            recovered_from_title = True
                if run_id:
                    state['runs'][key] = {'id': run_id, 'area_id': area['id'], 'name': area['name'],
                                          'state': area['state'], 'stratum': area['stratum'], 'source': 'overture'}
                    with DB() as db: generation = db.get(Run, run_id).generation
                    if recovered_from_title:
                        state['round_active'] = {'key': key, 'generation': generation}
                    save(checkpoint, state)
                    run = api('/runs/' + run_id)
                    pending = state.get('round_active') or {}
                    recovering_batch = recovered_from_title or (pending.get('key') == key and pending.get('generation') == generation)
                    if pending and pending.get('key') != key:
                        raise SafetyStop('Pending batch and frozen traversal order disagree.')
                    if pending and pending.get('generation', generation) < generation:
                        raise SafetyStop('Unexpected generation advanced outside the benchmark controller.')
                    if run['status'] in ('failed', 'interrupted', 'cancelled'):
                        raise SafetyStop(f"Saved run {run_id} stopped: {run.get('error') or run['status']}; diagnosis required.")
                    if run['status'] in ('completed', 'completed_with_warnings') and not recovering_batch:
                        if not (run.get('progress') or {}).get('can_continue'):
                            # API's exact progress field is inspected below using the
                            # shared production continuation model, without mutation.
                            from app.continuation import progress
                            with DB() as db: remaining = progress(db, db.get(Run, run_id))
                            if not remaining['can_continue']:
                                state['round_active'] = None
                                state['round_completed_areas'].append(key)
                                save(checkpoint, state)
                                continue
                        capture_export(run_id, run.get('generation', 1))
                        increment = {'A': 5, 'B': 15, 'C': 40, 'D': 100}[args.stage]
                        increment = bounded_increment(increment, json.loads((root / 'execution-budget.json').read_text(encoding='utf-8-sig')),
                                                      state['global_budget_usage'])
                        active_id = run_id
                        state['round_active'] = {'key': key, 'generation': generation + 1}
                        save(checkpoint, state)
                        run = api(f'/runs/{run_id}/continue', {'additional_candidates': 500,
                                                            'additional_websites': increment})
                else:
                    increment = bounded_increment(5, json.loads((root / 'execution-budget.json').read_text(encoding='utf-8-sig')),
                                                  state['global_budget_usage'], new_discovery=True)
                    state['round_active'] = {'key': key, 'generation': 1}
                    save(checkpoint, state)
                    run = api('/runs', {'title': title, 'country': 'DE', 'geography_mode': 'municipality',
                        'area_ids': [area['id']], 'profile_ids': [p['id'] for p in plan['profiles']],
                        'legal_forms': plan['legal_forms'], 'max_candidates': 500, 'target_results': 500,
                        'max_pages': 8, 'max_websites': increment, 'include_review': True, 'refresh': False,
                        'source': 'overture'})
                    run_id = run['id']
                attempted_batch = True; active_id = run_id
                state['round_attempted_batch'] = True
                state['runs'][key] = {'id': run_id, 'area_id': area['id'], 'name': area['name'],
                                      'state': area['state'], 'stratum': area['stratum'], 'source': 'overture'}
                state['active_run'] = run_id; save(checkpoint, state)
                print(json.dumps({'event': 'batch_started', 'stage': args.stage, 'city': area['name'],
                                  'run_id': run_id, 'round': round_number}), flush=True)
                last_print = 0
                while run['status'] in ('queued', 'running'):
                    gate(in_flight=True)
                    if time.monotonic() - last_print > 30:
                        print(json.dumps({'event': 'progress', 'run_id': run_id, 'status': run['status'],
                             'phase': run.get('phase'), 'counters': run.get('counters')}), flush=True)
                        last_print = time.monotonic()
                    time.sleep(3); run = api('/runs/' + run_id)
                active_id = None
                save(root / f'run-{run_id}.json', run)
                if run['status'] not in ('completed', 'completed_with_warnings'):
                    raise SafetyStop(f"Run {run_id} {run['status']}: {run.get('error')}")
                capture_export(run_id, run.get('generation', 1))
                state['active_run'] = None
                state['round_active'] = None
                state['round_completed_areas'].append(key)
                state['last_completed'] = now().isoformat()
                state['measurement'] = measured([r['id'] for r in state['runs'].values()])
                save(checkpoint, state)
                print(json.dumps({'event': 'batch_finished', 'stage': args.stage, 'city': area['name'],
                                  'measurement': state['measurement']}), flush=True)
            state['measurement'] = measured([r['id'] for r in state['runs'].values()])
            save(root / f'stage-{args.stage}-round-{round_number + 1}.json', state)
            if state['measurement']['unique_identity_supported_investigations'] >= target:
                gate(research=False)
                state['round_number'] = round_number + 1
                state['round_completed_areas'] = []
                state['round_attempted_batch'] = False
                state['completed_stages'] = list(dict.fromkeys([*state['completed_stages'], args.stage]))
                state['events'].append({'event': 'measured_stage_complete', 'stage': args.stage,
                                        'target': target, 'at': now().isoformat()})
                save(checkpoint, state)
                print(json.dumps({'event': 'stage_complete', 'stage': args.stage,
                                  'measurement': state['measurement']}), flush=True)
                return
            round_number += 1; state['round_number'] = round_number
            state['round_completed_areas'] = []
            state['round_attempted_batch'] = False
            if not attempted_batch:
                used = {a['id'] for a in plan['selected']}
                by_state = {}
                for reserve in frame['reserves']:
                    if reserve['id'] not in used: by_state.setdefault(reserve['state'], []).append(reserve)
                activated = []
                for state_name in sorted(by_state):
                    reserve = by_state[state_name][0]
                    activated.append({**reserve, 'stratum': 'unclassified_additional_municipality'})
                if not activated:
                    raise SafetyStop('All frozen municipal source pools exhausted; target not achieved.')
                plan['selected'].extend(activated)
                state['activated_reserves'] = [a['id'] for a in plan['selected'] if a['id'] not in {v['id'] for v in json.loads((root / 'geography-selection.json').read_text(encoding='utf-8-sig'))['selected']}]
                save(root / 'reserve-activations.json', {'rule': plan['reserve_rule'], 'area_ids': state['activated_reserves']})
            save(checkpoint, state)
    except BaseException as error:
        if active_id:
            try:
                api(f'/runs/{active_id}/cancel', {})
                for _ in range(60):
                    current = api('/runs/' + active_id)
                    if current['status'] not in ('queued', 'running'): break
                    time.sleep(1)
                save(root / f'run-{active_id}.json', current)
            except Exception as secondary:
                state['cancel_error'] = str(secondary)[:1000]
        state['stopped'] = {'at': now().isoformat(), 'type': type(error).__name__, 'reason': str(error)}
        state['measurement'] = measured([r['id'] for r in state['runs'].values()])
        save(checkpoint, state)
        print(json.dumps({'event': 'stopped', 'reason': str(error), 'measurement': state['measurement']}), flush=True)
        raise
    finally:
        client.close()
        if session_id:
            with DB() as db:
                current = db.get(Session, session_id)
                if current: db.delete(current); db.commit()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--audit', default='/audit')
    parser.add_argument('--stage', choices=['A', 'B', 'C', 'D'], default='A')
    args = parser.parse_args()
    # A second controller could race API creation and the checkpoint even though
    # production research execution itself is serialized. This lock is local to
    # the dedicated audit mount and never uses a production advisory lock.
    if os.name != 'posix':
        raise SafetyStop('Run this controller inside the dedicated Linux benchmark container.')
    import fcntl
    with (Path(args.audit) / 'controller.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise SafetyStop('Another benchmark controller holds the audit lock.') from error
        execute(args)


if __name__ == '__main__': main()
