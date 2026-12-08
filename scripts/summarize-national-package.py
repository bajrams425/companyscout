"""Read actual package files and its conservative identity index; no app/DB/network."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import sqlite3


def rows(path):
    with path.open(encoding='utf-8-sig') as source:
        for line in source:
            if line.strip():
                yield json.loads(line)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists() and any(args.output.iterdir()):
        raise ValueError('Use a new output folder; existing analyses are preserved.')
    args.output.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((args.package / 'manifest.json').read_text(encoding='utf-8'))
    if manifest['status'] != 'complete':
        raise ValueError('Only completed immutable packages can be summarized.')
    db = sqlite3.connect((args.package / 'identity-index.sqlite').resolve().as_uri() + '?mode=ro', uri=True)
    selected = set(r[0] for r in db.execute('''SELECT record_id FROM
        (SELECT record_id,ROW_NUMBER() OVER(PARTITION BY group_id ORDER BY investigated DESC,seq DESC) AS ordinal FROM companies)
        WHERE ordinal=1'''))
    db.close()
    companies = {r['record_id']: r for r in rows(args.package / 'companies.jsonl') if r['record_id'] in selected}
    assert len(companies) == manifest['metrics']['conservative_unique_company_groups']
    people = {}
    for person in rows(args.package / 'decision-makers.jsonl'):
        if person['company_record_id'] in selected:
            people[(person['company_record_id'], person['person_group_id'])] = person
    by_company = defaultdict(list)
    for person in people.values():
        by_company[person['company_record_id']].append(person)
    # Run metadata is exported verbatim inside its wrapper.
    runs = {}
    for r in rows(args.package / 'runs.jsonl'):
        rid = r.get('run_id') or r.get('id')
        runs[rid] = r
    outcome = Counter(r['outcome'] for r in companies.values())
    reasons = Counter()
    assessments = Counter()
    for c in companies.values():
        for reason in c.get('reasons') or []:
            reasons[(c['outcome'], str(reason))] += 1
        assessments[(c['outcome'], str(c['assessment'].get('status')))] += 1
    qualified = [c for c in companies.values() if c['outcome'] == 'qualified']
    relevant = [p for p in people.values() if companies[p['company_record_id']]['outcome'] == 'qualified' and p.get('is_relevant_decision_maker')]
    identified = [p for p in people.values() if companies[p['company_record_id']]['outcome'] == 'qualified' and p.get('is_decision_maker')]
    assert len(identified) == manifest['metrics']['qualified_identified_decision_makers']
    assert len(relevant) == manifest['metrics']['qualified_relevant_decision_makers']
    contact = Counter()
    legal = Counter()
    profiles = defaultdict(Counter)
    geo = defaultdict(Counter)
    for c in companies.values():
        run = runs[c['run_id']]
        config = run.get('config') or (run.get('run') or {}).get('config')
        area = config['areas'][0]
        key = (area['state'], area['name'])
        geo[key]['reporting_groups'] += 1
        geo[key][c['outcome']] += 1
        geo[key]['page_evaluated'] += bool(c['website_evidence_evaluated'])
        geo[key]['strict_investigated'] += bool(c['website_evidence_evaluated'] and c['identity_corroborated'])
        for name in c.get('profiles') or []:
            profiles[name]['matched_reporting_groups'] += 1
            profiles[name][c['outcome']] += 1
            profiles[name]['strict_investigated'] += bool(c['website_evidence_evaluated'] and c['identity_corroborated'])
        if c['outcome'] != 'qualified':
            continue
        data = c['data']
        legal[c.get('legal_form') or 'unknown'] += 1
        contacts = data.get('contacts') or []
        p = by_company[c['record_id']]
        fields = {
            'legal_name': bool(c.get('legal_name')),
            'legal_form': bool(c.get('legal_form')),
            'full_register_tuple': all(data.get(k) for k in ('register_court', 'register_type', 'register_number')),
            'company_level_email': any(x.get('kind') == 'email' and x.get('association') == 'company' and x.get('value') for x in contacts),
            'company_level_phone': any(x.get('kind') == 'phone' and x.get('association') == 'company' and x.get('value') for x in contacts),
            'named_identified_decision_maker': any(x.get('is_decision_maker') for x in p),
            'named_relevant_decision_maker': any(x.get('is_relevant_decision_maker') for x in p),
            'published_individual_email_any_identified': any(x.get('is_decision_maker') and x['email_classification'] == 'publicly_attributed_work_email' for x in p),
            'generated_suggestion_any_identified': any(x.get('is_decision_maker') and x['email_classification'] == 'generated_unverified' for x in p),
            'published_service_area': bool(data.get('service_areas')),
            'published_business_activities': bool(data.get('services')),
            'supported_employee_count': any(data.get(k) is not None for k in ('employee_count', 'company_size', 'employees')),
        }
        contact.update(k for k, v in fields.items() if v)
    result = {
        'scope': 'Chosen assessed-evidence-preferred observation per conservative reporting group, matching package SQLite summary; unresolved company IDs are not proven unique legal companies.',
        'qualified_company_denominator': len(qualified), 'unique_reporting_group_outcomes': dict(outcome),
        'qualified_company_fields': {k: {'present': contact[k], 'missing': len(qualified)-contact[k], 'missing_percent': round(100*(len(qualified)-contact[k])/len(qualified), 2) if qualified else None} for k in fields},
        'qualified_legal_form_groups': dict(legal),
        'identified_priority': dict(Counter(p.get('priority') or 'unknown' for p in identified)),
        'relevant_priority': dict(Counter(p.get('priority') or 'unknown' for p in relevant)),
        'identified_email_classes': dict(Counter(p['email_classification'] for p in identified)),
        'relevant_email_classes': dict(Counter(p['email_classification'] for p in relevant)),
        'assessment_statuses': [{'outcome': a, 'assessment': b, 'groups': n} for (a,b),n in sorted(assessments.items())],
        'exact_reasons_nonexclusive': [{'outcome': a, 'reason': b, 'groups': n} for (a,b),n in reasons.most_common()],
        'profile_membership_note': 'Multi-profile memberships overlap; rows must not be added as unique companies. No unidentified industry/size is inferred.',
    }
    (args.output / 'completeness-and-reasons.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    for file, mapping, first in [('geographic-results.csv', geo, ['State', 'Municipality']), ('profile-results.csv', profiles, ['Matched profile'])]:
        keys = sorted({key for values in mapping.values() for key in values})
        with (args.output / file).open('w', newline='', encoding='utf-8-sig') as target:
            writer = csv.writer(target)
            writer.writerow(first + keys)
            for key, values in sorted(mapping.items()):
                writer.writerow((list(key) if isinstance(key, tuple) else [key]) + [values[k] for k in keys])
    print(json.dumps({k: v for k, v in result.items() if k not in ('exact_reasons_nonexclusive', 'assessment_statuses')}, ensure_ascii=True, indent=2))


if __name__ == '__main__':
    main()
