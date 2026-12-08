"""Assemble a documented saved-run package from a read-only JSON capture.

No application/database imports, extraction, network requests or service actions.
Usage: python scripts/build-dataset-package.py capture.json package-folder
"""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlsplit

import xlsxwriter


def json_text(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def text(value):
    if value is None or value == [] or value == {}:
        return ''
    if isinstance(value, (dict, list, tuple)):
        return json_text(value)
    if isinstance(value, bool):
        return 'true' if value else 'false'
    return str(value)


def csv_safe(value):
    value = text(value)
    # CSV quoting does not prevent Excel/LibreOffice formula execution.
    return "'" + value if re.match(r'^[\s\ufeff]*[=+\-@]', value) else value


def source_records(candidate):
    records = candidate['data'].get('discovery_records')
    return records if isinstance(records, list) and records else [candidate['data']]


def source_ids(candidate):
    data = candidate['data']
    return list(dict.fromkeys([candidate['source_id'], *data.get('source_ids', []),
                              *(r.get('source_id') or r.get('id') for r in source_records(candidate))]))


def sourced(candidate, field, alternate=None):
    result = []
    for record in source_records(candidate):
        value = record.get(field)
        if value is None and alternate:
            value = record.get(alternate)
        if value is not None and value != [] and value != {} and value != '':
            result.append({'source': record.get('source_adapter'),
                           'source_record_id': record.get('source_id') or record.get('id'),
                           'value': value})
    return result


def saved_assessment(data, outcome):
    """Reporting labels for saved coverage, without requalifying any result."""
    crawl = data.get('crawl') or {}
    skip = crawl.get('skip_reason')
    pages = crawl.get('page_count', len(crawl.get('page_manifest') or []))
    if skip == 'source_closed' and outcome == 'excluded':
        return 'source_excluded_website_not_assessed'
    if skip == 'website_limit':
        return 'not_assessed_website_budget'
    if skip == 'rejected_url':
        return 'not_assessed_rejected_url'
    if skip == 'missing_website' or (not data.get('website') and not pages):
        return 'not_assessed_no_website'
    if not pages:
        return 'no_permitted_pages_returned'
    return 'website_evidence_assessed'


def processing_reason(candidate, run):
    data = candidate['data']
    if data.get('processing_decision'):
        return data['processing_decision']
    if candidate['status'] == 'pending' and run['status'] not in ('running', 'queued'):
        return (run.get('counters') or {}).get('crawl_stop_reason') or 'not_processed_run_' + run['status']
    return candidate['status']


def company_contacts(data, kind):
    return [c.get('value') for c in data.get('contacts') or [] if isinstance(c, dict)
            and c.get('kind') == kind and c.get('association') == 'company' and c.get('value')]


GENERIC = re.compile(r'^(?:info|kontakt|contact|office|hello|hallo|email|e-mail|mail|service|support|sales|vertrieb|marketing|team|zentrale|buchhaltung|datenschutz|privacy|jobs|karriere|bewerbung|recruiting|presse|press|projekte|projects|management)(?:[._+\-]|@)', re.I)


def email_sources(data, role, value):
    if not isinstance(value, str):
        return []
    name = str(role.get('name') or '').casefold()
    return [e for e in data.get('evidence') or [] if isinstance(e, dict)
            and e.get('field') == 'roles.email' and str(e.get('value') or '').casefold() == value.casefold()
            and name and name in str(e.get('context') or '').casefold()]


def http_url(value):
    try:
        parsed = urlsplit(value)
        return isinstance(value, str) and not any(ord(c) < 32 for c in value) and parsed.scheme in ('https', 'http') and parsed.hostname and not parsed.username and not parsed.password
    except (ValueError, TypeError):
        return False


def named_rows(snapshots):
    """Project existing records only. Do not run a new attribution/extraction pass."""
    rows = []
    for snap in snapshots:
        data = snap['data']
        canonical = data.get('decision_makers')
        existing = canonical if isinstance(canonical, list) and canonical else [r for r in data.get('roles') or [] if isinstance(r, dict) and r.get('entity_type') == 'person']
        for ordinal, person in enumerate(existing, 1):
            if not isinstance(person, dict) or not person.get('name'):
                continue
            is_canonical = bool(isinstance(canonical, list) and canonical)
            raw_email = person.get('email')
            generic = bool(raw_email and GENERIC.match(raw_email))
            proofs = email_sources(data, person, raw_email)
            source = person.get('email_source_url') or next((e.get('url') for e in proofs if e.get('url')), None)
            public = bool(is_canonical and person.get('email_classification') == 'publicly_attributed_work_email'
                          and raw_email and not generic and http_url(source))
            possible = raw_email if raw_email and not generic and not public else None
            phone = person.get('phone')
            normal_phone = lambda v: re.sub(r'\D', '', str(v or ''))
            same_as_company = bool(phone and any(normal_phone(phone) == normal_phone(p) for p in company_contacts(data, 'phone')))
            note = []
            if not is_canonical:
                note.append('Existing legacy role record; individual attribution was not reprocessed or independently verified.')
            if generic:
                note.append('Shared-purpose mailbox withheld from individual email columns.')
            if same_as_company:
                note.append('Telephone also appears as company contact; individual telephone withheld.')
            if possible and not proofs:
                note.append('Legacy email has no retained dedicated person/email proof.')
            rows.append([snap['id'], snap['company_id'], ordinal, data.get('legal_name') or data.get('trading_name'),
                         snap['outcome'], person.get('name'), person.get('title'), person.get('titles'),
                         raw_email if public else None, possible,
                         person.get('email_classification') if is_canonical else 'legacy_attribution_not_reprocessed',
                         None if same_as_company else phone, person.get('phone_source_url'),
                         person.get('person_source_url') or person.get('source_url'), person.get('position_source_url'), source,
                         person.get('profile_url'), person.get('collected') or data.get('collected'), proofs or person.get('evidence'),
                         person.get('context'), person.get('conflicts') or person.get('attribution_conflicts'), ' '.join(note)])
    return rows


def assemble(capture, folder):
    folder.mkdir(parents=True, exist_ok=True)
    run = capture['run']; candidates = capture['candidates']; snapshots = capture['snapshots']
    candidates = sorted(candidates, key=lambda c: (c['data'].get('queue_order') is None, c['data'].get('queue_order') or 0, c['source_id'], c['id']))
    snapshots = sorted(snapshots, key=lambda s: (-s.get('rank', 0), s['company_id'], s['id']))
    if len({c['id'] for c in candidates}) != len(candidates):
        raise ValueError('Duplicate candidate UUIDs in capture; package would be ambiguous.')
    if len({s['id'] for s in snapshots}) != len(snapshots):
        raise ValueError('Duplicate snapshot UUIDs in capture.')
    if any(c['status'] == 'suppressed' or c['data'].get('suppressed') for c in candidates) or any(s['outcome'] == 'suppressed' or s['data'].get('suppressed') for s in snapshots):
        raise ValueError('Capture contains suppressed rows; apply removal rules in the read-only capture first.')
    links = defaultdict(list)
    for snap in snapshots:
        for sid in set(snap['data'].get('candidate_ids') or []):
            links[sid].append(snap)
    linked = {}
    for candidate in candidates:
        found = {s['id']: s for sid in source_ids(candidate) for s in links.get(sid, [])}
        linked[candidate['id']] = sorted(found.values(), key=lambda s: s['id'])

    candidate_headers = ['Candidate ID', 'Primary source-record ID', 'Discovery sources', 'Original source-record IDs',
        'Original business names by source', 'Category names / basic category by source', 'Exact taxonomy by source',
        'OSM category tags by source', 'Source-provided websites', 'Source / adapter-projected addresses', 'Coordinates by source (adapter-derived longitude, latitude)',
        'Source-provided email', 'Source-provided telephone', 'Saved queue order (1 = first)', 'Discovery priority score (not qualification)',
        'Discovery priority signals', 'Priority algorithm version', 'Processing status (stored)', 'Processing reason',
        'Original collection attempted flag', 'Cached website facts reused', 'Retained page count', 'Crawl skip reason', 'Crawl errors',
        'Linked company IDs', 'Linked result snapshot IDs', 'Linked result outcomes', 'Linked assessment coverage',
        'Source releases / extract dates', 'Source discovery dates', 'Source notices and attribution', 'Retained source-record memberships']
    candidate_rows = []
    jsonl_rows = []
    source_unique = set(); source_counts = Counter(); source_notices = []
    for candidate in candidates:
        data = candidate['data']; records = source_records(candidate); crawl = data.get('crawl_decision') or {}; priority = data.get('priority') or {}
        source_names = sorted({str(r.get('source_adapter') or 'unknown') for r in records})
        outcomes = linked[candidate['id']]
        osm_categories = []
        for record in records:
            if record.get('osm_tags'):
                tags = record['osm_tags']
                osm_categories.append({'source_record_id': record.get('source_id'), 'value': {k: tags[k] for k in ('office', 'consulting', 'consultancy', 'it', 'description') if k in tags}})
        candidate_rows.append([candidate['id'], candidate['source_id'], source_names, source_ids(candidate), sourced(candidate, 'name'),
            sourced(candidate, 'basic_category'), sourced(candidate, 'taxonomy'), osm_categories, sourced(candidate, 'websites'), sourced(candidate, 'addresses'),
            sourced(candidate, 'coordinates'), sourced(candidate, 'emails'), sourced(candidate, 'phones'), data.get('queue_order'), priority.get('score'),
            priority.get('signals') or priority, priority.get('version'), candidate['status'], processing_reason(candidate, run), crawl.get('attempted'),
            data.get('processing_decision') == 'cache_reused', crawl.get('page_count'), crawl.get('skip_reason'), crawl.get('errors'),
            list(dict.fromkeys(s['company_id'] for s in outcomes)), [s['id'] for s in outcomes],
            [{'snapshot_id': s['id'], 'outcome': s['outcome']} for s in outcomes],
            [{'snapshot_id': s['id'], 'coverage': saved_assessment(s['data'], s['outcome'])} for s in outcomes],
            sourced(candidate, 'release'), sourced(candidate, 'discovered'), sourced(candidate, 'sources'), len(records)])
        for ordinal, record in enumerate(records, 1):
            adapter = record.get('source_adapter') or 'unknown'; sid = record.get('source_id') or record.get('id')
            source_unique.add((adapter, str(sid), str(record.get('release')))); source_counts[adapter] += 1
            for notice in record.get('sources') or []:
                if notice not in source_notices:
                    source_notices.append(notice)
            jsonl_rows.append({'candidate_id': candidate['id'], 'candidate_primary_source_record_id': candidate['source_id'],
                'source_record_ordinal': ordinal, 'source_adapter': adapter, 'source_record_id': sid,
                'source_release': record.get('release'), 'representation': 'retained_adapter_projection',
                'complete_original_source_record': False,
                'retention_note': 'Saved selected source fields plus adapter annotations; not the complete original provider record. Coordinates and some address fields are adapter-derived. Suppression/removal policies apply.',
                'record': record})
    csv_path = folder / 'discovery_candidates.csv'
    with csv_path.open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.writer(handle); writer.writerow(candidate_headers)
        writer.writerows([[csv_safe(value) for value in row] for row in candidate_rows])
    with (folder / 'source_records.jsonl').open('w', encoding='utf-8', newline='\n') as handle:
        for row in jsonl_rows:
            handle.write(json_text(row) + '\n')

    reverse_links = defaultdict(list)
    for candidate in candidates:
        for snap in linked[candidate['id']]:
            reverse_links[snap['id']].append(candidate['id'])
    company_headers = ['Result snapshot ID', 'Company ID', 'Linked candidate IDs', 'Contributing source-record IDs', 'Trading name', 'Legal name', 'Legal form', 'Website',
        'Website-published address (not registry verified)', 'Saved office / source locations', 'Published service areas', 'Business profiles', 'Business activities',
        'Management (existing names, exact titles, entity types)', 'General company email (explicit company association)', 'General company telephone (explicit company association)',
        'Qualification outcome (stored)', 'Qualification reasons (stored)', 'Assessment coverage (reporting label)', 'Result rank (stored; not discovery priority)',
        'Published register court', 'Published register type', 'Published register number', 'Registry verification status (stored)', 'Impressum URLs',
        'Evidence URLs', 'Evidence collection dates', 'Collected at', 'Conflicts / unresolved claims', 'Source notices']
    company_rows = []
    for snap in snapshots:
        data = snap['data']; evidence = data.get('evidence') or []
        roles = [{k: role.get(k) for k in ('name', 'title', 'entity_type')} for role in data.get('roles') or [] if isinstance(role, dict)]
        company_rows.append([snap['id'], snap['company_id'], reverse_links[snap['id']], data.get('candidate_ids'), data.get('trading_name'), data.get('legal_name'),
            data.get('legal_form'), data.get('website'), data.get('registered_address'), data.get('locations'), data.get('service_areas'), data.get('profiles'), data.get('services'), roles,
            company_contacts(data, 'email'), company_contacts(data, 'phone'), snap['outcome'], data.get('reasons'), saved_assessment(data, snap['outcome']), snap.get('rank'),
            data.get('register_court'), data.get('register_type'), data.get('register_number'), data.get('registration_status'), data.get('legal_notice_urls'),
            list(dict.fromkeys(e.get('url') for e in evidence if isinstance(e, dict) and e.get('url'))),
            list(dict.fromkeys(e.get('retrieved') for e in evidence if isinstance(e, dict) and e.get('retrieved'))), data.get('collected'), data.get('conflicts'), data.get('sources')])
    contact_headers = ['Result snapshot ID', 'Company ID', 'Existing contact row within result', 'Company legal / trading name', 'Company qualification outcome', 'Person name (stored)',
        'Position (stored exact title)', 'Positions (existing canonical list)', 'Publicly attributed work email (existing canonical proof only)',
        'Legacy published email (attribution unverified)', 'Attribution classification (stored / legacy)', 'Published person telephone (attribution unverified for legacy)',
        'Telephone evidence URL (stored)', 'Person / role source URL (stored)', 'Position source URL (stored)', 'Email evidence URL (stored)', 'Professional profile URL (stored)',
        'Collection date (stored)', 'Existing attribution evidence', 'Published context (stored)', 'Attribution conflicts (stored)', 'Export notes']
    contacts = named_rows(snapshots)

    status_counts = dict(sorted(Counter(c['status'] for c in candidates).items()))
    outcome_counts = dict(sorted(Counter(s['outcome'] for s in snapshots).items()))
    assessments = dict(sorted(Counter(saved_assessment(s['data'], s['outcome']) for s in snapshots).items()))
    deferred = sum(c['status'] in ('pending', 'deferred') or (c['status'] == 'done' and (c['data'].get('crawl_decision') or {}).get('skip_reason') == 'website_limit') for c in candidates)
    attempts = [c for c in candidates if (c['data'].get('crawl_decision') or {}).get('attempted') and c['data'].get('processing_decision') != 'cache_reused']
    availability = []
    def available(label, origin, items, predicate, note=''):
        availability.append({'field': label, 'origin': origin, 'present': sum(bool(predicate(item)) for item in items), 'total': len(items), 'note': note})
    available('Candidate source name', 'Map-source projection', candidates, lambda c: sourced(c, 'name'))
    available('Candidate website', 'Map-source projection', candidates, lambda c: any(r.get('websites') for r in source_records(c)), 'Availability does not establish a valid or reachable website.')
    available('Candidate address', 'Map-source projection', candidates, lambda c: any(r.get('addresses') for r in source_records(c)))
    available('Candidate coordinates', 'Map-source projection', candidates, lambda c: any(r.get('coordinates') for r in source_records(c)))
    available('Candidate source email', 'Map-source projection', candidates, lambda c: any(r.get('emails') for r in source_records(c)), 'OSM email tags were not retained by this adapter.')
    available('Candidate source telephone', 'Map-source projection', candidates, lambda c: any(r.get('phones') for r in source_records(c)), 'OSM telephone tags were not retained by this adapter.')
    available('Result legal name', 'Saved website result', snapshots, lambda s: s['data'].get('legal_name'))
    available('Result legal form', 'Saved website result', snapshots, lambda s: s['data'].get('legal_form'))
    available('Result named person role', 'Saved website result', snapshots, lambda s: any(isinstance(r, dict) and r.get('entity_type') == 'person' and r.get('name') for r in s['data'].get('roles') or []))
    available('Result business profile', 'Saved website result', snapshots, lambda s: s['data'].get('profiles'))
    available('Result general email', 'Saved website result', snapshots, lambda s: company_contacts(s['data'], 'email'))
    available('Result general telephone', 'Saved website result', snapshots, lambda s: company_contacts(s['data'], 'phone'))
    qualified = [s for s in snapshots if s['outcome'] == 'qualified']
    available('Qualified result general email', 'Saved website result', qualified, lambda s: company_contacts(s['data'], 'email'))
    available('Qualified result general telephone', 'Saved website result', qualified, lambda s: company_contacts(s['data'], 'phone'))
    available('Qualified result named person role', 'Saved website result', qualified, lambda s: any(isinstance(r, dict) and r.get('entity_type') == 'person' and r.get('name') for r in s['data'].get('roles') or []))
    counts = {'discovery_candidates': len(candidates), 'enriched_companies': len(snapshots), 'named_contacts': len(contacts),
        'source_record_memberships': len(jsonl_rows), 'unique_source_records_by_adapter_id_release': len(source_unique),
        'source_record_memberships_by_adapter': dict(source_counts), 'candidate_processing_statuses': status_counts, 'result_outcomes': outcome_counts,
        'result_assessment_coverage': assessments, 'unprocessed_or_budget_deferred_candidates': deferred,
        'new_website_attempts_recorded': len(attempts), 'new_attempts_with_pages': sum(bool((c['data'].get('crawl_decision') or {}).get('page_count')) for c in attempts),
        'cached_candidates': sum(c['data'].get('processing_decision') == 'cache_reused' for c in candidates),
        'candidates_linked_to_results': sum(bool(linked[c['id']]) for c in candidates),
        'candidates_with_multiple_result_links': sum(len(linked[c['id']]) > 1 for c in candidates),
        'results_without_candidate_link': sum(not reverse_links[s['id']] for s in snapshots),
        'merged_candidate_groups': sum(len(source_records(c)) > 1 for c in candidates),
        'source_memberships_minus_candidates': len(jsonl_rows) - len(candidates),
        'existing_canonical_named_contact_rows': sum(bool(s['data'].get('decision_makers')) and len(s['data']['decision_makers']) or 0 for s in snapshots),
        'publicly_attributed_work_email_rows': sum(bool(r[8]) for r in contacts), 'legacy_possible_individual_email_rows': sum(bool(r[9]) for r in contacts),
        'shared_purpose_legacy_role_email_rows_withheld': sum('Shared-purpose mailbox withheld' in r[-1] for r in contacts)}
    config_keys = ('source', 'country', 'geography_mode', 'area_ids', 'areas', 'geometry', 'bbox', 'profiles', 'profile_ids', 'legal_forms', 'max_candidates', 'max_websites', 'max_pages', 'target_results', 'include_review', 'refresh', 'evidence_replay_of')
    filters = {key: run['config'][key] for key in config_keys if key in run['config']}
    dataset_keys = ('release', 'collection_url', 'schema', 'schema_columns', 'licences', 'adapter', 'osm_extracts', 'source_metrics', 'metrics', 'raw_by_source', 'raw_candidates', 'deduplicated_candidates', 'deduplication_merges', 'discovery_complete', 'prioritisation', 'continuations')
    datasets = {key: run['dataset'][key] for key in dataset_keys if key in run['dataset']}
    dictionary = [
        {'field': 'Candidate ID / source-record IDs', 'origin': 'Application / map sources', 'meaning': 'UUID identifies one saved candidate group; source IDs identify its retained provider records.'},
        {'field': 'Source / adapter-projected fields', 'origin': 'Overture / OpenStreetMap adapters', 'meaning': 'Saved map projections only; no website result is substituted. Overture coordinates derive from bbox xmin/ymin, not retained full geometry. OSM coordinates are mapped/representative points; addresses are synthesized from retained tags and DE may be an adapter default. JSONL retains original saved osm_tags separately.'},
        {'field': 'Exact taxonomy / OSM tags', 'origin': 'Provider taxonomy / mapped tags', 'meaning': 'Overture primary, alternate and hierarchy keys are preserved. OSM office/detail tags are separate; missing display labels stay empty.'},
        {'field': 'Queue order / priority score', 'origin': 'Saved application ranking', 'meaning': 'Queue order 1 is first. Priority signals are discovery clues, not qualification or an accuracy probability.'},
        {'field': 'Processing status / reason', 'origin': 'Saved application checkpoint', 'meaning': 'done means processing finished, not qualified; pending/deferred means unprocessed. Legacy website-limit done records remain unassessed.'},
        {'field': 'Linked company / result IDs', 'origin': 'Saved source-ID membership', 'meaning': 'Run-local intersection with result candidate_ids; no name/domain matching. Multiple links remain explicit.'},
        {'field': 'Company outcome / assessment', 'origin': 'Saved outcome / coverage label', 'meaning': 'qualified, needs_review and excluded are unchanged. Coverage labels separate no website/budget/access cases from assessed evidence.'},
        {'field': 'Identity / activities / general contacts', 'origin': 'Saved website result', 'meaning': 'Published values with retained URLs/dates; general contacts require existing company association. No official registry verification is implied.'},
        {'field': 'Named contact emails', 'origin': 'Existing saved person records', 'meaning': 'Canonical public attribution requires an existing stored classification and source URL. Legacy possible emails are separate and unverified; shared mailboxes are omitted from person columns.'},
        {'field': 'Coordinates / dates / empty values', 'origin': 'Retained provider/application fields', 'meaning': 'Coordinates are WGS84 longitude, latitude in degrees. Dates retain original timezone/notation; blank means unknown/not retained, never zero or a guessed value.'},
        {'field': 'CSV / XLSX literal text', 'origin': 'Export safety', 'meaning': 'IDs, postcodes and phones are text. CSV formula-triggering leading characters receive an apostrophe; JSONL preserves retained values. XLSX uses literal string cells.'},
        {'field': 'JSONL representation', 'origin': 'Retained adapter projection', 'meaning': 'Complete original provider records were not retained. Nested selected fields plus application annotations are preserved, subject to suppression.'}]
    overture_notice = 'Overture Places contributes mapped business names, categories, websites and available addresses/contacts. Preserve record-level provider notices and the pinned collection licence links; licences may differ by contributing source.'
    osm_notice = '© OpenStreetMap contributors; regional extracts by Geofabrik. ODbL 1.0 applies to the OSM-derived data. Preserve attribution and applicable database share-alike / machine-readable access obligations when redistributing or publicly using a derivative database.'
    attributions = [{'name': 'Overture Maps', 'text': overture_notice, 'url': 'https://docs.overturemaps.org/attribution/'},
                    {'name': 'OpenStreetMap / Geofabrik', 'text': osm_notice, 'url': 'https://www.openstreetmap.org/copyright', 'license_url': 'https://opendatacommons.org/licenses/odbl/1-0/'},
                    {'name': 'BKG boundary', 'text': 'Saved VG250 administrative boundary; generalised at 1:250,000 and transformed to WGS84. Exact saved boundary and source notices are in metadata.', 'url': 'https://gdz.bkg.bund.de/', 'license_url': 'https://www.govdata.de/dl-de/by-2-0'}]
    limitations = ['This is one saved, category-filtered run, not every business in Hannover or Germany; source coverage and source caps are incomplete.',
        'Missing source websites, rejected URLs, robots/access restrictions and budgets limit website assessment; deferred candidates are not failed validations.',
        'No fresh crawls, contact extraction, qualification changes, registry lookups or deliverability checks were performed for this package.',
        'Complete original Overture/OSM records were not retained. JSONL contains labelled adapter projections; omitted fields cannot be recovered.',
        'Existing historical results and legacy named contacts may contain uncertainty. Publicly published details do not establish registry verification, email deliverability or marketing consent.']
    pole = [c for c in candidates if any('poleposition' in str(r.get('name') or '').casefold().replace(' ', '') for r in source_records(c))]
    preview_candidates = []
    preview_choices = [
        lambda c: any(s['outcome'] == 'qualified' for s in linked[c['id']]),
        lambda c: any(s['outcome'] == 'needs_review' and saved_assessment(s['data'], s['outcome']) == 'not_assessed_no_website' for s in linked[c['id']]),
        lambda c: any(s['outcome'] == 'excluded' for s in linked[c['id']]),
        lambda c: c['status'] == 'deferred',
        lambda c: len(source_records(c)) > 1,
        lambda c: bool(pole and c['id'] == pole[0]['id'])]
    for predicate in preview_choices:
        chosen = next((c for c in candidates if c not in preview_candidates and predicate(c)), None)
        if chosen:
            preview_candidates.append(chosen)
    for candidate in candidates:
        if len(preview_candidates) >= 6:
            break
        if candidate not in preview_candidates:
            preview_candidates.append(candidate)
    preview = [{'name': c['data'].get('name') or next((r.get('name') for r in source_records(c) if r.get('name')), '(name unknown)'),
        'source': ', '.join(sorted({r.get('source_adapter') or 'unknown' for r in source_records(c)})),
        'status': c['status'] + ' / ' + ', '.join(sorted({s['outcome'] for s in linked[c['id']]})) if linked[c['id']] else c['status'],
        'website': next((str(url) for r in source_records(c) for url in r.get('websites') or []), ''),
        'note': 'Queue ' + str(c['data'].get('queue_order') or 'unknown') + '; ' + processing_reason(c, run)} for c in preview_candidates]
    pole_text = 'No PolePosition-named candidate is present in the selected saved run.'
    if pole:
        descriptions = []
        for c in pole:
            results = linked[c['id']]
            descriptions.append(f"{c['data'].get('name') or c['source_id']}: candidate {c['id']}; queue {c['data'].get('queue_order')}; {c['status']}; {processing_reason(c, run)}; linked outcomes " + (', '.join(s['outcome'] for s in results) or 'none') + '; ' + '; '.join(str(r) for s in results for r in s['data'].get('reasons') or []))
        pole_text = ' '.join(descriptions)
    inventory = [{'file': 'dataset_overview.pdf', 'description': 'Readable overview and six saved candidate examples spanning recorded statuses.'},
        {'file': 'companyscout_dataset.xlsx', 'description': 'All candidates, all saved company results, existing named contacts and dictionary.'},
        {'file': 'discovery_candidates.csv', 'description': 'All candidate rows; UTF-8 BOM, formula-safe tabular values.'},
        {'file': 'source_records.jsonl', 'description': 'Nested retained source adapter projections, explicitly not complete original records.'},
        {'file': 'metadata.json', 'description': 'Snapshot scope, counts, exact filters, availability, omissions and file sizes.'},
        {'file': 'README.md', 'description': 'Reading instructions and status/safety caveats.'},
        {'file': 'ATTRIBUTION.md', 'description': 'Distinct provider attribution and saved licence notices.'}]
    areas = filters.get('areas') or []
    geography_label = ', '.join(str(a.get('name') or a.get('id')) for a in areas) or str(filters.get('area_ids') or filters.get('bbox') or 'See saved GeoJSON')
    profile_label = '; '.join(str(p.get('name')) + ': ' + ', '.join(p.get('taxonomy') or []) for p in filters.get('profiles') or [])
    overview = {'title': 'CompanyScout dataset overview', 'subtitle': 'One frozen Hannover research run · saved data only',
        'scope': [{'label': 'Run', 'value': run['id']}, {'label': 'Created / status', 'value': str(run.get('created')) + ' / ' + run['status']},
            {'label': 'Geography', 'value': geography_label + ' (' + str(filters.get('geography_mode')) + '; saved boundary in metadata)'},
            {'label': 'Profiles / exact taxonomy', 'value': profile_label}, {'label': 'Sources / releases', 'value': str(filters.get('source')) + '; Overture ' + str(datasets.get('release')) + '; OSM ' + ', '.join(str(x.get('data_timestamp') or x.get('imported') or x.get('sha256')) for x in datasets.get('osm_extracts') or [])},
            {'label': 'Limits', 'value': f"{filters.get('max_candidates')} processed candidates; {filters.get('max_websites')} website attempts; {filters.get('max_pages')} pages/company"}],
        'counts': [{'label': 'Saved candidates', 'value': len(candidates)}, {'label': 'Source memberships', 'value': len(jsonl_rows), 'note': str(len(source_unique)) + ' distinct source ID/release combinations'},
            {'label': 'Saved company results', 'value': len(snapshots)}, {'label': 'Qualified / review / excluded', 'value': ' / '.join(str(outcome_counts.get(k, 0)) for k in ('qualified', 'needs_review', 'excluded'))},
            {'label': 'Unprocessed / budget-deferred', 'value': deferred, 'note': 'Separate candidate count; not failed company validations.'},
            {'label': 'Website facts reused / new attempts', 'value': f"{counts['cached_candidates']} / {len(attempts)}", 'note': str(counts['new_attempts_with_pages']) + ' new attempts returned pages.'},
            {'label': 'Existing named-contact rows', 'value': len(contacts), 'note': str(counts['publicly_attributed_work_email_rows']) + ' existing canonical attributed-email rows; legacy attribution is unverified.'}],
        'process': [{'title': 'Discovery sources', 'text': 'Overture Places supplies category-filtered place records. OpenStreetMap supplies tagged businesses from cached Geofabrik regional/city extracts. Neither is a company register.'},
            {'title': 'Candidate groups', 'text': 'Saved source records were conservatively deduplicated using corroborating identity evidence; one candidate can retain several provider records. This package preserves those memberships.'},
            {'title': 'Website enrichment', 'text': 'CompanyScout adds published legal identity, activities, contacts and field evidence from permitted website pages, or records missing evidence/access reasons. This export does not crawl or change any verdict.'}],
        'coverage_note': 'Review is an uncertainty/status bucket, not proof a company failed validation. Exact saved statuses and separate assessment coverage are in metadata and Excel.',
        'availability': [a for a in availability if a['field'] in ('Candidate website', 'Candidate source email', 'Candidate source telephone', 'Result legal name', 'Result general email', 'Result general telephone', 'Qualified result general email')],
        'preview': preview, 'poleposition': {'title': 'PolePosition in this saved run', 'text': pole_text}, 'fields': dictionary[:7],
        'deduplication': f"{len(jsonl_rows)} retained source memberships form {len(candidates)} candidate groups; {counts['merged_candidate_groups']} groups contain multiple source records. {len(snapshots)} company/result rows are a separate legal-identity layer. Candidate/source/result counts need not be equal.",
        'limitations': limitations, 'attributions': attributions, 'inventory': inventory}
    metadata = {'package_schema': 'companyscout-saved-run-package-1', 'exported_at': datetime.now(timezone.utc).isoformat(),
        'captured_at': capture.get('captured_at'), 'selection': capture.get('selection'),
        'run': {key: run.get(key) for key in ('id', 'title', 'status', 'phase', 'created', 'started', 'finished')},
        'filters': filters, 'datasets': datasets, 'counts': counts, 'field_availability': availability,
        'suppression': capture.get('suppression'), 'capture_integrity': capture.get('integrity'),
        'source_notices': source_notices, 'field_dictionary': dictionary,
        'status_definitions': {'candidate': {'pending': 'Discovered; not processed yet.', 'deferred': 'Discovered; left for continuation due to a saved limit.', 'done': 'Processing completed; legal-company outcome is separate.', 'suppressed': 'Omitted according to removal policy.'},
            'company_result': {'qualified': 'Met the saved run qualification rules on retained evidence.', 'needs_review': 'Uncertain, unassessed or incomplete evidence; consult assessment coverage/reasons.', 'excluded': 'Recorded exclusion under saved rules; exact reasons retained.'}},
        'linking': 'Run-local intersections of candidate provider source IDs and result candidate_ids; no name/domain inference. All links, including multiple result links, are retained.',
        'missing_values': 'Blank CSV/XLSX cells and absent/null JSON fields mean unknown or not retained; no invented values.',
        'source_projection_origins': {'overture': 'Selected Places columns only. coordinates are derived from bbox.xmin/bbox.ymin; complete original geometry and other unselected columns were not retained.',
            'osm': 'Whitelisted tags only; original email/telephone tags are not retained. coordinates are mapped/representative points, addresses synthesize selected addr tags, and country DE may be an adapter default.'},
        'omissions': ['Suppressed records/contacts are excluded or scrubbed as reported above.', 'Complete original provider records were not retained; JSONL contains labelled adapter projections.', 'No current company records or results from other runs were substituted.', 'No fresh extraction, qualification, registry or deliverability verification was performed.', 'Private application configuration, credentials, sessions and connection settings are not exported.'],
        'csv_safety': 'UTF-8 BOM, standard CSV quoting, and leading apostrophe for whitespace/BOM-prefixed = + - @ cells; XLSX uses literal string cells.',
        'overview': overview, 'file_sizes_bytes': {}}

    workbook_path = folder / 'companyscout_dataset.xlsx'
    xlsx_truncated_cells = 0
    with xlsxwriter.Workbook(str(workbook_path), {'strings_to_formulas': False, 'strings_to_urls': False}) as workbook:
        workbook.set_properties({'title': 'CompanyScout saved Hannover dataset', 'author': 'CompanyScout', 'comments': 'Frozen saved run; no new crawling or verification.'})
        header = workbook.add_format({'bold': True, 'bg_color': '#17365D', 'font_color': 'white', 'text_wrap': True, 'valign': 'top'})
        styles = [workbook.add_format({'font_name': 'Calibri', 'font_size': 11, 'text_wrap': True, 'valign': 'top', 'num_format': '@', 'bg_color': colour}) for colour in ('#FFFFFF', '#F2F5F9')]
        def sheet(name, headers, rows, freeze_cols=2):
            nonlocal xlsx_truncated_cells
            ws = workbook.add_worksheet(name)
            for col, value in enumerate(headers):
                ws.write_string(0, col, value, header)
                width = 38 if any(term in value.lower() for term in ('name', 'email', 'website', 'reason', 'source', 'address', 'evidence', 'meaning', 'notes')) else 25
                ws.set_column(col, col, width)
            for rownum, row in enumerate(rows, 1):
                for col, value in enumerate(row):
                    literal = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', text(value))
                    if len(literal) > 32760:
                        xlsx_truncated_cells += 1; literal = literal[:32700] + ' [truncated for Excel; see CSV/JSONL]'
                    if literal:
                        ws.write_string(rownum, col, literal, styles[(rownum - 1) % 2])
                    else:
                        ws.write_blank(rownum, col, None, styles[(rownum - 1) % 2])
            ws.freeze_panes(1, freeze_cols); ws.autofilter(0, 0, max(1, len(rows)), len(headers) - 1)
            ws.set_row(0, 44); ws.hide_gridlines(2); ws.set_landscape(); ws.fit_to_pages(1, 0); ws.repeat_rows(0)
        sheet('Discovery candidates', candidate_headers, candidate_rows)
        sheet('Enriched companies', company_headers, company_rows)
        if contacts:
            sheet('Named contacts', contact_headers, contacts)
        dictionary_rows = [[d['field'], d['origin'], d['meaning']] for d in dictionary]
        dictionary_rows += [['Run / exact filters', 'Saved application configuration', filters], ['Pinned datasets', 'Saved run dataset', datasets],
            ['Actual row counts / statuses', 'Captured saved records', counts], ['Field availability', 'Reported presence only', availability],
            ['Suppression / omissions', 'Removal policy', capture.get('suppression')], ['Frozen capture', 'Reporting timestamp', capture.get('captured_at')],
            ['Source attribution', 'Distinct source notices', attributions], ['Missing-value convention', 'Export', metadata['missing_values']],
            ['CSV safety', 'Export', metadata['csv_safety']], ['Source record representation', 'Export', 'Retained adapter projection; complete original source records unavailable.']]
        sheet('Metadata and field dictionary', ['Field / setting', 'Origin', 'Meaning / saved value'], dictionary_rows, 1)
    metadata['xlsx_truncated_cells'] = xlsx_truncated_cells
    if xlsx_truncated_cells:
        metadata['omissions'].append(f'{xlsx_truncated_cells} XLSX cells exceeded Excel text limits; candidate values remain in CSV and retained source projections in JSONL.')

    attribution_text = '# Attribution and source licences\n\n' + '\n\n'.join(f"## {a['name']}\n\n{a['text']}\n\nSource: {a['url']}" + ('\n\nLicence: ' + a['license_url'] if a.get('license_url') else '') for a in attributions)
    attribution_text += '\n\n## Pinned dataset licence links\n\n```json\n' + json.dumps(datasets.get('licences') or [], ensure_ascii=False, indent=2) + '\n```\n\n## Retained record-level source notices\n\nProvider-specific notices and licences are preserved separately below and in source_records.jsonl. Website-derived company evidence retains its own URLs and does not become an OSM observation.\n\n```json\n' + json.dumps(source_notices, ensure_ascii=False, indent=2) + '\n```\n'
    boundary_notices = [a.get('source') for a in areas if isinstance(a, dict) and a.get('source')]
    attribution_text += '\n## Saved administrative-boundary notices\n\n```json\n' + json.dumps(boundary_notices, ensure_ascii=False, indent=2) + '\n```\n'
    (folder / 'ATTRIBUTION.md').write_text(attribution_text, encoding='utf-8')
    readme = f"""# CompanyScout saved dataset package

Run: `{run['id']}`. Created: {run.get('created')}. Saved status: {run['status']}.
Captured: {capture.get('captured_at')}. No new crawling, extraction or qualification was performed.

This package contains **{len(candidates)} discovery candidates**, **{len(jsonl_rows)} retained source-record memberships**, **{len(snapshots)} saved company results**, and **{len(contacts)} existing named-contact rows**. All exportable saved candidates are included, not just qualified companies or the ten-result preview.

## Files and reading instructions

""" + '\n'.join('- **' + item['file'] + '** — ' + item['description'] for item in inventory) + f"""

## Status and provenance

Stored company outcomes: {json_text(outcome_counts)}. Candidate processing statuses: {json_text(status_counts)}. There are {deferred} unprocessed/budget-deferred candidate records; these are not failed company validations. Review includes missing-site, access and incomplete-evidence cases. Assessment coverage is reported separately.

The discovery table has one row per candidate UUID. Source fields are JSON arrays with their provider source-record IDs. The JSONL has one row per retained source membership, including nested fields. **Complete original provider records were not retained**: these are labelled adapter projections, never reconstructed original raw records. Overture selected columns and OSM whitelisted tags differ; unretained OSM contact tags remain unknown.

Result links use saved source-record IDs within this run. Names and domains are not used to infer identity. Enriched companies come from the run's frozen result snapshots, including all outcomes. No latest company records from other runs were substituted.

The named-contact sheet preserves existing records only. Historical roles have unverified attribution; possible legacy emails are separately labelled. The public-attribution column requires an existing canonical classification and source URL. Shared-purpose email is not an individual email. A shared company telephone is withheld from the person telephone column. No email deliverability, independent registry verification, ownership percentage or marketing consent is implied.

## Safety, missing values and limitations

Blank means unknown/not retained. IDs, postcodes and phone numbers are text. CSV formula-triggering values receive a leading apostrophe (including +49 phone-like values); remove this display escape only in trusted non-spreadsheet tooling if needed. JSONL retains the saved nested values after suppression. XLSX cells are literal strings, not formulas.

Suppression/removal policies apply: {json_text(capture.get('suppression'))}. This category-filtered, budget-limited saved run is not a census of Hannover or Germany. Read ATTRIBUTION.md before redistribution; preserve source-specific notices and applicable ODbL obligations.

Exact scope, geometry, profile taxonomy, pinned releases, counts, field availability and integrity checks are in metadata.json. The PDF provides a concise human-readable overview. Package file sizes and final ZIP are completed after PDF validation.
"""
    (folder / 'README.md').write_text(readme, encoding='utf-8')
    for path in sorted(folder.iterdir()):
        if path.is_file() and path.name != 'metadata.json':
            metadata['file_sizes_bytes'][path.name] = path.stat().st_size
    (folder / 'metadata.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path); parser.add_argument('package_folder', type=Path)
    args = parser.parse_args()
    capture = json.loads(args.capture.read_text(encoding='utf-8-sig'))
    metadata = assemble(capture, args.package_folder)
    print(json_text({'package_folder': str(args.package_folder), 'run_id': metadata['run']['id'], 'counts': metadata['counts'], 'xlsx_truncated_cells': metadata['xlsx_truncated_cells']}))


if __name__ == '__main__':
    main()
