"""Independently check a reporting package against its frozen read-only capture.

No application/database imports, network access, extraction or mutations. XLSX
is read using the standard library. Final PDF text checks use the already
installed pypdf package (run inside the existing backend image if necessary).
Usage: python scripts/validate-dataset-package.py capture.json package-folder
Use --pre-pdf while the renderer/final ZIP are still pending.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import sys
from urllib.parse import parse_qsl, urlsplit
import xml.etree.ElementTree as ET
import zipfile


NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main',
      'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
REQUIRED_FILES = {'dataset_overview.pdf', 'companyscout_dataset.xlsx', 'discovery_candidates.csv',
                  'source_records.jsonl', 'metadata.json', 'README.md', 'ATTRIBUTION.md'}
SOURCE_COLUMNS = {
    'Original business names by source': 'name',
    'Category names / basic category by source': 'basic_category',
    'Exact taxonomy by source': 'taxonomy', 'Source-provided websites': 'websites',
    'Source / adapter-projected addresses': 'addresses',
    'Coordinates by source (adapter-derived longitude, latitude)': 'coordinates',
    'Source-provided email': 'emails', 'Source-provided telephone': 'phones',
    'Source releases / extract dates': 'release', 'Source discovery dates': 'discovered',
    'Source notices and attribution': 'sources',
}
CANDIDATE_HEADERS = [
    'Candidate ID', 'Primary source-record ID', 'Discovery sources', 'Original source-record IDs',
    'Original business names by source', 'Category names / basic category by source', 'Exact taxonomy by source',
    'OSM category tags by source', 'Source-provided websites', 'Source / adapter-projected addresses',
    'Coordinates by source (adapter-derived longitude, latitude)', 'Source-provided email', 'Source-provided telephone',
    'Saved queue order (1 = first)', 'Discovery priority score (not qualification)', 'Discovery priority signals',
    'Priority algorithm version', 'Processing status (stored)', 'Processing reason', 'Original collection attempted flag',
    'Cached website facts reused', 'Retained page count', 'Crawl skip reason', 'Crawl errors', 'Linked company IDs',
    'Linked result snapshot IDs', 'Linked result outcomes', 'Linked assessment coverage', 'Source releases / extract dates',
    'Source discovery dates', 'Source notices and attribution', 'Retained source-record memberships',
]
COMPANY_HEADERS = [
    'Result snapshot ID', 'Company ID', 'Linked candidate IDs', 'Contributing source-record IDs', 'Trading name',
    'Legal name', 'Legal form', 'Website', 'Website-published address (not registry verified)', 'Saved office / source locations',
    'Published service areas', 'Business profiles', 'Business activities', 'Management (existing names, exact titles, entity types)',
    'General company email (explicit company association)', 'General company telephone (explicit company association)',
    'Qualification outcome (stored)', 'Qualification reasons (stored)', 'Assessment coverage (reporting label)',
    'Result rank (stored; not discovery priority)', 'Published register court', 'Published register type', 'Published register number',
    'Registry verification status (stored)', 'Impressum URLs', 'Evidence URLs', 'Evidence collection dates', 'Collected at',
    'Conflicts / unresolved claims', 'Source notices',
]
CONTACT_HEADERS = [
    'Result snapshot ID', 'Company ID', 'Existing contact row within result', 'Company legal / trading name',
    'Company qualification outcome', 'Person name (stored)', 'Position (stored exact title)', 'Positions (existing canonical list)',
    'Publicly attributed work email (existing canonical proof only)', 'Legacy published email (attribution unverified)',
    'Attribution classification (stored / legacy)', 'Published person telephone (attribution unverified for legacy)',
    'Telephone evidence URL (stored)', 'Person / role source URL (stored)', 'Position source URL (stored)',
    'Email evidence URL (stored)', 'Professional profile URL (stored)', 'Collection date (stored)', 'Existing attribution evidence',
    'Published context (stored)', 'Attribution conflicts (stored)', 'Export notes',
]
GENERIC = re.compile(r'^(?:info|kontakt|contact|office|hello|hallo|email|e-mail|mail|zentrale|service|support|sales|vertrieb|anfragen?|team|marketing|management|geschaeftsfuehrung|geschäftsführung|vorstand|ceo|cfo|cto|coo|cio|cmo|cso|finance|buchhaltung|accounting|admin|sekretariat|assistenz|poststelle|post|presse|press|projects?|projekt(?:e|anfragen?)?)(?:[._+\-]|@)', re.I)
FORBIDDEN_KEYS = {'password', 'password_hash', 'passwd', 'session_secret', 'csrf', 'authorization', 'api_key', 'apikey',
                  'access_token', 'refresh_token', 'database_url', 'connection_string', 'valkey_url', 'session_token'}
FORMULA_PREFIX = re.compile(r'^[\s\ufeff]*[=+\-@]')


def literal(value):
    if value is None or value == [] or value == {}: return ''
    if isinstance(value, (dict, list, tuple)): return json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)
    if isinstance(value, bool): return 'true' if value else 'false'
    return str(value)


def decoded(value, default=None):
    return json.loads(value) if value else default


def members(candidate):
    return candidate['data'].get('discovery_records') or [candidate['data']]


def ids(candidate):
    return set([candidate['source_id'], *candidate['data'].get('source_ids', []),
                *(r.get('source_id') or r.get('id') for r in members(candidate))])


def retained_values(candidate, field):
    return [{'source': r.get('source_adapter'), 'source_record_id': r.get('source_id') or r.get('id'), 'value': r[field]}
            for r in members(candidate) if r.get(field) not in (None, '', [], {})]


def read_xlsx(path):
    """Read literal cells and inspect XML security/layout without Excel automation."""
    tables = {}; cells = 0; hyperlinks = 0
    with zipfile.ZipFile(path) as book:
        if book.testzip(): raise ValueError('Workbook ZIP has a failed CRC.')
        if sum(i.file_size for i in book.infolist()) > 128 * 1024 * 1024: raise ValueError('Workbook exceeds validator resource limit.')
        if any('vbaproject' in name.casefold() or '/embeddings/' in name.casefold() for name in book.namelist()): raise ValueError('Unexpected active/embedded workbook content.')
        shared = []
        if 'xl/sharedStrings.xml' in book.namelist():
            shared = [''.join(t.itertext()) for t in ET.fromstring(book.read('xl/sharedStrings.xml')).findall('m:si', NS)]
        links = {r.attrib['Id']: r.attrib['Target'] for r in ET.fromstring(book.read('xl/_rels/workbook.xml.rels'))}
        for name in book.namelist():
            if not name.endswith('.rels'): continue
            for rel in ET.fromstring(book.read(name)):
                if rel.attrib.get('TargetMode') != 'External': continue
                target = rel.attrib.get('Target', ''); parsed = urlsplit(target)
                if parsed.scheme not in ('http', 'https', 'mailto', 'tel') or parsed.username or parsed.password:
                    raise ValueError('Unsafe external workbook relationship.')
                if parsed.scheme in ('http', 'https') and not parsed.hostname: raise ValueError('Invalid hyperlink hostname.')
                hyperlinks += 1
        workbook = ET.fromstring(book.read('xl/workbook.xml'))
        for sheet in workbook.findall('m:sheets/m:sheet', NS):
            if sheet.attrib.get('state', 'visible') != 'visible': raise ValueError('A reporting worksheet is hidden.')
            target = links[sheet.attrib['{' + NS['r'] + '}id']]
            target = target.lstrip('/') if target.startswith('/') else 'xl/' + target
            xml = ET.fromstring(book.read(target))
            if xml.findall('.//m:f', NS): raise ValueError('Workbook contains formula cells.')
            if xml.find('m:autoFilter', NS) is None: raise ValueError('Worksheet is missing filters.')
            pane = xml.find('m:sheetViews/m:sheetView/m:pane', NS)
            if pane is None or pane.attrib.get('state') != 'frozen' or pane.attrib.get('ySplit') != '1':
                raise ValueError('Worksheet is missing its frozen header row.')
            rows = []
            for row in xml.findall('m:sheetData/m:row', NS):
                if row.attrib.get('hidden') == '1': raise ValueError('A reporting row is hidden.')
                values = {}
                for cell in row.findall('m:c', NS):
                    ref = cell.attrib['r']; letters = re.match('[A-Z]+', ref).group(); col = 0
                    for ch in letters: col = col * 26 + ord(ch) - 64
                    value = cell.find('m:v', NS); inline = cell.find('m:is', NS); kind = cell.attrib.get('t')
                    if value is None and inline is None: text = ''
                    elif kind == 's': text = shared[int(value.text)]
                    elif kind == 'inlineStr': text = ''.join(inline.itertext())
                    elif kind == 'str': text = value.text or ''
                    else: raise ValueError('Non-text worksheet value; identifiers/phones must remain literal text.')
                    values[col - 1] = text; cells += 1
                rows.append([values.get(i, '') for i in range(max(values, default=-1) + 1)])
            headers = rows[0]
            if len(headers) != len(set(headers)): raise ValueError('Duplicate worksheet headers.')
            tables[sheet.attrib['name']] = (headers, [dict(zip(headers, row + [''] * (len(headers) - len(row)))) for row in rows[1:]])
    return tables, {'literal_cells': cells, 'formula_cells': 0, 'external_hyperlinks': hyperlinks}


def secrets(value, location='artifact'):
    if isinstance(value, dict):
        for key, child in value.items():
            if str(key).casefold() in FORBIDDEN_KEYS: raise ValueError('Credential-like field in ' + location)
            secrets(child, location)
    elif isinstance(value, list):
        for child in value: secrets(child, location)
    elif isinstance(value, str):
        if re.search(r'\b(?:postgresql|postgres|redis|rediss|valkey)://', value, re.I): raise ValueError('Connection URI in ' + location)
        for match in re.finditer(r'https?://[^\s<>"\\]+', value):
            try: parsed = urlsplit(match.group())
            except ValueError: raise ValueError('Malformed public URL in ' + location)
            if parsed.username or parsed.password: raise ValueError('Credentials in public URL in ' + location)
            if any(k.casefold() in ('access_token', 'api_key', 'apikey', 'token', 'auth', 'password', 'session', 'sessionid') for k, _ in parse_qsl(parsed.query)):
                raise ValueError('Credential-like URL parameter in ' + location)


def validate(capture, folder, pre_pdf=False, zip_path=None):
    candidates = capture['candidates']; snapshots = capture['snapshots']; run = capture['run']
    expected_candidates = {c['id']: c for c in candidates}; expected_snapshots = {s['id']: s for s in snapshots}
    assert len(expected_candidates) == len(candidates) and len(expected_snapshots) == len(snapshots), 'Capture IDs are not unique.'
    assert capture['integrity']['equal'] and capture['integrity']['before_sha256'] == capture['integrity']['after_sha256'], 'Capture integrity failed.'
    metadata = json.loads((folder / 'metadata.json').read_text(encoding='utf-8'))
    assert metadata['run']['id'] == run['id'] and metadata['run']['created'] == run['created'], 'Metadata refers to another run.'
    for key, value in metadata['run'].items(): assert value == run.get(key), 'Frozen run field changed: ' + key
    assert metadata['capture_integrity'] == capture['integrity'] and metadata['suppression'] == capture['suppression'], 'Capture/removal metadata differs.'
    for key, value in metadata['filters'].items(): assert value == run['config'][key], 'Filter was changed: ' + key
    for key, value in metadata['datasets'].items(): assert value == run['dataset'][key], 'Dataset release/scope changed: ' + key
    assert {'source', 'geography_mode', 'area_ids', 'geometry', 'profiles', 'legal_forms', 'max_candidates', 'max_websites', 'max_pages'} <= set(metadata['filters']), 'Required saved filters are missing.'
    assert {'release', 'collection_url', 'osm_extracts'} <= set(metadata['datasets']), 'Pinned releases are missing.'
    available_files = {p.name for p in folder.iterdir() if p.is_file()}
    assert (REQUIRED_FILES - ({'dataset_overview.pdf'} if pre_pdf else set())) <= available_files, 'Required deliverables are missing.'
    csv_bytes = (folder / 'discovery_candidates.csv').read_bytes()
    csv_text = csv_bytes.decode('utf-8-sig', errors='strict')
    reader = csv.DictReader(io.StringIO(csv_text, newline='')); assert reader.fieldnames == CANDIDATE_HEADERS, 'Unexpected CSV fields.'
    csv_rows = list(reader); csv_by_id = {}
    for row in csv_rows:
        assert None not in row and all(v is not None for v in row.values()), 'Ragged CSV record.'
        for value in row.values(): assert not FORMULA_PREFIX.match(value), 'Unsafe formula-triggering CSV cell.'
        row = {k: v[1:] if v.startswith("'") and FORMULA_PREFIX.match(v[1:]) else v for k, v in row.items()}
        assert row['Candidate ID'] not in csv_by_id, 'Duplicate CSV candidate.'
        csv_by_id[row['Candidate ID']] = row
    assert set(csv_by_id) == set(expected_candidates), 'CSV candidates were omitted or added.'
    tables, workbook_checks = read_xlsx(folder / 'companyscout_dataset.xlsx')
    assert tables['Discovery candidates'][0] == CANDIDATE_HEADERS
    assert tables['Enriched companies'][0] == COMPANY_HEADERS
    assert 'Metadata and field dictionary' in tables, 'Dictionary worksheet is missing.'
    xlsx_rows = tables['Discovery candidates'][1]; xlsx_by_id = {r['Candidate ID']: r for r in xlsx_rows}
    assert len(xlsx_by_id) == len(xlsx_rows) == len(csv_rows) and set(xlsx_by_id) == set(csv_by_id), 'XLSX candidate coverage differs.'
    assert not metadata.get('xlsx_truncated_cells'), 'XLSX has truncated values; review all affected records before acceptance.'
    for candidate_id, csv_row in csv_by_id.items(): assert csv_row == xlsx_by_id[candidate_id], 'CSV/XLSX candidate content differs: ' + candidate_id
    by_source_id = defaultdict(set)
    for snap in snapshots:
        for sid in snap['data'].get('candidate_ids') or []: by_source_id[sid].add(snap['id'])
    expected_links = {c['id']: set().union(*(by_source_id[sid] for sid in ids(c))) for c in candidates}
    reverse_links = defaultdict(set)
    for cid, links in expected_links.items():
        for sid in links: reverse_links[sid].add(cid)
    source_expected = {}; source_counts = Counter()
    for c in candidates:
        row = csv_by_id[c['id']]; data = c['data']; crawl = data.get('crawl_decision') or {}; priority = data.get('priority') or {}
        assert row['Primary source-record ID'] == c['source_id'] and set(decoded(row['Original source-record IDs'], [])) == ids(c)
        assert set(decoded(row['Discovery sources'], [])) == {r.get('source_adapter') or 'unknown' for r in members(c)}
        for column, field in SOURCE_COLUMNS.items(): assert decoded(row[column], []) == retained_values(c, field), 'Source origin/value mismatch: ' + column
        assert row['Processing status (stored)'] == c['status'] and row['Processing reason'] == data['processing_decision']
        for column, value in [('Saved queue order (1 = first)', data.get('queue_order')), ('Discovery priority score (not qualification)', priority.get('score')),
                              ('Priority algorithm version', priority.get('version')), ('Original collection attempted flag', crawl.get('attempted')),
                              ('Cached website facts reused', data.get('processing_decision') == 'cache_reused'), ('Retained page count', crawl.get('page_count')),
                              ('Crawl skip reason', crawl.get('skip_reason'))]:
            assert row[column] == literal(value), 'Saved candidate field changed: ' + column
        assert decoded(row['Crawl errors'], []) == (crawl.get('errors') or [])
        linked = expected_links[c['id']]
        assert set(decoded(row['Linked result snapshot IDs'], [])) == linked, 'Candidate/result links changed.'
        assert set(decoded(row['Linked company IDs'], [])) == {expected_snapshots[sid]['company_id'] for sid in linked}
        assert {x['snapshot_id']: x['outcome'] for x in decoded(row['Linked result outcomes'], [])} == {sid: expected_snapshots[sid]['outcome'] for sid in linked}
        assert int(row['Retained source-record memberships']) == len(members(c))
        for ordinal, record in enumerate(members(c), 1):
            source_expected[(c['id'], ordinal)] = record; source_counts[record.get('source_adapter') or 'unknown'] += 1
    source_rows = [json.loads(line) for line in (folder / 'source_records.jsonl').read_text(encoding='utf-8').splitlines() if line]
    observed_sources = {}; source_unique = set()
    for row in source_rows:
        key = (row['candidate_id'], row['source_record_ordinal']); assert key not in observed_sources, 'Duplicate source membership.'
        assert row['representation'] == 'retained_adapter_projection' and row['complete_original_source_record'] is False
        assert row['record'] == source_expected[key], 'Retained nested source projection was changed or invented.'
        assert row['candidate_primary_source_record_id'] == expected_candidates[key[0]]['source_id']
        record = row['record']; assert row['source_record_id'] == (record.get('source_id') or record.get('id'))
        assert row['source_adapter'] == record.get('source_adapter') and row['source_release'] == record.get('release')
        observed_sources[key] = record; source_unique.add((row['source_adapter'], str(row['source_record_id']), str(row['source_release'])))
    assert set(observed_sources) == set(source_expected), 'Source membership omitted or added.'
    company_rows = tables['Enriched companies'][1]; companies_by_id = {r['Result snapshot ID']: r for r in company_rows}
    assert len(companies_by_id) == len(company_rows) and set(companies_by_id) == set(expected_snapshots), 'Company snapshot scope changed.'
    mapping = {'Trading name': 'trading_name', 'Legal name': 'legal_name', 'Legal form': 'legal_form', 'Website': 'website',
               'Website-published address (not registry verified)': 'registered_address', 'Saved office / source locations': 'locations',
               'Published service areas': 'service_areas', 'Business profiles': 'profiles', 'Business activities': 'services',
               'Published register court': 'register_court', 'Published register type': 'register_type', 'Published register number': 'register_number',
               'Registry verification status (stored)': 'registration_status', 'Impressum URLs': 'legal_notice_urls',
               'Collected at': 'collected', 'Qualification reasons (stored)': 'reasons', 'Conflicts / unresolved claims': 'conflicts', 'Source notices': 'sources'}
    for sid, snap in expected_snapshots.items():
        row = companies_by_id[sid]; data = snap['data']
        assert row['Company ID'] == snap['company_id'] and row['Qualification outcome (stored)'] == snap['outcome']
        assert row['Result rank (stored; not discovery priority)'] == literal(snap.get('rank'))
        assert set(decoded(row['Linked candidate IDs'], [])) == reverse_links[sid]
        assert decoded(row['Contributing source-record IDs'], []) == (data.get('candidate_ids') or [])
        for header, key in mapping.items(): assert row[header] == literal(data.get(key)), 'Frozen website result changed: ' + header
        for kind, header in [('email', 'General company email (explicit company association)'), ('phone', 'General company telephone (explicit company association)')]:
            expected = [c['value'] for c in data.get('contacts') or [] if c.get('kind') == kind and c.get('association') == 'company' and c.get('value')]
            assert decoded(row[header], []) == expected, 'General contacts were substituted.'
        management = [{k: role.get(k) for k in ('name', 'title', 'entity_type')} for role in data.get('roles') or [] if isinstance(role, dict)]
        assert decoded(row['Management (existing names, exact titles, entity types)'], []) == management
        evidence = data.get('evidence') or []
        assert set(decoded(row['Evidence URLs'], [])) == {e['url'] for e in evidence if e.get('url')}
        assert set(decoded(row['Evidence collection dates'], [])) == {e['retrieved'] for e in evidence if e.get('retrieved')}
    stored_people = {}
    for snap in snapshots:
        assert not snap['data'].get('decision_makers'), 'This acceptance contract expects the selected historical cohort, with no canonical stored contacts.'
        for ordinal, role in enumerate((r for r in snap['data'].get('roles') or [] if isinstance(r, dict) and r.get('entity_type') == 'person'), 1):
            if role.get('name'): stored_people[(snap['id'], ordinal)] = role
    contact_rows = tables.get('Named contacts', ([], []))[1]
    assert tables.get('Named contacts', ([], []))[0] == CONTACT_HEADERS and len(contact_rows) == len(stored_people), 'Existing named-contact row count differs.'
    contacts_seen = set(); possible_emails = 0; generic_withheld = 0
    for row in contact_rows:
        key = (row['Result snapshot ID'], int(row['Existing contact row within result'])); assert key not in contacts_seen
        person = stored_people[key]; snap = expected_snapshots[key[0]]; contacts_seen.add(key)
        assert row['Company ID'] == snap['company_id'] and row['Company qualification outcome'] == snap['outcome']
        assert row['Company legal / trading name'] == literal(snap['data'].get('legal_name') or snap['data'].get('trading_name'))
        assert row['Person name (stored)'] == person['name'] and row['Position (stored exact title)'] == literal(person.get('title'))
        assert row['Positions (existing canonical list)'] == literal(person.get('titles'))
        assert not row['Publicly attributed work email (existing canonical proof only)'], 'Legacy contact was promoted to public attribution.'
        assert row['Attribution classification (stored / legacy)'] == 'legacy_attribution_not_reprocessed'
        assert 'not reprocessed' in row['Export notes'] and 'independently verified' in row['Export notes']
        email = person.get('email'); actual = row['Legacy published email (attribution unverified)']
        if email and GENERIC.match(email): assert not actual, 'Shared-purpose mailbox appears as personal email.'; generic_withheld += 1
        else: assert actual == literal(email), 'Legacy possible email was guessed, omitted or substituted.'
        possible_emails += bool(actual)
        assert not row['Published person telephone (attribution unverified for legacy)'], 'Historical cohort had no stored person telephones.'
        assert row['Collection date (stored)'] == literal(person.get('collected') or snap['data'].get('collected'))
        proofs = [e for e in snap['data'].get('evidence') or [] if e.get('field') == 'roles.email'
                  and email and str(e.get('value') or '').casefold() == str(email).casefold()
                  and person['name'].casefold() in str(e.get('context') or '').casefold()]
        assert row['Existing attribution evidence'] == literal(proofs or person.get('evidence')), 'Contact evidence was changed or invented.'
        assert row['Published context (stored)'] == literal(person.get('context'))
        assert row['Attribution conflicts (stored)'] == literal(person.get('conflicts') or person.get('attribution_conflicts'))
        assert row['Person / role source URL (stored)'] == literal(person.get('person_source_url') or person.get('source_url'))
        assert row['Email evidence URL (stored)'] == literal(person.get('email_source_url') or next((e.get('url') for e in proofs if e.get('url')), None))
        for header, field in [('Telephone evidence URL (stored)', 'phone_source_url'), ('Position source URL (stored)', 'position_source_url'), ('Professional profile URL (stored)', 'profile_url')]:
            assert row[header] == literal(person.get(field)), 'New contact fact was added.'
    assert contacts_seen == set(stored_people), 'Named-contact records were omitted.'
    expected_counts = {'discovery_candidates': len(candidates), 'enriched_companies': len(snapshots), 'named_contacts': len(stored_people),
                       'source_record_memberships': len(source_rows), 'unique_source_records_by_adapter_id_release': len(source_unique),
                       'source_record_memberships_by_adapter': dict(source_counts),
                       'candidate_processing_statuses': dict(Counter(c['status'] for c in candidates)),
                       'result_outcomes': dict(Counter(s['outcome'] for s in snapshots)), 'existing_canonical_named_contact_rows': 0,
                       'publicly_attributed_work_email_rows': 0, 'legacy_possible_individual_email_rows': possible_emails,
                       'candidates_linked_to_results': sum(bool(v) for v in expected_links.values()),
                       'results_without_candidate_link': sum(not reverse_links[s['id']] for s in snapshots),
                       'source_memberships_minus_candidates': len(source_rows) - len(candidates),
                       'merged_candidate_groups': sum(len(members(c)) > 1 for c in candidates),
                       'cached_candidates': sum(c['data'].get('processing_decision') == 'cache_reused' for c in candidates),
                       'new_website_attempts_recorded': sum(bool((c['data'].get('crawl_decision') or {}).get('attempted')) and c['data'].get('processing_decision') != 'cache_reused' for c in candidates),
                       'unprocessed_or_budget_deferred_candidates': sum(c['status'] in ('pending', 'deferred') or (c['status'] == 'done' and (c['data'].get('crawl_decision') or {}).get('skip_reason') == 'website_limit') for c in candidates)}
    for key, expected in expected_counts.items(): assert metadata['counts'][key] == expected, 'Metadata count mismatch: ' + key
    if run['id'] == '93c101c5-a347-454b-8315-375bb4e1a90b':
        assert (len(candidates), len(snapshots), len(source_rows), len(stored_people)) == (837, 669, 852, 216)
        assert dict(source_counts) == {'overture': 803, 'osm': 49} and len(source_unique) == 852
    availability = {a['field']: (a['present'], a['total']) for a in metadata['field_availability']}
    for label, source_field in [('Candidate source name', 'name'), ('Candidate website', 'websites'), ('Candidate address', 'addresses'),
                                ('Candidate coordinates', 'coordinates'), ('Candidate source email', 'emails'), ('Candidate source telephone', 'phones')]:
        expected = sum(any(bool(r.get(source_field)) for r in members(c)) for c in candidates)
        assert availability[label] == (expected, len(candidates)), 'Source field-availability count differs: ' + label
    for label, field in [('Result legal name', 'legal_name'), ('Result legal form', 'legal_form')]:
        assert availability[label] == (sum(bool(s['data'].get(field)) for s in snapshots), len(snapshots))
    for label, kind, rows in [('Result general email', 'email', snapshots), ('Result general telephone', 'phone', snapshots),
                               ('Qualified result general email', 'email', [s for s in snapshots if s['outcome'] == 'qualified']),
                               ('Qualified result general telephone', 'phone', [s for s in snapshots if s['outcome'] == 'qualified'])]:
        expected = sum(any(c.get('kind') == kind and c.get('association') == 'company' and c.get('value') for c in s['data'].get('contacts') or []) for s in rows)
        assert availability[label] == (expected, len(rows)), 'Website field-availability count differs: ' + label
    texts = {}
    for name in ['metadata.json', 'README.md', 'ATTRIBUTION.md', 'source_records.jsonl', 'discovery_candidates.csv']:
        texts[name] = (folder / name).read_text(encoding='utf-8-sig', errors='strict'); secrets(texts[name], name)
    secrets(metadata, 'metadata'); secrets(source_rows, 'source records'); secrets(csv_rows, 'candidate rows')
    for _, rows in tables.values(): secrets(rows, 'workbook')
    assert 'ODbL' in texts['ATTRIBUTION.md'] and 'OpenStreetMap' in texts['ATTRIBUTION.md'] and 'CDLA' in texts['ATTRIBUTION.md'] and 'Apache' in texts['ATTRIBUTION.md']
    assert 'complete original' in texts['README.md'].casefold() and 'unverified' in texts['README.md'].casefold()
    pdf_checks = {'status': 'pending'}; zip_checks = {'status': 'pending'}
    if not pre_pdf:
        from pypdf import PdfReader
        pdf = PdfReader(folder / 'dataset_overview.pdf'); pdf_text = '\n'.join(page.extract_text() or '' for page in pdf.pages)
        assert 2 <= len(pdf.pages) <= 3 and run['id'] in pdf_text, 'PDF scope/page count invalid.'
        for page in pdf.pages:
            for ref in page.get('/Annots', []):
                annotation = ref.get_object(); action = annotation.get('/A')
                if not action: continue
                assert action.get('/S') == '/URI', 'Unexpected active PDF link action.'
                parsed = urlsplit(str(action.get('/URI') or ''))
                assert parsed.scheme in ('http', 'https') and parsed.hostname and not parsed.username and not parsed.password, 'Unsafe PDF hyperlink.'
        for value in (len(candidates), len(source_rows), len(snapshots), len(stored_people), 69, 575, 25, 149):
            assert re.search(r'(?<!\d)' + str(value) + r'(?!\d)', pdf_text), 'PDF is missing an actual count.'
        assert 'PolePosition' in pdf_text and 'needs_review' in pdf_text and 'robots' in pdf_text.casefold(), 'PDF omits saved PolePosition outcome.'
        secrets(pdf_text, 'PDF'); pdf_checks = {'pages': len(pdf.pages), 'extracted_characters': len(pdf_text), 'counts_present': True, 'visual_inspection': 'Separate renderer/raster inspection required.'}
        if zip_path is None:
            choices = list(folder.glob('*.zip')) + ([folder.with_suffix('.zip')] if folder.with_suffix('.zip').exists() else [])
            assert len(choices) == 1, 'Provide exactly one final package ZIP or --zip.'
            zip_path = choices[0]
        with zipfile.ZipFile(zip_path) as bundle:
            assert bundle.testzip() is None, 'ZIP failed its CRC check.'
            names = bundle.namelist(); assert len(names) == len(set(names)), 'ZIP duplicate member names.'
            assert all(not PurePosixPath(name).is_absolute() and '..' not in PurePosixPath(name).parts for name in names), 'Unsafe ZIP paths.'
            assert set(names) == REQUIRED_FILES, 'ZIP must contain only the seven deliverables, not private captures/work files.'
            for name in names: assert bundle.read(name) == (folder / name).read_bytes(), 'ZIP does not match final deliverable: ' + name
            zip_checks = {'path': str(zip_path), 'members': len(names), 'crc': 'passed', 'content_matches_deliverables': True}
        sizes = metadata.get('file_sizes_bytes') or {}
        for name in REQUIRED_FILES - {'metadata.json'}:
            assert sizes.get(name) == (folder / name).stat().st_size, 'Final file-size manifest mismatch: ' + name
    return {'status': 'passed_pre_pdf' if pre_pdf else 'passed', 'run_id': run['id'], 'counts': expected_counts,
            'generic_person_emails_withheld': generic_withheld, 'workbook': workbook_checks, 'pdf': pdf_checks, 'zip': zip_checks,
            'capture_sha256': hashlib.sha256(json.dumps(capture, sort_keys=True, ensure_ascii=False).encode()).hexdigest(),
            'limitations': 'Stored legacy attribution remains unverified; no fresh extraction, registry or email-deliverability check. PDF visual inspection is separate.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path); parser.add_argument('package_folder', type=Path)
    parser.add_argument('--pre-pdf', action='store_true'); parser.add_argument('--zip', type=Path)
    args = parser.parse_args()
    try:
        capture = json.loads(args.capture.read_text(encoding='utf-8-sig'))
        result = validate(capture, args.package_folder, args.pre_pdf, args.zip)
    except (AssertionError, ValueError, KeyError, OSError, zipfile.BadZipFile, ImportError) as error:
        print(json.dumps({'status': 'failed', 'error': str(error) or type(error).__name__}), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2)); return 0


if __name__ == '__main__': sys.exit(main())
