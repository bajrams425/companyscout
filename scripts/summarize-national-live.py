"""Read frozen original observations; never count replay as new live research."""
import csv
import gzip
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'services/backend'))
from app.candidates import website_info, canonical_domain, source_ids

AUDIT = ROOT / 'data/national-benchmark-20261120'


def rows(name):
    with (AUDIT / name).open(encoding='utf-8') as source:
        for line in source:
            if line.strip(): yield json.loads(line)


def main():
    runs = {r['id']: r for r in rows('original-live-runs.jsonl')}
    candidates = {c['id']: c for c in rows('original-live-candidates.jsonl')}
    source_groups = {}; parent = {}; selected = set(); usable = set()
    attempted = set(); accessed = set(); captures = 0; max_retrieved = None
    by_state = defaultdict(lambda: {'run_ids': set(), 'attempted_hosts': set(), 'accessed_hosts': set(),
                                    'raw_retained': 0, 'observed_matching_hits': 0})
    states = {rid: r['config']['areas'][0]['state'] for rid, r in runs.items()}
    def find(key):
        parent.setdefault(key, key)
        if parent[key] != key: parent[key] = find(parent[key])
        return parent[key]
    def unite(keys):
        root = find(keys[0])
        for key in keys[1:]: parent[find(key)] = root
    for candidate in candidates.values():
        data = candidate['data']; ids = source_ids(data) if data.get('source_id') else [candidate['source_id']]
        unite(ids); source_groups[candidate['id']] = ids[0]
        if data.get('processing_decision') != 'candidate_limit' and candidate['status'] != 'suppressed':
            selected.add(ids[0])
        urls, _ = website_info(data)
        if urls: usable.add(canonical_domain(urls[0]))
        decision = data.get('crawl_decision') or {}
        if urls and decision.get('attempted') and data.get('processing_decision') != 'cache_reused':
            host = canonical_domain(urls[0]); attempted.add(host)
            by_state[states[candidate['run_id']]]['attempted_hosts'].add(host)
    # Interrupted attempts have durable candidate IDs even without a final result.
    recoveries = []
    for rid, run in runs.items():
        state = by_state[states[rid]]; state['run_ids'].add(rid)
        state['raw_retained'] += run['dataset'].get('raw_candidates', run['counters'].get('raw_candidates', 0))
        state['observed_matching_hits'] += sum(m.get('regional_matches', 0) for m in run['dataset'].get('source_metrics', {}).values())
        for recovery in run['counters'].get('recovered_crawls', []):
            recoveries.append({'run_id': rid, **recovery})
            candidate = candidates.get(recovery['candidate_id'])
            if candidate:
                urls, _ = website_info(candidate['data'])
                if urls:
                    host = canonical_domain(urls[0]); attempted.add(host); state['attempted_hosts'].add(host)
    # All allowed completed child outputs are independently retained, including
    # the standby-interrupted generation. This is access evidence, not a verdict.
    for capture in rows('source-capture-index.jsonl'):
        if capture['module'] != 'app.crawler' or capture['run_id'] not in runs: continue
        captures += 1
        cid = capture['candidate_generation_token'].rsplit('-', 1)[0]
        candidate = candidates.get(cid)
        if not candidate: raise ValueError('Raw capture lacks an original candidate.')
        with gzip.open(AUDIT / capture['path'], 'rt', encoding='utf-8') as source: raw = json.load(source)
        urls, _ = website_info(candidate['data'])
        if urls:
            host = canonical_domain(urls[0]); attempted.add(host)
            by_state[states[candidate['run_id']]]['attempted_hosts'].add(host)
            if raw.get('pages'):
                accessed.add(host); by_state[states[candidate['run_id']]]['accessed_hosts'].add(host)
        for page in raw.get('pages', []):
            stamp = page.get('retrieved')
            if stamp and (max_retrieved is None or stamp > max_retrieved): max_retrieved = stamp
    status = Counter(c['status'] for c in candidates.values())
    processing = Counter(c['data'].get('processing_decision') or '(none)' for c in candidates.values())
    outcomes = Counter(s['outcome'] for s in rows('original-live-snapshots.jsonl'))
    counter = lambda key: sum(r['counters'].get(key, 0) for r in runs.values())
    result = {
        'source': 'Immutable original live Run/Candidate/Snapshot JSONL and raw child captures; no replays.',
        'created_at': datetime.now(timezone.utc).isoformat(), 'runs': len(runs), 'states': len(by_state),
        'A1_observed_matching_source_hits_nondeduplicated': sum(s['observed_matching_hits'] for s in by_state.values()),
        'A2_retained_raw_source_observations': sum(s['raw_retained'] for s in by_state.values()),
        'B_retained_candidate_groups_by_exact_source_alias_overlap': len({find(k) for k in source_groups.values()}),
        'C_selected_retained_candidate_groups': len({find(k) for k in selected}),
        'unique_usable_candidate_website_hosts': len(usable),
        'D_unique_website_hosts_attempted_including_recovered_incomplete': len(attempted),
        'E_unique_website_hosts_with_permitted_company_page_output': len(accessed),
        'website_attempt_events_including_repeats': counter('websites_attempted'),
        'completed_crawls_with_pages_observations': counter('websites_with_pages'),
        'observed_company_http_request_attempts': counter('requests'),
        'uncertain_request_ceiling': counter('uncertain_request_ceiling'),
        'successful_retained_pages_observations': counter('pages'),
        'original_snapshot_outcomes_records_not_unique_legal_companies': dict(outcomes),
        'candidate_statuses': dict(status), 'candidate_processing_decisions': dict(processing),
        'J_deferred_or_pending_candidate_records': status['deferred'] + status['pending'],
        'retained_crawl_capture_files_including_generations': captures,
        'incomplete_attempt_recoveries': recoveries,
        'discovery_parquet_bytes': sum(m.get('bytes_downloaded', 0) for r in runs.values()
            for m in r['dataset'].get('source_metrics', {}).values() if not m.get('cache_hit')),
        'discovery_source_caps_omitted_observations': sum(m.get('omitted_by_source_cap', 0) for r in runs.values()
            for m in r['dataset'].get('source_metrics', {}).values()),
        'sampled_peak_child_rss_mib': max(r['counters'].get('sampled_peak_child_rss_mb', 0) for r in runs.values()),
        'sampled_peak_parent_rss_mib': max(r['counters'].get('sampled_peak_parent_rss_mb', 0) for r in runs.values()),
        'sampled_child_cpu_seconds': counter('sampled_child_cpu_seconds'),
        'latest_successful_page_retrieved_at': max_retrieved,
        'definitions': {'A1': 'Observed matching hits across bounded regional queries; repeated source IDs may occur; no missing fields inferred for omitted records.',
          'A2': 'Retained source records after adapter cap, before within-run candidate merging.',
          'B': 'Candidate/place groups, not proven unique legal companies; no domain-only merging.',
          'C': 'Selected processing pools; independent website budgets defer most. Not investigated-company count.',
          'D_E': 'Canonical hostname (www removed), not verified site ownership or legal-company count; includes any reached candidate-site type. No robots-only response counted as company-page access.',
          'target_F': 'Use corrected production identity and assessment output; never raw/done/deferred/site counts.',
          'scope': 'Conditional on selected ranked, capped geography/profile pools, not German population coverage.'}}
    (AUDIT / 'live-research-summary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    with (AUDIT / 'live-geographic-summary.csv').open('w', encoding='utf-8-sig', newline='') as output:
        writer = csv.writer(output); writer.writerow(['State', 'Municipality runs', 'Observed source hits', 'Retained raw records', 'Unique attempted website hosts', 'Unique accessed website hosts'])
        for state, values in sorted(by_state.items()):
            writer.writerow([state, len(values['run_ids']), values['observed_matching_hits'], values['raw_retained'], len(values['attempted_hosts']), len(values['accessed_hosts'])])
    print(json.dumps({k: v for k, v in result.items() if not isinstance(v, (dict, list))}))


if __name__ == '__main__': main()
