"""Summarize sampled live resources, excluding later tests and offline work."""
import json
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'data/national-benchmark-20261120'


def date(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))


def main():
    budget = json.loads((ROOT / 'execution-budget.json').read_text(encoding='utf-8'))
    start = date(budget['live_research_started_at'])
    end = date(budget['live_research_deadline_at'])
    rows = []
    for line in (ROOT / 'resources.jsonl').read_text(encoding='utf-8-sig').splitlines():
        row = json.loads(line)
        if start <= date(row['sampled_at']) <= end:
            rows.append(row)
    standby = json.loads((ROOT / 'national-worker-interruption-diagnosis.json').read_text(encoding='utf-8'))['root_cause']['modern_standby_seconds']
    services = {}
    units = {'B': 1, 'kB': 1000, 'MB': 1000**2, 'GB': 1000**3, 'KiB': 1024, 'MiB': 1024**2, 'GiB': 1024**3}
    for row in rows:
        for item in row.get('containers', []):
            name = item['Name']
            if not name.startswith('companyscout-national-20261120-'):
                continue
            value, unit = re.fullmatch(r'([\d.]+)([A-Za-z]+)', item['MemUsage'].split(' / ')[0]).groups()
            entry = services.setdefault(name, {'sampled_peak_memory_mib': 0, 'sampled_peak_cpu_percent': 0})
            entry['sampled_peak_memory_mib'] = max(entry['sampled_peak_memory_mib'], round(float(value) * units[unit] / 1024**2, 2))
            entry['sampled_peak_cpu_percent'] = max(entry['sampled_peak_cpu_percent'], float(item['CPUPerc'].rstrip('%')))
    out = {
        'scope': 'Actual monitor samples within live research window only; sampling gap and OS standby prevent continuous peak or CPU integration claims.',
        'live_window_started_at': start.isoformat(), 'live_deadline_at': end.isoformat(),
        'maximum_wall_seconds': (end - start).total_seconds(),
        'confirmed_host_standby_seconds_within_window': standby,
        'wall_window_minus_standby_seconds_not_cpu_time': round((end-start).total_seconds()-standby, 3),
        'samples': len(rows), 'first_sample': rows[0]['sampled_at'], 'last_sample': rows[-1]['sampled_at'],
        'minimum_sampled_host_available_mib': min(r['host_available_mib'] for r in rows),
        'maximum_sampled_host_commit_percent': max(r['host_commit_percent'] for r in rows),
        'minimum_sampled_guest_available_bytes': min(r['guest_available_bytes'] for r in rows),
        'minimum_sampled_host_disk_free_bytes': min(r['host_disk_free_bytes'] for r in rows),
        'maximum_observed_worker_oom_kills': max(r.get('worker_oom_kills', 0) for r in rows),
        'critical_samples': sum(bool(r.get('critical')) for r in rows),
        'container_sampled_peaks': services,
        'duration_note': 'Offline re-extraction, contact pattern evaluation, exports, tests and reporting finished after the two-hour live window; they add no live research credit.',
    }
    (ROOT / 'live-resource-summary.json').write_text(json.dumps(out, indent=2), encoding='utf-8')
    print(json.dumps(out, indent=2))


if __name__ == '__main__':
    main()
