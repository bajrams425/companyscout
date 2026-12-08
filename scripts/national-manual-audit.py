"""Freeze a contact-blind company sample and read saved sources without networking.

Run selection only after the national controller is terminal in Stage A. The
reader emits source-only text before any extraction comparison or annotation.
The targeted diagnostic is explicitly email-enriched and never a prevalence sample.
"""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, '/app')

MAX_CAPTURE_BYTES = 64 * 1024**2
MAX_INDEX_BYTES = 64 * 1024**2
MAX_FRAME_ROWS = 100000


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':')).encode('utf-8')).hexdigest()


def file_digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def freeze(path, value):
    """Never silently redraw a previously frozen sample or overwrite review facts."""
    path = Path(path)
    if path.exists():
        raise ValueError('Frozen artifact already exists: ' + str(path))
    with path.open('x', encoding='utf-8') as output:
        json.dump(value, output, ensure_ascii=False, indent=2)


def stable_key(row, seed, classification=None):
    values = [seed, classification or row['state'], row['company_id']]
    if classification is not None:
        values.append(row['person_id'])
    values.append(row['snapshot_id'])
    return hashlib.sha256('|'.join(values).encode('utf-8')).hexdigest()


def select_cases(rows, state_names, profile_names, seed):
    eligible = [r for r in rows if r['outcome'] in ('qualified', 'needs_review')
                and isinstance(r.get('page_count'), int) and r['page_count'] > 0]
    for row in eligible:
        row['selection_hash'] = stable_key(row, seed)
    eligible.sort(key=lambda r: (r['selection_hash'], r['snapshot_id']))
    selected = []
    used = set()
    unavailable = []
    for state in sorted(state_names):
        for outcome in ('qualified', 'needs_review'):
            choice = next((r for r in eligible if r['state'] == state and r['outcome'] == outcome
                           and r['company_id'] not in used), None)
            if choice is None:
                unavailable.append({'state': state, 'outcome': outcome,
                                    'reason': 'No unselected source-backed company in this frozen state/outcome slot.'})
                continue
            selected.append({**choice, 'selection_reason': 'state_outcome_base'})
            used.add(choice['company_id'])
    covered = {profile for row in selected for profile in row.get('profiles') or []}
    unavailable_profiles = []
    for profile in profile_names:
        if profile in covered:
            continue
        choice = next((r for r in eligible if profile in (r.get('profiles') or [])
                       and r['company_id'] not in used), None)
        if choice is None:
            unavailable_profiles.append(profile)
            continue
        selected.append({**choice, 'selection_reason': 'missing_observed_profile', 'profile_slot': profile})
        used.add(choice['company_id'])
        covered.update(choice.get('profiles') or [])
    return {'selected': selected, 'unavailable_state_outcome_slots': unavailable,
            'unavailable_profiles': unavailable_profiles, 'eligible_company_snapshots': len(eligible),
            'eligible_distinct_company_ids': len({r['company_id'] for r in eligible}),
            'base_count': sum(r['selection_reason'] == 'state_outcome_base' for r in selected),
            'profile_supplement_count': sum(r['selection_reason'] == 'missing_observed_profile' for r in selected)}


def capture_index(root):
    path = root / 'source-capture-index.jsonl'
    if not path.exists():
        return []
    if path.stat().st_size > MAX_INDEX_BYTES:
        raise ValueError('Source-capture index exceeds the explicit 64 MiB limit.')
    with path.open(encoding='utf-8') as source:
        return [json.loads(line) for line in source if line.strip()]


def link_captures(rows, candidates, captures):
    by_source = {}
    for candidate in candidates:
        for source_id in dict.fromkeys([candidate['source_id'], *(candidate.get('source_ids') or [])]):
            by_source.setdefault((candidate['run_id'], source_id), set()).add(candidate['id'])
    by_candidate = {}
    for capture in captures:
        if capture.get('module') != 'app.crawler':
            continue
        token = str(capture.get('candidate_generation_token') or '')
        candidate_id, separator, generation = token.rpartition('-')
        if not separator or not generation.isdigit():
            continue
        by_candidate.setdefault((capture.get('run_id'), candidate_id), []).append(capture)
    for row in rows:
        ids = set()
        for source_id in row.get('candidate_ids') or []:
            ids.update(by_source.get((row['run_id'], source_id), set()))
        linked = {c['path']: c for candidate_id in ids
                  for c in by_candidate.get((row['run_id'], candidate_id), [])}
        row['source_captures'] = [linked[path] for path in sorted(linked)]
    return rows


def frozen_frame(args):
    from sqlalchemy import select, text
    from app.config import settings
    from app.db import DB, Candidate, Run, Snapshot
    root = Path(args.audit)
    plan = load(root / 'geography-selection.json')
    protocol_path = root / 'national-manual-protocol.json'
    protocol = load(protocol_path)
    checkpoint_path = root / 'benchmark-checkpoint.json'
    checkpoint = load(checkpoint_path)
    context = load(root / 'context.json')
    if context.get('project') != 'companyscout-national-20261120' or settings.app_origin != 'http://localhost:3105':
        raise ValueError('Selection is restricted to the isolated restored national benchmark.')
    if checkpoint.get('round_stage') != 'A':
        raise ValueError('Freeze the Stage A sample before advancing its underlying runs to another stage.')
    accepted = 'A' in checkpoint.get('completed_stages', [])
    if not accepted and not (checkpoint.get('stopped') and args.incomplete_terminal_reason):
        raise ValueError('Stage A must be terminal; incomplete terminal sampling requires an explicit reason.')
    if checkpoint.get('selection_sha256') != plan['selection_sha256']:
        raise ValueError('Geographic selection does not match the checkpoint.')
    run_meta = {r['id']: r for r in checkpoint['runs'].values()}
    if not run_meta:
        raise ValueError('No actual national benchmark runs.')
    rows = []
    with DB() as db:
        db.execute(text('SET TRANSACTION READ ONLY'))
        runs = db.execute(select(Run.id, Run.status, Run.generation, Run.title,
                                 Run.config['area_ids'].label('area_ids'), Run.config['source'].label('source'))
                          .where(Run.id.in_(run_meta))).mappings().all()
        if len(runs) != len(run_meta):
            raise ValueError('A checkpoint run is missing from the restored benchmark database.')
        for run in runs:
            if run['status'] in ('queued', 'running'):
                raise ValueError('No sampling while benchmark runs are active.')
            if not run['title'].startswith('National2026:' + plan['selection_sha256'][:10] + ':'):
                raise ValueError('Run is outside the frozen national population.')
            if run['area_ids'] != [run_meta[run['id']]['area_id']]:
                raise ValueError('A run is not the declared single municipality.')
        run_facts = {run['id']: dict(run) for run in runs}
        query = select(Snapshot.id.label('snapshot_id'), Snapshot.run_id, Snapshot.company_id,
                       Snapshot.outcome, Snapshot.data['crawl']['page_count'].as_integer().label('page_count'),
                       Snapshot.data['profiles'].label('profiles'), Snapshot.data['candidate_ids'].label('candidate_ids'))
        for result in db.execute(query.where(Snapshot.run_id.in_(run_meta),
                                            Snapshot.outcome.in_(['qualified', 'needs_review']))).mappings():
            if len(rows) >= MAX_FRAME_ROWS:
                raise ValueError('Manual sampling frame exceeds its 100,000-row limit.')
            row = dict(result)
            row.update(state=run_meta[row['run_id']]['state'], municipality=run_meta[row['run_id']]['name'],
                       area_id=run_meta[row['run_id']]['area_id'], run_generation=run_facts[row['run_id']]['generation'])
            rows.append(row)
        candidates = [dict(r) for r in db.execute(select(Candidate.id, Candidate.run_id, Candidate.source_id,
                        Candidate.data['source_ids'].label('source_ids')).where(Candidate.run_id.in_(run_meta))).mappings()]
        db.rollback()
    rows = link_captures(rows, candidates, capture_index(root))
    state_names = sorted({area['state'] for area in plan['selected']})
    result = select_cases(rows, state_names, [p['name'] for p in plan['profiles']], protocol['seed'])
    frozen = {'created_at': datetime.now(timezone.utc).isoformat(), 'protocol_sha256': file_digest(protocol_path),
              'checkpoint_sha256': file_digest(checkpoint_path), 'selection_sha256': plan['selection_sha256'],
              'stage_A_accepted': accepted, 'incomplete_terminal_reason': args.incomplete_terminal_reason or None,
              'selection_before_person_or_email_completeness_inspection': True,
              'eligible_frame_sha256': digest(rows), 'selected_sha256': digest(result['selected']),
              'observed_states': sorted({r['state'] for r in rows}), 'planned_states': state_names,
              'states_with_source_backed_eligible_companies': sorted({r['state'] for r in rows if (r.get('page_count') or 0) > 0}),
              'source_only_manual_labels_status': 'pending', **result}
    frame_path = root / 'national-manual-sampling-frame.json'
    selection_path = root / 'national-manual-selection.json'
    if frame_path.exists() or selection_path.exists():
        raise ValueError('Manual selection has already been frozen; never redraw it silently.')
    freeze(frame_path, {'rows': rows, 'sha256': digest(rows), 'permitted_projection_only': True})
    freeze(selection_path, frozen)
    return {'selected': len(result['selected']), 'eligible': result['eligible_company_snapshots'],
            'unavailable_state_outcome_slots': len(result['unavailable_state_outcome_slots']),
            'selected_sha256': frozen['selected_sha256']}


def targeted_cases(people, frame, seed):
    eligible = {(r['run_id'], r['snapshot_id'], r['company_id']) for r in frame
                if r['outcome'] in ('qualified', 'needs_review') and (r.get('page_count') or 0) > 0}
    by_kind = {'publicly_attributed_work_email': {}, 'generated_unverified': {}}
    for person in people:
        kind = person.get('email_classification')
        if kind not in by_kind or person.get('is_relevant_decision_maker') is not True:
            continue
        if (person.get('run_id'), person.get('snapshot_id'), person.get('company_id')) not in eligible:
            continue
        if not person.get('person_id'):
            continue
        row = {k: person[k] for k in ('run_id', 'snapshot_id', 'company_id', 'person_id')}
        row['classification'] = kind
        row['selection_hash'] = stable_key(row, seed, kind)
        key = (row['company_id'], row['person_id'])
        prior = by_kind[kind].get(key)
        if prior is None or row['selection_hash'] < prior['selection_hash']:
            by_kind[kind][key] = row
    # A person with a retained published address is not a generated-only person.
    for key in by_kind['publicly_attributed_work_email']:
        by_kind['generated_unverified'].pop(key, None)
    selected = []
    counts = {}
    for kind, limit in (('publicly_attributed_work_email', 20), ('generated_unverified', 10)):
        ordered = sorted(by_kind[kind].values(), key=lambda r: r['selection_hash'])
        counts[kind] = {'eligible_people': len(ordered), 'selected_people': min(limit, len(ordered)), 'limit': limit}
        selected.extend(ordered[:limit])
    return {'selected': selected, 'counts': counts,
            'interpretation': 'Separate deliberately email-enriched diagnostic; never a prevalence or base-sample denominator.'}


def freeze_targets(args):
    root = Path(args.audit)
    protocol = load(root / 'national-manual-protocol.json')
    selection = load(root / 'national-manual-selection.json')
    frame = load(root / 'national-manual-sampling-frame.json')
    if selection['protocol_sha256'] != file_digest(root / 'national-manual-protocol.json') or frame['sha256'] != digest(frame['rows']):
        raise ValueError('Frozen protocol/frame changed.')
    path = Path(args.people_jsonl)
    if path.stat().st_size > 512 * 1024**2:
        raise ValueError('People package exceeds the explicit 512 MiB diagnostic input limit.')
    with path.open(encoding='utf-8') as source:
        result = targeted_cases((json.loads(line) for line in source if line.strip()), frame['rows'],
                                protocol['separate_targeted_email_diagnostic']['seed'])
    result.update(created_at=datetime.now(timezone.utc).isoformat(),
                  protocol_sha256=selection['protocol_sha256'], base_selection_sha256=selection['selected_sha256'],
                  actual_application_people_package_sha256=file_digest(path), selected_sha256=digest(result['selected']))
    freeze(root / 'national-targeted-email-selection.json', result)
    return result['counts']


def safe_capture(root, record):
    raw_path = root / record['path']
    path = raw_path.resolve()
    if not path.is_relative_to((root / 'source-captures').resolve()) or raw_path.is_symlink():
        raise ValueError('Unsafe saved source-capture path.')
    if record.get('raw_bytes', 0) > MAX_CAPTURE_BYTES:
        raise ValueError('Saved source capture exceeds the explicit 64 MiB per-file review limit.')
    with gzip.open(path, 'rb') as stream:
        raw = stream.read(MAX_CAPTURE_BYTES + 1)
    if len(raw) > MAX_CAPTURE_BYTES or len(raw) != record.get('raw_bytes'):
        raise ValueError('Saved source-capture size does not match the bounded index.')
    if hashlib.sha256(raw).hexdigest() != record.get('raw_sha256'):
        raise ValueError('Saved source-capture hash does not match the production output copy.')
    return json.loads(raw)


def source_reader(args):
    from bs4 import BeautifulSoup
    root = Path(args.audit)
    selection = load(root / 'national-manual-selection.json')
    if selection['protocol_sha256'] != file_digest(root / 'national-manual-protocol.json') or selection['selected_sha256'] != digest(selection['selected']):
        raise ValueError('Frozen protocol/selection changed before source review.')
    rows = [] if args.targeted_only else list(selection['selected'])
    if args.include_targeted or args.targeted_only:
        targets = load(root / 'national-targeted-email-selection.json')
        if targets['base_selection_sha256'] != selection['selected_sha256'] or targets['selected_sha256'] != digest(targets['selected']):
            raise ValueError('Targeted selection is not the unchanged companion diagnostic.')
        keys = {(r['run_id'], r['snapshot_id'], r['company_id']) for r in targets['selected']}
        rows.extend(r for r in load(root / 'national-manual-sampling-frame.json')['rows']
                    if (r['run_id'], r['snapshot_id'], r['company_id']) in keys)
    unique = {(r['run_id'], r['snapshot_id']): r for r in rows}
    folder = root / ('manual-targeted-source-only' if args.targeted_only else 'manual-source-only')
    folder.mkdir(exist_ok=True)
    if (folder / 'index.json').exists():
        raise ValueError('Source-only reader output already frozen; preserve it.')
    index = []
    for case_number, row in enumerate(unique.values(), 1):
        record = {'case': case_number, 'run_id': row['run_id'], 'snapshot_id': row['snapshot_id'],
                  'company_id': row['company_id'], 'state': row['state'], 'municipality': row['municipality'],
                  'pages': [], 'unavailable': [], 'source_first_labels': 'pending'}
        for capture in row.get('source_captures') or []:
            try:
                saved = safe_capture(root, capture)
            except (OSError, ValueError, KeyError, json.JSONDecodeError) as error:
                record['unavailable'].append({'capture': capture.get('path'), 'reason': str(error)})
                continue
            for page_number, page in enumerate(saved.get('pages') or [], 1):
                if page_number > 20:
                    record['unavailable'].append({'capture': capture.get('path'), 'reason': 'Explicit20-page manual reader bound.'})
                    break
                stem = f'{case_number:02d}-{len(record["pages"]) + 1:02d}'
                source = str(page.get('html') or page.get('text') or '')
                if not source:
                    record['unavailable'].append({'capture': capture.get('path'), 'url': page.get('url'), 'reason': 'No readable saved HTML/text.'})
                    continue
                soup = BeautifulSoup(source, 'html.parser')
                for tag in soup(['script', 'style', 'noscript']): tag.decompose()
                for link in soup.find_all('a', href=True):
                    link.append(' [' + link['href'] + ']')
                text = '\n'.join(line.strip() for line in soup.get_text('\n').splitlines() if line.strip())
                date = page.get('retrieved')
                header = json.dumps({'url': page.get('url'), 'retrieved': date,
                                     'type': page.get('document_type') or page.get('content_type') or 'html',
                                     'document_warnings': page.get('document_warnings') or [],
                                     'raw_original_document_bytes_available': False if page.get('document_type') else None,
                                     'raw_capture_sha256': capture['raw_sha256']},
                                    ensure_ascii=False, indent=2)
                text_path = folder / (stem + '.txt')
                markup_path = folder / (stem + '.html.txt')
                text_value = header + '\n\n' + text
                for path, value in ((text_path, text_value), (markup_path, source)):
                    if path.exists() and path.read_text(encoding='utf-8') != value:
                        raise ValueError('A previously prepared source-only page changed; refusing to overwrite it.')
                    if not path.exists():
                        with path.open('x', encoding='utf-8') as output: output.write(value)
                # Inert source text preserves original markup, never executes its JS.
                record['pages'].append({'url': page.get('url'), 'retrieved': date,
                                        'date_status': 'source_dated' if date else 'undated_requires_review',
                                        'capture': capture['path'], 'raw_capture_sha256': capture['raw_sha256'],
                                        'text_path': stem + '.txt', 'original_markup_path': stem + '.html.txt'})
        if not row.get('source_captures'):
            record['unavailable'].append({'reason': 'No matching retained production crawler capture; no replacement or live fallback.'})
        index.append(record)
    freeze(folder / 'index.json', {'created_at': datetime.now(timezone.utc).isoformat(),
        'base_selection_sha256': selection['selected_sha256'], 'source_only': True,
        'extracted_person_or_email_claims_shown': False, 'live_network_requests': 0, 'cases': index})
    return {'cases': len(index), 'pages': sum(len(r['pages']) for r in index),
            'cases_without_pages': sum(not r['pages'] for r in index)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit', default='/audit')
    sub = parser.add_subparsers(dest='action', required=True)
    select_parser = sub.add_parser('select')
    select_parser.add_argument('--incomplete-terminal-reason')
    targets = sub.add_parser('targets')
    targets.add_argument('--people-jsonl', required=True)
    reader = sub.add_parser('read')
    reader.add_argument('--include-targeted', action='store_true')
    reader.add_argument('--targeted-only', action='store_true', help='Separate diagnostic folder; never redraw/overwrite base source review')
    args = parser.parse_args()
    result = {'select': frozen_frame, 'targets': freeze_targets, 'read': source_reader}[args.action](args)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__': main()
