"""Fictional evidence keeps the read-only dashboard and actual XLSX coherent."""
import copy
from datetime import datetime, timezone
from types import SimpleNamespace as NS

import pytest

from app import email_dashboard as dashboard, outreach, privacy
from app.benchmark import read_table
from app.email_suggestions import _affiliation, suggest_email_patterns
from .test_email_dashboard import contact, address, rows
from .test_email_suggestions import person as named_person
from .test_executive_export import renderer, person, data


def projected(monkeypatch, who, addresses, people=None, frozen=None):
    people = people or [who]
    built, _ = rows(people, addresses)
    legacy = {**outreach.address_dto(addresses[0]), 'sent_count': 3,
              'do_not_contact': False, 'reason': 'OFFLINE retained metadata',
              'last_sent_at': datetime(2026, 11, 19, tzinfo=timezone.utc)}
    monkeypatch.setattr(outreach, 'contact_dto', lambda db, value: copy.deepcopy(legacy))
    monkeypatch.setattr(privacy, 'suppressed', lambda db: set())
    selected_person = {**(frozen or who.data['person']), 'person_id': who.person_id}
    state = outreach.export_address_state(NS(scalar=lambda query: who), who.company_id,
                                         selected_person, (frozen or {}).get('email'),
                                         dashboard_rows={r['id']: r for r in built})
    return state, next(r for r in built if r['id'] == who.id)


def rendered(renderer, frozen, state):
    return renderer([{'company_id': 'company-a', 'outcome': 'qualified', 'data': data([frozen])}],
                    outreach_states={('company-a', frozen.get('person_id') or frozen['name'].casefold()): state})


def test_url_only_legacy_publication_is_unknown_in_dashboard_and_actual_workbook(monkeypatch, renderer):
    who = contact(); a = address(who)
    who.data['person']['evidence'] = [p for p in who.data['person']['evidence'] if p['field'] == 'roles']
    a.data['proofs'] = []
    state, row = projected(monkeypatch, who, [a])
    assert not dashboard.in_view(row, 'published') and dashboard.in_view(row, 'missing')
    assert state['generate'] is None and state['origin'] == 'unknown' and state['email_source_url'] is None
    path = rendered(renderer, person('Ada Beispiel'), state)
    result = read_table(path, 'Kontakte')[0][0]
    assert result['Generate'] == '' and result['Email origin'] == 'unknown'
    assert result['Quelle - E-Mail'] == '' and result['Quellenstatus'] == 'Adressherkunft unbekannt'
    assert 'Veröffentlichte Quellen' not in result['Quellenstatus']


def test_current_shared_mailbox_conflict_cannot_be_hidden_by_frozen_publication(monkeypatch, renderer):
    who = contact(); other = contact('Bert Muster', email='ada@company.example')
    emails = [address(who), address(other)]
    frozen = person('Ada Beispiel', emails[0].email)
    state, row = projected(monkeypatch, who, emails, [who, other], frozen)
    assert not dashboard.in_view(row, 'published')
    assert state['publication_conflicted'] and state['email'] is None and state['generate'] is None
    path = rendered(renderer, frozen, state)
    result = read_table(path, 'Kontakte')[0][0]
    assert result['E-Mail'] == result['Generate'] == result['Quelle - E-Mail'] == ''
    assert result['E-Mail verification classification'] == 'needs_verification'
    assert emails[0].email in str(read_table(path, 'Prüfung erforderlich')[0])


@pytest.mark.parametrize('alternate_keys', [False, True])
def test_later_real_person_publication_is_classified_and_exported_with_its_own_proof(monkeypatch, renderer, alternate_keys):
    who = contact(); a = address(who)
    if alternate_keys:
        for proof in [*who.data['person']['evidence'], *a.data['proofs']]:
            if proof['field'] == 'roles.email':
                proof['reference_url'] = proof.pop('url'); proof['checked_at'] = proof.pop('retrieved')
    state, _ = projected(monkeypatch, who, [a])
    path = rendered(renderer, person('Ada Beispiel'), state)
    result = read_table(path, 'Kontakte')[0][0]
    assert result['E-Mail'] == a.email and result['Generate'] == 'false'
    assert result['E-Mail verification classification'] == 'publicly_attributed_work_email'
    assert result['Quelle - E-Mail'] == 'https://company.example/team'
    proofs = read_table(path, 'Quellen')[0]
    own = next(p for p in proofs if p['Feld'] == 'operational.email_publication')
    assert own['Quell-URL / Referenz'] == 'https://company.example/team'
    assert '2026-11-19T10:00:00+00:00' in str(own)
    assert any(p['Field'] == 'operational.email_publication' for p in read_table(path, 'Sources')[0])


def test_general_operational_mailbox_does_not_displace_frozen_proven_person_email(monkeypatch, renderer):
    who = contact(email=None); a = address(who, 'info@company.example', kind='general_company')
    frozen = person('Ada Beispiel', 'ada@fixture.example.org')
    state, _ = projected(monkeypatch, who, [a], frozen=frozen)
    result = read_table(rendered(renderer, frozen, state), 'Kontakte')[0][0]
    assert result['E-Mail'] == frozen['email'] and result['Generate'] == 'false'
    assert result['Quelle - E-Mail'] == frozen['email_source_url']


def test_shared_secondary_does_not_erase_a_separate_proven_individual_address(monkeypatch, renderer):
    who = contact(); other = contact('Bert Muster', email='shared@company.example')
    proof = copy.deepcopy(who.data['person']['evidence'][-1])
    proof.update(value='shared@company.example', context='Ada Beispiel CEO shared@company.example')
    who.data['person']['evidence'].append(proof)
    emails = [address(who), address(who, 'shared@company.example'), address(other, 'shared@company.example')]
    state, row = projected(monkeypatch, who, emails, [who, other])
    assert dashboard.in_view(row, 'published')
    assert not state['publication_conflicted'] and state['email'] == 'ada@company.example'
    result = read_table(rendered(renderer, person('Ada Beispiel'), state), 'Kontakte')[0][0]
    assert result['E-Mail'] == 'ada@company.example' and result['Generate'] == 'false'


def test_email_conflict_does_not_erase_independently_proven_executive_but_generation_stays_strict():
    who = contact()
    who.data['person']['conflicts'] = [{'field': 'email', 'context': 'Shared mailbox requires review'}]
    result, _ = rows([who], [address(who)])
    assert result[0]['_identified_executive'] is True
    assert not dashboard.in_view(result[0], 'published')
    assert _affiliation(who.data['person'], who.company_id, manager=True)[1] == 'conflicting_person_or_company_evidence'
    assert suggest_email_patterns(who.data['person'], [], company_id=who.company_id)['preferred'] is None


@pytest.mark.parametrize('field', ['company_relationship', 'person_identity', 'legal_identity', 'company_identity'])
def test_role_only_affiliation_never_ignores_identity_conflicts(field):
    who = contact(); who.data['person']['conflicts'] = [{'field': field, 'context': 'Unresolved identity'}]
    assert rows([who])[0][0]['_identified_executive'] is False


def test_unstructured_attribution_conflict_is_never_silently_ignored():
    who = contact(); who.data['person']['conflicts'] = ['Unresolved attribution']
    assert rows([who])[0][0]['_identified_executive'] is False
    assert _affiliation(who.data['person'], who.company_id, manager=True)[1] == 'conflicting_person_or_company_evidence'


@pytest.mark.parametrize('qualifier', ['ehemals', 'früher', 'frueher', 'ehemaliger', 'former', 'formerly'])
def test_clean_stored_title_cannot_override_an_explicit_former_role_context(qualifier):
    target = named_person('Ada Beispiel', 'CEO')
    target['evidence'][0]['context'] = f'Ada Beispiel — {qualifier} CEO'
    assert _affiliation(target, target['company_id'], manager=True)[1] == 'former_role'
    assert _affiliation(target, target['company_id'], manager=True, role_only=True)[1] == 'former_role'
    assert suggest_email_patterns(target, [], company_id=target['company_id'])['preferred'] is None


def test_company_history_or_another_sentence_does_not_mark_a_current_director_former():
    target = named_person('Ada Beispiel', 'CEO')
    for context in ['Die Firma hieß früher Beispiel GmbH. Ada Beispiel CEO',
                    'Ada Beispiel CEO. Former CEO Bert Muster', 'Ada Beispiel CEO; früher Beispiel GmbH']:
        target['evidence'][0]['context'] = context
        assert _affiliation(target, target['company_id'], manager=True)[1] is None


def test_academic_prefix_period_does_not_hide_a_former_role_qualifier():
    target = named_person('Dr. Ada Beispiel', 'CEO')
    target['evidence'][0]['context'] = 'Former CEO Dr. Ada Beispiel'
    assert _affiliation(target, target['company_id'], manager=True)[1] == 'former_role'


def test_company_representative_is_not_counted_as_an_executive():
    who = contact(); who.data['person'] = named_person('Ada Beispiel', 'Vertreten durch')
    assert rows([who])[0][0]['_identified_executive'] is False


def test_legacy_pdf_window_never_proves_an_email_or_pattern_but_independent_html_can():
    from app.email_suggestions import email_provenance
    manager = named_person('Ada Beispiel', 'CEO', 'ada@company.example')
    proof = manager['evidence'][-1]
    proof['method'] = 'PDF text: bounded named leadership and company passage'
    address_data = {'email': manager['email'], 'origin': 'published', 'kind': 'individual_business'}
    assert email_provenance(address_data, manager)['generate'] is None
    own = copy.deepcopy(proof); own['method'] = 'Bounded HTML named contact'; own['url'] = 'https://company.example/team'
    manager['evidence'].append(own)
    assert email_provenance(address_data, manager)['generate'] is False
    manager['evidence'].pop()
    proof.update(document_type='pdf', attribution_scope='single_published_pdf_record', method='PDF text: exact named record with local company identity')
    assert email_provenance(address_data, manager)['generate'] is False


def test_legacy_company_summaries_use_proven_roles_without_promoting_representatives_or_signatories(tmp_path):
    from app.exporting import workbook
    import json
    d = data(); source = 'https://fixture.example.org/team/'
    def add(name, title, typ='person', supported=True, conflict=None):
        role = {'name': name, 'title': title, 'entity_type': typ, 'source_url': source,
                'collected': '2026-11-20T10:00:00+00:00'}
        if conflict:
            role['attribution_conflicts'] = [conflict]
        d['roles'].append(role)
        if supported:
            d['evidence'].append({'field': 'roles', 'value': copy.deepcopy(role), 'url': source,
                                  'retrieved': role['collected'], 'context': name + ' ' + title, 'method': 'OFFLINE exact published role'})
    add('Rena Beispiel', 'Vertreten durch')
    add('Mara Muster', 'Geschäftsführerin', conflict={'field': 'email', 'context': 'Shared mailbox, role separately established'})
    add('Clara Adler', 'CEO')
    add('Petra Adler', 'Prokuristin')
    add('Olaf Eigentum', 'Inhaber')
    add('Otto Quelle', 'Geschäftsführer', supported=False)
    add('Test Holding GmbH', 'Gesellschafter', 'organisation')
    add('Unproven Holding GmbH', 'Gesellschafter', 'organisation', supported=False)
    run = NS(id='OFFLINE role summary', status='completed', config={'include_review': True}, dataset={}, counters={}, warnings=[],
             created=datetime(2026, 11, 20, tzinfo=timezone.utc), finished=None)
    path = tmp_path / 'role-summary.xlsx'
    workbook(path, run, [{'company_id': 'company-a', 'outcome': 'qualified', 'data': d}], {})
    company = read_table(path, 'Companies')[0][0]
    names = lambda column: {r['name'] for r in json.loads(company[column] or '[]')}
    assert names('Management (actual titles)') == {'Mara Muster', 'Clara Adler'}
    assert names('Managing directors (explicit title)') == {'Mara Muster'}
    assert names('CEO (explicit title only)') == {'Clara Adler'}
    assert names('Owner / shareholder entities') == {'Olaf Eigentum', 'Test Holding GmbH'}
    people = {r['Person']: r for r in read_table(path, 'Kontakte')[0]}
    assert people['Rena Beispiel']['Position'] == 'Vertreten durch'
    assert people['Petra Adler']['Managementkategorie'] == 'authorized_signatory'
