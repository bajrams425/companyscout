"""Read-only parity check for expanded decision-makers and the real app XLSX.

Run in the backend environment with PYTHONPATH=/app. No network, database,
mailbox, workbook authoring or operational mutation is performed. Only the JSON
verification report is written. This checks retained-evidence consistency, not
independent registry accuracy or email deliverability.
"""
import argparse
from collections import Counter
from datetime import datetime
import hashlib
import json
import re
from pathlib import Path
import sys
from urllib.parse import urlsplit
import zipfile
from xml.etree import ElementTree as ET

for location in (Path(__file__).resolve().parent.parent / 'services' / 'backend', Path('/app')):
    if location.is_dir() and str(location) not in sys.path:
        sys.path.insert(0, str(location))

from app.benchmark import read_table
from app.decision_makers import decision_makers_for, category_for, OWNERS, person_key, valid_email
from app.email_suggestions import _affiliation, _kind, email_provenance, MANAGER_CATEGORIES, effective_role_person
from app.exporting import EXPORT_VERSION, ROLE_COLUMNS, LEGACY_ROLE_COLUMNS, LEGACY_PERSON_SOURCE_COLUMNS
from app.decision_roles import decorate_person, decision_maker_eligible, explicit_owner_title, normalized_role_claims, ROLE_RANKING_VERSION


NS = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
FLAGS = ('outbound_delivery_enabled', 'mailbox_access_enabled', 'automatic_delivery_enabled')
TOOL_ID = 'verify-decision-maker-export'
ROLE_FIELDS = ('role_category','normalized_role','normalized_roles','priority','business_profile_relevance',
               'is_decision_maker','is_relevant_decision_maker','role_ranking_version')


def collection(value, key='items'):
    if isinstance(value, list):
        return value
    if isinstance(value, dict) and isinstance(value.get(key), list):
        return value[key]
    raise ValueError(f'Expected a list or an explicit {key} list, got {type(value).__name__}')


def text(value):
    return '' if value is None else str(value).strip()


def number(value):
    if isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def iso(value):
    try:
        datetime.fromisoformat(text(value).replace('Z', '+00:00'))
        return bool(value)
    except ValueError:
        return False


def http(value):
    try:
        uri = urlsplit(text(value))
        return uri.scheme in ('http', 'https') and bool(uri.hostname) and not uri.username and not uri.password
    except ValueError:
        return False


def proof_url(proof):
    return proof.get('url') or proof.get('source_url') or proof.get('reference_url')


def proof_date(proof):
    return proof.get('retrieved') or proof.get('collected_at') or proof.get('collected') or proof.get('checked_at')


def key(contact):
    return text(contact.get('company_id')), text(contact.get('person_id'))


def role_scope(person):
    proofs, problem = _affiliation(person, person.get('company_id'), role_only=True)
    titles = [str(p.get('value', {}).get('title') or '') if p.get('field') == 'roles' else str(p.get('title') or '') for p in proofs]
    categories = {category_for(title) for title in titles}
    management = not problem and bool(categories & MANAGER_CATEGORIES)
    own=lambda title,role:any(claim['normalized_role']==role for claim in normalized_role_claims(title))
    return {'management': bool(management), 'explicit_owner': not problem and any(explicit_owner_title(title) for title in titles),
            'explicit_managing_director': not problem and any(own(title,'managing_director') and re.search(r'\b(?:Geschäftsführ\w*|Managing Directors?)\b', title, re.I) for title in titles),
            'explicit_ceo': not problem and any(own(title,'chief_executive') and re.search(r'\b(?:CEO|Chief Executive Officer)\b', title, re.I) for title in titles),
            'standalone_authorized_signatory': not problem and not management and 'authorized_signatory' in categories,
            'representative_only': not problem and not management and categories == {'company_representative'}}


def role_values(person):
    relevance=person.get('business_profile_relevance') or {}
    return [person.get('role_category'),person.get('normalized_role'),person.get('normalized_roles'),person.get('priority'),
            relevance.get('status'),relevance.get('score'),relevance.get('profiles'),relevance.get('reasons'),
            person.get('is_decision_maker'),person.get('is_relevant_decision_maker'),person.get('role_ranking_version')]


def role_counts(people):
    identified=[p for p in people if p.get('is_decision_maker') is True]
    return {'relevant_decision_makers':sum(p.get('is_relevant_decision_maker') is True for p in people),
            **{p:sum(who.get('priority')==p for who in identified) for p in ('P1','P2','P3')},
            **{'relevant_'+p:sum(who.get('priority')==p and who.get('is_relevant_decision_maker') is True for who in identified) for p in ('P1','P2','P3')}}


def literal_equal(cell,value):
    if value is None or value==[] or value=={}:return text(cell)==''
    if isinstance(value,bool):return text(cell)==('true' if value else 'false')
    if isinstance(value,(list,dict)):
        try:return json.loads(text(cell))==value
        except (ValueError,TypeError):return False
    return text(cell)==text(value)


def worksheet_xml(archive,name):
    root=ET.fromstring(archive.read('xl/workbook.xml'))
    sheet=next(s for s in root.find('s:sheets',NS) if s.attrib['name']==name)
    rel=sheet.attrib['{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id']
    target=next(r.attrib['Target'] for r in ET.fromstring(archive.read('xl/_rels/workbook.xml.rels')) if r.attrib['Id']==rel)
    return ET.fromstring(archive.read('xl/'+target.lstrip('/'))) if not target.startswith('/xl/') else ET.fromstring(archive.read(target.lstrip('/')))


def verify(folder, expected_count=60):
    failures, checks = [], Counter()

    def check(ok, code, context=None):
        checks[code] += 1
        if not ok:
            failures.append({'check': code, **({'context': context} if context is not None else {})})

    def load(name):
        return json.loads((folder / name).read_text(encoding='utf-8-sig'))

    selection = load('selection.json')
    frozen = load('frozen-data.json')
    current = load('cohort-current-data.json')
    observed = load('application-observed.json')
    recorded_details=collection(observed.get('contact_details'))
    role_checks={key(d.get('contact') or {}):(d.get('contact') or {}).get('role_check') for d in recorded_details}
    selected = collection(selection, 'selected')
    frozen_rows = collection(frozen, 'companies')
    cohort = collection(current, 'companies')
    selected_ids = [text(c.get('company_id')) for c in selected]
    check(len(selected_ids) == expected_count and len(set(selected_ids)) == expected_count, 'frozen_unique_company_count', len(selected_ids))
    selection_file_digest = hashlib.sha256((folder / 'selection.json').read_bytes()).hexdigest()
    digest = hashlib.sha256(json.dumps(selected, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    check(frozen.get('selection_sha256') == selection.get('selection_sha256') == digest, 'frozen_selection_hash', {'actual': digest, 'recorded': frozen.get('selection_sha256')})
    source_ids = {text(c.get('company_id')): c for c in frozen_rows}
    check(set(source_ids) == set(selected_ids), 'frozen_data_company_ids')
    check(len(cohort) == expected_count and {text(c.get('company_id')) for c in cohort} == set(selected_ids), 'current_cohort_company_ids')
    company_by_id = {text(c.get('company_id')): c for c in cohort}
    people = {}
    for record in cohort:
        cid = text(record.get('company_id')); original = source_ids.get(cid, {})
        for field in ('snapshot_id', 'source_run_id'):
            check(record.get(field) == original.get(field), 'source_identity_preserved', {'company_id': cid, 'field': field})
        check(record.get('outcome') in ('qualified', 'needs_review', 'excluded'), 'actual_outcome_present', cid)
        check(isinstance(record.get('data'), dict), 'actual_company_data_present', cid)
        check(bool(record.get('source_mode')), 'source_mode_recorded', cid)
        for person in decision_makers_for(record.get('data') or {}, cid):
            person_id = text(person.get('person_id')); person_key_id = (cid, person_id)
            review=role_checks.get(person_key_id)
            if isinstance(review,dict) and review:
                person=decorate_person(effective_role_person(person,review),record.get('data') or {})
            check(bool(person_id) and person_key_id not in people, 'canonical_unique_person_identity', list(person_key_id))
            people[person_key_id] = person

    workbook = folder / 'contacts.xlsx'
    raw = workbook.read_bytes(); sha = hashlib.sha256(raw).hexdigest()
    meta = observed.get('workbookmetadata') or {}
    check(meta.get('bytes') == len(raw), 'download_bytes_match', {'actual': len(raw), 'recorded': meta.get('bytes')})
    check(text(meta.get('sha256')).lower() == sha, 'download_sha256_match')
    check(meta.get('download_http_status') == 200, 'authenticated_download_http_200')
    check('spreadsheetml' in text(meta.get('download_content_type')), 'xlsx_download_content_type')
    check(zipfile.is_zipfile(workbook), 'actual_xlsx_zip')
    sheets, info = {}, {}
    required = ('Kontakte','Unternehmen','Prüfung erforderlich','Quellen','Laufdetails','Companies','Quality metrics',
                'Contacts','Sources','Run details','Licences and notices','Discovery candidates','Needs review')
    with zipfile.ZipFile(workbook) as archive:
        check(archive.testzip() is None, 'xlsx_archive_integrity')
        names = {node.attrib['name'] for node in ET.fromstring(archive.read('xl/workbook.xml')).find('s:sheets', NS)}
        check(set(required) <= names, 'required_worksheets', sorted(names))
        check(len(names)==13,'existing_thirteen_worksheets_preserved',len(names))
        for name in ('Kontakte','Contacts','Unternehmen','Companies'):
            sheet=worksheet_xml(archive,name)
            check(sheet.find('s:autoFilter',NS) is not None,'worksheet_filter_preserved',name)
            pane=sheet.find('s:sheetViews/s:sheetView/s:pane',NS)
            check(pane is not None and pane.attrib.get('ySplit')=='1','worksheet_frozen_header_preserved',name)
        styles=archive.read('xl/styles.xml')
        check(all(color in styles for color in (b'FF17365D',b'FFE2F0D9',b'FFFFF2CC')),'professional_existing_palette_preserved')
        for member in archive.namelist():
            if member.startswith('xl/worksheets/') and member.endswith('.xml'):
                check(not ET.fromstring(archive.read(member)).findall('.//s:f', NS), 'no_invented_excel_formulas', member)
    for name in required:
        sheets[name], info[name] = read_table(workbook, name)
    for name, email_column in (('Kontakte', 'E-Mail'), ('Contacts', 'Email')):
        columns = info[name]['columns']
        check(email_column in columns and 'Generate' in columns and columns.index('Generate') == columns.index(email_column) + 1,
              'generate_immediately_after_email', name)
    check({'Unternehmens-ID', 'Personen-ID', 'Person', 'Position', 'Managementkategorie', 'Quelle - E-Mail', 'Erfasst am'} <= set(info['Kontakte']['columns']), 'canonical_contact_headers')
    check(set(ROLE_COLUMNS)<=set(info['Kontakte']['columns']),'expanded_german_role_headers')
    check(set(LEGACY_ROLE_COLUMNS)<=set(info['Contacts']['columns']),'expanded_legacy_role_headers')
    check(set(LEGACY_PERSON_SOURCE_COLUMNS)<=set(info['Contacts']['columns']),'legacy_person_source_date_headers')
    qualified = {cid for cid, record in company_by_id.items() if record.get('outcome') == 'qualified'}
    for name, id_column in (('Companies', 'Company ID'), ('Unternehmen', 'Unternehmens-ID')):
        ids = [text(row.get(id_column)) for row in sheets[name]]
        check(set(ids) == qualified and len(ids) == len(qualified), 'qualified_only_company_worksheet', {'sheet': name, 'actual': len(ids), 'expected': len(qualified)})
    for row in sheets['Unternehmen']:
        record = company_by_id.get(text(row.get('Unternehmens-ID')), {})
        data = record.get('data') or {}
        check(row.get('Firma') == (data.get('legal_name') or data.get('trading_name')) and text(row.get('Rechtsform')) == text(data.get('legal_form')),
              'company_identity_is_actual_cohort_identity', row.get('Unternehmens-ID'))
        values=role_counts([p for (company,_),p in people.items() if company==text(row.get('Unternehmens-ID'))])
        for column,field in (('Relevante Entscheidungspersonen','relevant_decision_makers'),('P1-Kontakte','P1'),('P2-Kontakte','P2'),('P3-Kontakte','P3')):
            check(number(row.get(column))==values[field],'company_role_count_parity',{'company_id':row.get('Unternehmens-ID'),'column':column})
    for row in sheets['Companies']:
        cid = text(row.get('Company ID'))
        named = [p for (company, _), p in people.items() if company == cid]
        definitions = {'Management (actual titles)': 'management', 'Managing directors (explicit title)': 'explicit_managing_director',
                       'CEO (explicit title only)': 'explicit_ceo', 'Owner / shareholder entities': 'explicit_owner'}
        for column, scope in definitions.items():
            entries = json.loads(row.get(column) or '[]')
            expected = {p['name'] for p in named if role_scope(p)[scope]}
            if scope == 'explicit_owner':
                data = company_by_id[cid].get('data') or {}
                expected |= {r.get('name') for r in data.get('roles') or [] if isinstance(r, dict) and r.get('entity_type') == 'organisation'
                             and explicit_owner_title(text(r.get('title'))) and any(isinstance(e, dict) and e.get('field') == 'roles'
                             and isinstance(e.get('value'), dict) and e['value'].get('name') == r.get('name') and e['value'].get('title') == r.get('title')
                             and http(e.get('url')) and iso(e.get('retrieved')) for e in data.get('evidence') or [])}
            check({e.get('name') for e in entries} == expected, 'legacy_summary_uses_proven_role_scope', {'company_id': cid, 'column': column})
        values=role_counts(named)
        for column,field in (('Relevant decision-makers','relevant_decision_makers'),('P1 contacts','P1'),('P2 contacts','P2'),('P3 contacts','P3')):
            check(number(row.get(column))==values[field],'legacy_company_role_count_parity',{'company_id':cid,'column':column})
    expected_people = {k: p for k, p in people.items() if k[0] in qualified}
    actual_keys = [(text(r.get('Unternehmens-ID')), text(r.get('Personen-ID'))) for r in sheets['Kontakte']]
    check(set(actual_keys) == set(expected_people) and len(actual_keys) == len(expected_people), 'qualified_person_rows_match_canonical', {'actual': len(actual_keys), 'expected': len(expected_people)})

    contacts = collection(observed.get('contacts'))
    details = recorded_details
    details_by_id = {text(d.get('contact', {}).get('id')): d for d in details}
    contacts_by_key = {key(c): c for c in contacts}
    contact_scope = observed.get('contact_scope')
    check(contact_scope in ('all_selected_companies', 'qualified_companies_only'), 'explicit_operational_contact_scope', contact_scope)
    operational_expected = people if contact_scope == 'all_selected_companies' else expected_people
    check(set(contacts_by_key) == set(operational_expected) and len(contacts_by_key) == len(contacts), 'dashboard_person_identity_parity', {'actual': len(contacts), 'expected': len(operational_expected)})
    pattern_results = {text(p.get('contact_id')): p for p in collection(observed.get('patterns'))}
    check(isinstance(observed.get('include_review'), bool), 'explicit_workbook_review_scope')
    sources = sheets['Quellen']
    counts = Counter()
    legacy_counts=Counter()
    scopes = Counter()
    def json_object(value):
        try:
            parsed=json.loads(text(value))
            return parsed if isinstance(parsed,dict) else {}
        except (ValueError,TypeError):return {}
    def check_metadata(row,person,columns,where):
        for column,value in zip(columns,role_values(person)):
            check(literal_equal(row.get(column),value),'canonical_role_metadata_parity',{'where':where,'person':person.get('name'),'column':column,'actual':row.get(column),'expected':value})
    def check_generated(row,pid,person,email,where):
        check(decision_maker_eligible(person,company_by_id[pid[0]]['data']),
              'generated_target_is_relevant_proven_p1_p2_p3',{'where':where,'person':list(pid)})
        contact=contacts_by_key.get(pid,{})
        state=pattern_results.get(text(contact.get('id')),{})
        state=state.get('result') or state.get('pattern') or state
        preferred=state.get('preferred') or {}
        check(preferred.get('email')==email and preferred.get('origin')=='generated_pattern'
              and preferred.get('generate') is True and preferred.get('review_required') is True
              and preferred.get('sending_eligible') is False,'generated_row_matches_unverified_actual_api_result',{'where':where,'person':list(pid)})
        examples=preferred.get('evidence') or [];support=number(preferred.get('supporting_people_count'))
        check(bool(preferred.get('pattern')) and support is not None and support>=1
              and number(row.get('Recorded pattern support count'))==support,
              'generated_row_retains_pattern_support_count',{'where':where,'person':list(pid)})
        check(text(row.get('Email pattern'))==text(preferred.get('pattern')),
              'generated_row_retains_actual_pattern',{'where':where,'person':list(pid)})
        german=[r for r in sheets['Quellen'] if text(r.get('Unternehmens-ID'))==pid[0] and r.get('Person')==person['name']]
        english=[r for r in sheets['Sources'] if text(r.get('Company ID'))==pid[0] and json_object(r.get('Value')).get('target_person')==person['name']]
        check(any(r.get('Feld')=='generated_pattern.review' and json_object(r.get('Veröffentlichter Wert')).get('pattern')==preferred.get('pattern') for r in german),
              'german_generated_pattern_review_retained',{'where':where,'person':list(pid)})
        check(any(r.get('Field')=='generated_pattern.review' and (json_object(r.get('Value')).get('retained_pattern_value') or {}).get('pattern')==preferred.get('pattern') for r in english),
              'english_generated_pattern_review_retained',{'where':where,'person':list(pid)})
        distinct=set()
        for example in examples:
            example_person=people.get((pid[0],text(example.get('person_id'))))
            check(example_person is not None and example.get('name')==(example_person or {}).get('name'),
                  'generated_example_same_legal_company_person',{'where':where,'target':list(pid),'example':example.get('name')})
            if example_person:
                proof=email_provenance({'email':example.get('email'),'origin':'published','kind':'individual_business','evidence':example.get('evidence') or []},example_person)
                check(proof.get('generate') is False and http(example.get('source_url')) and iso(example.get('collected_at')),
                      'generated_example_has_dated_named_publication',{'where':where,'target':list(pid),'example':example.get('name')})
                distinct.add(text(example.get('person_id')))
            def example_value(value):
                return value.get('observed_person')==example.get('name') and text(value.get('observed_email')).casefold()==text(example.get('email')).casefold()
            check(any(r.get('Feld')=='generated_pattern.supporting_example' and example_value(json_object(r.get('Veröffentlichter Wert')))
                      and r.get('Quell-URL / Referenz')==example.get('source_url') and r.get('Abgerufen am')==example.get('collected_at') for r in german),
                  'full_named_pattern_example_in_german_sources',{'where':where,'target':list(pid),'example':example.get('name')})
            check(any(r.get('Field')=='generated_pattern.supporting_example' and example_value(json_object(r.get('Value')).get('retained_pattern_value') or {})
                      and r.get('Source URL / reference')==example.get('source_url') and r.get('Retrieved at')==example.get('collected_at') for r in english),
                  'full_named_pattern_example_in_english_sources',{'where':where,'target':list(pid),'example':example.get('name')})
            for proof in example.get('evidence') or []:
                if not isinstance(proof,dict):continue
                def original_proof(value):return value.get('observed_person')==example.get('name') and value.get('published_proof')==proof
                check(any(r.get('Feld')=='generated_pattern.supporting_example.evidence' and original_proof(json_object(r.get('Veröffentlichter Wert')))
                          and text(r.get('Quell-URL / Referenz'))==text(proof_url(proof)) and text(r.get('Abgerufen am'))==text(proof_date(proof)) for r in german),
                      'each_pattern_publication_proof_in_german_sources',{'where':where,'target':list(pid),'example':example.get('name')})
                check(any(r.get('Field')=='generated_pattern.supporting_example.evidence' and original_proof(json_object(r.get('Value')).get('retained_pattern_value') or {})
                          and text(r.get('Source URL / reference'))==text(proof_url(proof)) and text(r.get('Retrieved at'))==text(proof_date(proof)) for r in english),
                      'each_pattern_publication_proof_in_english_sources',{'where':where,'target':list(pid),'example':example.get('name')})
        check(support is not None and len(distinct)>=support,'pattern_support_count_has_distinct_named_people',{'where':where,'person':list(pid)})
    for pid, person in operational_expected.items():
        for scope, value in role_scope(person).items():
            if value:
                scopes[scope] += 1
        contact = contacts_by_key.get(pid)
        if not contact:
            continue
        check(contact.get('display_name') == person['name'], 'dashboard_exact_person_name', list(pid))
        titles = '; '.join(dict.fromkeys(t for t in person.get('titles') or [person.get('title')] if isinstance(t, str) and t))
        check(text(contact.get('position')) == titles, 'dashboard_exact_published_position', list(pid))
        for field in ROLE_FIELDS:
            check(contact.get(field)==person.get(field),'dashboard_current_canonical_role_metadata',{'person':list(pid),'field':field})
        role_proofs,_=_affiliation(person,person.get('company_id'),role_only=True)
        recorded_role_date=contact.get('role_collected')
        check(not recorded_role_date or any(proof_date(p)==recorded_role_date for p in role_proofs),
              'dashboard_role_date_is_actual_role_proof_date',list(pid))
        check(contact.get('eligibility', {}).get('eligible') is False, 'all_contacts_not_sending_eligible', list(pid))
        for field in ('sent_count', 'production_sent_count', 'test_sent_count', 'unknown_history_count'):
            check(number(contact.get(field)) == 0, 'sample_contact_history_zero', {'person': list(pid), 'field': field, 'value': contact.get(field)})
        check(text(contact.get('id')) in details_by_id, 'contact_details_recorded', list(pid))
        detail = details_by_id.get(text(contact.get('id')), {})
        if contact.get('published_individual') is True:
            named_publications = []
            for address in detail.get('addresses') or []:
                evidence = list((address.get('evidence') or {}).get('proofs') or [])
                evidence += (address.get('publication_provenance') or {}).get('evidence') or []
                proof = email_provenance({'email': address.get('email'), 'origin': address.get('origin'), 'kind': address.get('kind'), 'evidence': evidence}, person)
                if address.get('individual_association') is True and proof.get('generate') is False and proof.get('kind') == 'individual_business':
                    named_publications.append(proof)
            check(bool(named_publications), 'dashboard_published_flag_has_named_evidence', list(pid))

    for row in sheets['Kontakte']:
        pid = (text(row.get('Unternehmens-ID')), text(row.get('Personen-ID')))
        person = expected_people.get(pid)
        if person is None:
            continue
        email, generate = text(row.get('E-Mail')), text(row.get('Generate')).casefold()
        counts[generate or 'blank'] += 1
        check(row.get('Person') == person.get('name'), 'workbook_exact_person_name', list(pid))
        exact_titles = '; '.join(dict.fromkeys(t for t in person.get('titles') or [person.get('title')] if isinstance(t, str) and t))
        check(row.get('Position') == exact_titles and row.get('Managementkategorie') == person.get('category'), 'workbook_exact_published_role', list(pid))
        check_metadata(row,person,ROLE_COLUMNS,'Kontakte')
        check(text(row.get('Erfasst am'))==text(person.get('collected')),'person_date_never_falls_back_to_company_date',list(pid))
        check(text(row.get('Anrede')) == text(person.get('salutation')), 'no_inferred_salutation', list(pid))
        expected_phone = person.get('phone') if http(person.get('phone_source_url')) else None
        check(text(row.get('Telefon (Person)')) == text(expected_phone), 'personal_phone_is_canonical_not_switchboard', list(pid))
        check(not any(text(row.get(c)) for c in ('Adresse (Handelsregister)', 'PLZ (HR)', 'Ort (HR)')), 'no_invented_registry_verified_address', list(pid))
        check(generate in ('', 'true', 'false'), 'generate_literal_tristate', list(pid))
        if person.get('email_classification') == 'publicly_attributed_work_email' and person.get('email'):
            check(bool(email) and generate == 'false', 'canonical_publication_not_lost_in_export', list(pid))
        check(not email or valid_email(email) and _kind(email, 'individual_business') == 'individual_business', 'generic_never_individual_email', list(pid))
        check(number(row.get('Sent count')) == 0, 'workbook_send_count_zero', list(pid))
        contact = contacts_by_key.get(pid, {})
        check(number(row.get('Sent count'))==number(contact.get('sent_count')),'workbook_counter_matches_actual_contact',list(pid))
        check(text(row.get('Do not contact'))==('true' if contact.get('do_not_contact') else 'false'),
              'workbook_suppression_matches_actual_contact',list(pid))
        check(text(row.get('Reason'))==text(contact.get('reason')),'workbook_reason_matches_actual_contact',list(pid))
        detail = details_by_id.get(text(contact.get('id')), {})
        proof_rows = [p for p in sources if text(p.get('Unternehmens-ID')) == pid[0] and p.get('Person') == person.get('name')]
        extra = []
        for address in detail.get('addresses') or []:
            if text(address.get('email')).casefold() == email.casefold():
                extra.extend((address.get('evidence') or {}).get('proofs') or [])
                extra.extend((address.get('publication_provenance') or {}).get('evidence') or [])
        provenance = email_provenance({'email': email, 'origin': 'published', 'kind': 'individual_business', 'evidence': extra}, person)
        if generate == 'false':
            check(bool(email) and provenance.get('generate') is False and bool(provenance.get('evidence')), 'published_email_actual_named_proof', list(pid))
            source = text(row.get('Quelle - E-Mail'))
            matching = [p for p in provenance.get('evidence') or [] if proof_url(p) == source]
            check(http(source) and any(iso(proof_date(p)) for p in matching), 'published_source_and_collection_date', list(pid))
            check(any(p.get('Feld') in ('roles.email', 'operational.email_publication') and text(p.get('Veröffentlichter Wert')).casefold() == email.casefold()
                      and p.get('Quell-URL / Referenz') == source and iso(p.get('Abgerufen am')) for p in proof_rows), 'workbook_contains_published_person_proof', list(pid))
        elif generate == 'true':
            check(decision_maker_eligible(person,company_by_id[pid[0]]['data']), 'generated_target_has_proven_relevant_decision_role', list(pid))
            check(not text(row.get('Quelle - E-Mail')), 'generated_target_has_no_publication_url', list(pid))
            check(provenance.get('generate') is not False, 'generated_target_not_falsely_preferred_over_publication', list(pid))
            state = pattern_results.get(text(contact.get('id')), {})
            state = state.get('result') or state.get('pattern') or state
            preferred = state.get('preferred') or {}
            check(preferred.get('email') == email and preferred.get('origin') == 'generated_pattern' and preferred.get('generate') is True
                  and preferred.get('review_required') is True and preferred.get('sending_eligible') is False, 'generated_matches_actual_api_pattern', list(pid))
            support = number(preferred.get('supporting_people_count'))
            examples = preferred.get('evidence') or []
            check(bool(preferred.get('pattern')) and support is not None and support >= 1
                  and number(row.get('Recorded pattern support count')) == support, 'generated_recorded_pattern_and_count', list(pid))
            named_support = set()
            for example in examples:
                example_person = people.get((pid[0], text(example.get('person_id'))))
                check(example_person is not None and example.get('name') == (example_person or {}).get('name'), 'pattern_example_actual_company_person', list(pid))
                if example_person:
                    proof = email_provenance({'email': example.get('email'), 'origin': 'published', 'kind': 'individual_business', 'evidence': example.get('evidence') or []}, example_person)
                    check(proof.get('generate') is False and http(example.get('source_url')) and iso(example.get('collected_at')), 'pattern_example_named_publication', list(pid))
                    named_support.add(text(example.get('person_id')))
            check(support is not None and len(named_support) >= support, 'pattern_support_distinct_people', list(pid))
            check(any(text(p.get('Feld')).startswith('generated_pattern.supporting_example') and http(p.get('Quell-URL / Referenz')) and iso(p.get('Abgerufen am')) for p in proof_rows), 'generated_support_exported_with_dates', list(pid))
            check_generated(row,pid,person,email,'Kontakte')
        else:
            check(not text(row.get('Quelle - E-Mail')), 'unknown_has_no_publication_claim', list(pid))
            if email:
                check(any(text(a.get('email')).casefold() == email.casefold() for a in detail.get('addresses') or []), 'unknown_email_is_recorded_not_invented', list(pid))

    included_companies = set(qualified)
    if observed.get('include_review') is True:
        included_companies |= {cid for cid, c in company_by_id.items() if c.get('outcome') == 'needs_review'}
    expected_legacy = {(cid, person_key(p['name'])) for (cid, _), p in people.items() if cid in included_companies}
    actual_legacy = [(text(r.get('Company ID')), person_key(text(r.get('Entity / name')))) for r in sheets['Contacts'] if r.get('Entity type') == 'person']
    check(set(actual_legacy) == expected_legacy and len(actual_legacy) == len(expected_legacy), 'legacy_contacts_person_parity')
    person_by_legacy={(cid,person_key(p['name'])):(pid,p) for (cid,pid),p in people.items()}
    for row in sheets['Contacts']:
        if row.get('Entity type')=='person':
            cid=text(row.get('Company ID'));name_key=person_key(text(row.get('Entity / name')))
            pair=person_by_legacy.get((cid,name_key))
            if pair is None:continue
            person_id,person=pair;pid=(cid,person_id)
            check(row.get('Entity / name')==person['name'],'legacy_exact_person_name',list(pid))
            titles='; '.join(dict.fromkeys(t for t in person.get('titles') or [person.get('title')] if isinstance(t,str) and t))
            check(row.get('Actual role / association')==titles,'legacy_exact_published_position',list(pid))
            check_metadata(row,person,LEGACY_ROLE_COLUMNS,'Contacts')
            check(text(row.get('Person source URL'))==text(person.get('person_source_url')),'legacy_actual_person_source_url',list(pid))
            check(text(row.get('Position source URL'))==text(person.get('position_source_url')),'legacy_actual_position_source_url',list(pid))
            check(text(row.get('Person collected at'))==text(person.get('collected')),'legacy_original_person_collection_date',list(pid))
            contact=contacts_by_key.get(pid,{})
            check(number(row.get('Sent count'))==number(contact.get('sent_count')),'legacy_counter_preserved',list(pid))
            check(text(row.get('Do not contact'))==('true' if contact.get('do_not_contact') else 'false'),'legacy_suppression_preserved',list(pid))
            check(text(row.get('Reason'))==text(contact.get('reason')),'legacy_reason_preserved',list(pid))
            email=text(row.get('Email'));generate=text(row.get('Generate')).casefold();legacy_counts[generate or 'blank']+=1
            check(generate in ('','true','false'),'legacy_generate_tristate',list(pid))
            check(not email or valid_email(email) and _kind(email,'individual_business')=='individual_business','legacy_generic_never_individual_email',list(pid))
            detail=details_by_id.get(text(contact.get('id')),{})
            extra=[]
            for address in detail.get('addresses') or []:
                if text(address.get('email')).casefold()==email.casefold():
                    extra.extend((address.get('evidence') or {}).get('proofs') or [])
                    extra.extend((address.get('publication_provenance') or {}).get('evidence') or [])
            provenance=email_provenance({'email':email,'origin':'published','kind':'individual_business','evidence':extra},person)
            source=text(row.get('Individual email source URL'))
            if generate=='false':
                check(bool(email) and provenance.get('generate') is False and bool(provenance.get('evidence')),'legacy_published_email_named_proof',list(pid))
                check(http(source) and any(proof_url(p)==source and iso(proof_date(p)) for p in provenance.get('evidence') or []),
                      'legacy_published_email_actual_url_date',list(pid))
            elif generate=='true':
                check(not source,'legacy_generated_target_has_no_publication_url',list(pid))
                check(provenance.get('generate') is not False,'legacy_generation_never_replaces_publication',list(pid))
                check_generated(row,pid,person,email,'Contacts')
            else:
                check(not source,'legacy_unknown_has_no_publication_url',list(pid))
                if email:check(any(text(a.get('email')).casefold()==email.casefold() for a in detail.get('addresses') or []),'legacy_unknown_is_recorded_not_invented',list(pid))
        if row.get('Entity type') == 'organisation':
            data = (company_by_id.get(text(row.get('Company ID'))) or {}).get('data') or {}
            check(any(r.get('entity_type') == 'organisation' and r.get('name') == row.get('Entity / name') and text(r.get('title')) == text(row.get('Actual role / association'))
                      for r in data.get('roles') or [] if isinstance(r, dict)), 'organisation_relationship_is_published_not_inferred', row.get('Company ID'))
            check(not text(row.get('Email')) and not text(row.get('Generate')), 'organisation_not_personal_email', row.get('Company ID'))
        if row.get('Entity type')!='person':
            check(all(not text(row.get(column)) for column in (*LEGACY_ROLE_COLUMNS,*LEGACY_PERSON_SOURCE_COLUMNS)),
                  'nonperson_rows_have_no_person_role_or_publication_metadata',row.get('Company ID'))
    dashboard = observed.get('dashboard') or {}; metrics = dashboard.get('metrics') or {}
    linked = {pid[0] for pid in operational_expected}
    public_companies = {key(c)[0] for c in contacts if c.get('published_individual') is True}
    management_companies = {pid[0] for pid, p in operational_expected.items() if role_scope(p)['management']}
    expected_metrics = {'research_companies': len(cohort), 'total_contacts': len(operational_expected), 'recorded_contact_companies': len(linked),
                        'companies_with_identified_executives': len(management_companies),
                        'published_individual_emails': sum(c.get('published_individual') is True for c in contacts),
                        'generated_email_suggestions': sum(c.get('generated_suggestion') is True for c in contacts),
                        'companies_without_suitable_individual_emails': len(linked - public_companies)}
    identified={pid:p for pid,p in operational_expected.items() if p.get('is_decision_maker') is True}
    relevant={pid:p for pid,p in operational_expected.items() if p.get('is_relevant_decision_maker') is True}
    expected_metrics.update({'companies_with_relevant_decision_makers':len({pid[0] for pid in relevant}),
       'identified_decision_makers':len(identified),'relevant_decision_makers':len(relevant),
       **{'decision_makers_'+priority.lower():sum(p.get('priority')==priority for p in identified.values()) for priority in ('P1','P2','P3')},
       **{'relevant_decision_makers_'+priority.lower():sum(p.get('priority')==priority for p in relevant.values()) for priority in ('P1','P2','P3')},
       'decision_makers_with_published_individual_email':sum(contacts_by_key[pid].get('published_individual') is True for pid in relevant if pid in contacts_by_key),
       'decision_makers_with_generated_suggestions':sum(contacts_by_key[pid].get('generated_suggestion') is True for pid in relevant if pid in contacts_by_key),
       'decision_makers_without_individual_email':sum(contacts_by_key[pid].get('missing_individual_email') is True for pid in relevant if pid in contacts_by_key)})
    for field, value in expected_metrics.items():
        check(number(metrics.get(field)) == value, 'dashboard_metric_parity', {'field': field, 'actual': metrics.get(field), 'expected': value})
    view_counts=dashboard.get('view_counts') or {}
    basic_views={'all':len(contacts),'published':sum(c.get('published_individual') is True for c in contacts),
                 'generated':sum(c.get('generated_suggestion') is True for c in contacts),
                 'missing':sum(c.get('missing_individual_email') is True for c in contacts)}
    for name,value in basic_views.items():check(number(view_counts.get(name))==value,'dashboard_email_view_count_parity',{'view':name,'expected':value})
    for label in ('controls_before', 'controls_after'):
        state = observed.get(label) or {}
        check(number((state.get('counts') or {}).get('accepted')) == 0, 'no_accepted_messages', label)
        for field in FLAGS:
            check(state.get(field) is False, 'trusted_delivery_lock_off', {'state': label, 'field': field})
        check(state.get('paused') is True and state.get('emergency_stop') is True, 'paused_and_emergency_stop', label)
        check(state.get('mailbox_disconnected') is True and state.get('prospect_sending_enabled') is False, 'mailbox_disconnected_prospects_disabled', label)
    safety = dashboard.get('safety') or {}
    for field in FLAGS:
        check(safety.get(field) is False, 'dashboard_delivery_lock_off', field)
    check(safety.get('paused') is True and safety.get('emergency_stop') is True, 'dashboard_safety_paused_stopped')
    check(safety.get('manual_sending_enabled') is False and safety.get('mailbox_disconnected') is True, 'dashboard_manual_sending_disabled')
    for result in details:
        check(not any(e.get('kind') in ('message_accepted', 'accepted', 'provider_accepted', 'human_reply') for e in result.get('history') or []), 'no_new_accepted_or_reply_events', result.get('contact', {}).get('id'))
    run_rows = {r['Setting']: r.get('Value') for r in sheets['Run details']}
    check(run_rows.get('Run ID') == observed.get('run_id'), 'real_workbook_run_identity')
    manifest = json.loads(run_rows.get('Manifest') or '{}')
    check(manifest.get('export_version') == EXPORT_VERSION, 'current_exporter_version', {'actual': manifest.get('export_version'), 'expected': EXPORT_VERSION})
    check(manifest.get('role_ranking_version')==ROLE_RANKING_VERSION,'current_role_ranking_version')
    qualified_role_counts=role_counts(list(expected_people.values()))
    check(json.loads(run_rows.get('Decision-maker role counts') or '{}')==qualified_role_counts,'workbook_role_summary_count_parity')
    check(number(run_rows.get('Companies with relevant decision-makers'))==len({pid[0] for pid,p in expected_people.items() if p.get('is_relevant_decision_maker') is True}),
          'workbook_relevant_company_count_parity')
    return {'verification_tool':TOOL_ID,'status': 'PASS' if not failures else 'FAIL', 'checks_executed': sum(checks.values()), 'check_counts': dict(checks),
            'failures': failures, 'selection_sha256': digest, 'selection_file_sha256': selection_file_digest, 'workbook_sha256': sha, 'workbook_bytes': len(raw),
            'companies': len(cohort), 'actual_outcomes': dict(Counter(c.get('outcome') for c in cohort)),
            'source_modes': dict(Counter(c.get('source_mode') for c in cohort)), 'canonical_named_people': len(people),
            'qualified_workbook_people': len(actual_keys), 'generate_counts': dict(counts),'legacy_person_generate_counts':dict(legacy_counts),
            'role_scope_counts': dict(scopes),'qualified_role_counts':qualified_role_counts,
            'dashboard_expected_metrics': expected_metrics,
            'limitation': 'Read-only consistency verification of actual retained source evidence, application responses and downloaded XLSX; not independent registry, employment, ownership or mailbox-deliverability verification.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit-dir', type=Path, default=Path('/audit'))
    parser.add_argument('--output', type=Path)
    parser.add_argument('--expected-companies', type=int, default=60)
    args = parser.parse_args()
    if args.output:
        protected = {args.audit_dir.resolve() / name for name in ('selection.json', 'frozen-data.json', 'cohort-current-data.json', 'application-observed.json', 'contacts.xlsx')}
        if args.output.suffix.casefold() != '.json' or args.output.resolve() in protected:
            parser.error('--output must be a JSON report path distinct from every input artifact')
        if args.output.exists():
            try:old=json.loads(args.output.read_text(encoding='utf-8-sig'))
            except (ValueError,OSError):old={}
            if not isinstance(old,dict) or old.get('verification_tool')!=TOOL_ID:
                parser.error('--output may overwrite only a prior report from this verifier, never another existing audit artifact')
    try:
        report = verify(args.audit_dir, args.expected_companies)
    except Exception as exc:
        report = {'verification_tool':TOOL_ID,'status': 'FAIL', 'input_or_verifier_error': f'{type(exc).__name__}: {exc}',
                  'limitation': 'Required artifacts could not be verified; no acceptance claim is made.'}
    encoded = json.dumps(report, ensure_ascii=False, indent=2, default=str)
    if args.output:
        args.output.write_text(encoded + '\n', encoding='utf-8')
    print(encoded)
    return 0 if report['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
