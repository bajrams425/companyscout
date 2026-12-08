"""Deterministic suggestion fixtures use reserved domains and no transports."""
import copy

import pytest

from app.decision_makers import decision_makers_for
from app.email_suggestions import build_manual_role_check, email_provenance, suggest_email_patterns
from app.extraction import extract
from .fixtures import CANDIDATE, PROFILE


DATE = '2026-11-19T10:00:00+00:00'
COMPANY = 'company-a'
DOMAIN = 'company.example'


def person(name, title='Consultant', email=None, *, company_id=COMPANY, person_id=None):
    identity = person_id or name.lower().replace(' ', '-')
    proof = {'field': 'roles', 'value': {'name': name, 'title': title, 'entity_type': 'person', 'company_id': company_id},
             'url': 'https://company.example/team', 'retrieved': DATE, 'context': name + ' ' + title,
             'method': 'bounded first-party leadership card'}
    result = {'company_id': company_id, 'person_id': identity, 'name': name, 'title': title,
              'evidence': [proof], 'conflicts': [], 'collected': DATE}
    if email:
        result.update(email=email, email_classification='publicly_attributed_work_email', email_source_url=proof['url'])
        result['evidence'].append({'field': 'roles.email', 'value': email, 'url': proof['url'], 'retrieved': DATE,
                                   'context': name + ' ' + title + ' ' + email, 'method': proof['method']})
    return result


def target(name='Agon Daci'):
    return person(name, 'CEO')


def suggest(examples, who=None, **kwargs):
    return suggest_email_patterns(who or target(), examples, company_id=COMPANY, **kwargs)


def test_user_illustrative_reserved_domain_is_a_low_evidence_suggestion():
    result = suggest([person('Bajram Sherifi', email='bajram.sherifi@company.example')])
    address = result['preferred']
    assert address['email'] == 'agon.daci@company.example'
    assert address['pattern'] == 'first.last'
    assert address['generate'] is True and address['origin'] == 'generated_pattern'
    assert address['status'] == 'generated_unverified' and address['evidence_level'] == 'low_evidence'
    assert address['review_required'] is True and address['sending_eligible'] is False
    assert result['supporting_people_count'] == 1 and result['alternatives'] == []
    assert address['evidence'][0]['name'] == 'Bajram Sherifi'
    assert address['evidence'][0]['source_url'] == 'https://company.example/team'


@pytest.mark.parametrize(('observed', 'expected', 'pattern'), [
    ('b.sherifi', 'a.daci', 'first_initial.last'), ('bajramsherifi', 'agondaci', 'firstlast'),
    ('bajram', 'agon', 'first'), ('bajram.sherifi', 'agon.daci', 'first.last'),
])
def test_only_an_observed_supported_pattern_is_generated(observed, expected, pattern):
    result = suggest([person('Bajram Sherifi', email=observed + '@' + DOMAIN)])
    assert result['preferred']['email'] == expected + '@' + DOMAIN
    assert result['preferred']['pattern'] == pattern
    assert result['alternatives'] == []


def test_repeated_pages_and_copied_same_person_do_not_raise_the_support_count():
    employee = person('Bajram Sherifi', email='bajram.sherifi@' + DOMAIN)
    duplicate = copy.deepcopy(employee)
    duplicate['evidence'][1]['url'] = 'https://company.example/contact'
    result = suggest([employee, employee, duplicate])
    assert result['supporting_people_count'] == 1
    assert result['preferred']['evidence_level'] == 'low_evidence'
    assert len(result['preferred']['evidence']) == 1


def test_consistent_distinct_named_people_strengthen_the_observed_examples():
    result = suggest([person('Bajram Sherifi', email='bajram.sherifi@' + DOMAIN),
                      person('Carla Beispiel', email='carla.beispiel@' + DOMAIN)])
    assert result['supporting_people_count'] == 2
    assert result['preferred']['evidence_level'] == 'consistent_examples'
    assert 'probability' not in result['preferred'] and 'verified' not in result['preferred']


@pytest.mark.parametrize('mailbox', ['info', 'office', 'sales', 'privacy', 'projekte', 'jugendschutz', 'ceo', 'hr'])
def test_shared_company_and_department_mailboxes_never_teach_a_person_pattern(mailbox):
    result = suggest([person('Bajram Sherifi', email=mailbox + '@' + DOMAIN)])
    assert result['preferred'] is None and result['supporting_people_count'] == 0


def test_same_domain_on_another_company_does_not_establish_the_same_employer():
    result = suggest([person('Bajram Sherifi', email='bajram.sherifi@' + DOMAIN, company_id='subsidiary-b')])
    assert result['preferred'] is None
    assert result['excluded_examples'][0]['reason'] == 'company_affiliation_unestablished'


@pytest.mark.parametrize('relationship', ['outside_agency', 'agency_contact', 'customer', 'testimonial', 'subsidiary'])
def test_outside_people_and_group_entities_are_excluded(relationship):
    employee = person('Bajram Sherifi', email='bajram.sherifi@' + DOMAIN)
    employee['relationship'] = relationship
    assert suggest([employee])['preferred'] is None


def test_old_roles_and_uncertain_current_roles_are_withheld():
    employee = person('Bajram Sherifi', 'Former Consultant', 'bajram.sherifi@' + DOMAIN)
    assert suggest([employee])['preferred'] is None
    executive = target(); executive['current_role'] = 'uncertain'
    assert suggest([person('Bajram Sherifi', email='bajram.sherifi@' + DOMAIN)], executive)['preferred'] is None


def test_role_and_company_claims_require_evidence_not_just_a_category_or_domain():
    executive = target(); executive['evidence'] = []
    assert suggest([person('Bajram Sherifi', email='bajram.sherifi@' + DOMAIN)], executive)['preferred'] is None
    executive = person('Agon Daci', 'Consultant'); executive['category'] = 'executive'; executive['title'] = 'CEO'
    assert suggest([person('Bajram Sherifi', email='bajram.sherifi@' + DOMAIN)], executive)['preferred'] is None


def test_legacy_email_without_a_direct_publication_proof_is_not_a_pattern_example():
    employee = person('Bajram Sherifi', email='bajram.sherifi@' + DOMAIN)
    employee['evidence'] = employee['evidence'][:1]
    assert suggest([employee])['preferred'] is None
    provenance = email_provenance({'email': employee['email'], 'origin': 'published', 'source_url': 'https://company.example/team'}, employee)
    assert provenance['generate'] is None and provenance['origin'] == 'unknown'


def test_a_different_email_domain_is_allowed_only_from_real_named_examples():
    employee = person('Bajram Sherifi', email='bajram.sherifi@group-mail.example')
    result = suggest([employee])
    assert result['preferred']['email'] == 'agon.daci@group-mail.example'
    assert result['preferred']['evidence'][0]['source_url'] == 'https://company.example/team'
    assert suggest([employee], email_domain=DOMAIN)['preferred'] is None


def test_multiple_observed_domains_require_explicit_domain_selection():
    examples = [person('Bajram Sherifi', email='bajram.sherifi@' + DOMAIN),
                person('Carla Beispiel', email='carla.beispiel@other-company-mail.example')]
    result = suggest(examples)
    assert result['preferred'] is None and result['reasons'][0]['code'] == 'ambiguous_email_domain'
    assert suggest(examples, email_domain=DOMAIN)['preferred']['email'] == 'agon.daci@' + DOMAIN


def test_conflicting_observed_patterns_are_preserved_for_review():
    result = suggest([person('Bajram Sherifi', email='bajram.sherifi@' + DOMAIN),
                      person('Carla Beispiel', email='carla@' + DOMAIN)])
    assert result['preferred'] is None and result['reasons'][0]['code'] == 'conflicting_patterns'
    assert len(result['evidence']) == 2


def test_ascii_examples_do_not_invent_umlaut_or_compound_transformations():
    employee = person('Bajram Sherifi', email='bajram.sherifi@' + DOMAIN)
    for name in ['Jörg Müller', 'Anna-Maria Beispiel', "Anna O'Neil", 'Anna Marie Beispiel', 'A. Beispiel']:
        assert suggest([employee], target(name))['preferred'] is None


def test_observed_german_transliteration_is_reused_with_its_source_evidence():
    result = suggest([person('Jörg Müller', email='joerg.mueller@' + DOMAIN)], target('Günter Schröder'))
    assert result['preferred']['email'] == 'guenter.schroeder@' + DOMAIN
    assert all(m['letters'] == 'german_ascii' for m in result['preferred']['normalizations'])


def test_sharp_s_is_not_silently_casefolded_into_a_different_mailbox():
    examples = [person('Berta Groß', email='berta.groß@' + DOMAIN)]
    result = suggest(examples, target('Anna Weiß'))
    assert result['preferred']['email'] == 'anna.weiß@' + DOMAIN
    assert result['preferred']['email'] != 'anna.weiss@' + DOMAIN


def test_observed_preserved_hyphen_does_not_create_compacted_alternatives():
    result = suggest([person('Berta Schulz-Meier', email='berta.schulz-meier@' + DOMAIN)], target('Anna Vogel-Klein'))
    assert result['preferred']['email'] == 'anna.vogel-klein@' + DOMAIN
    assert result['alternatives'] == []


def test_collision_with_a_known_person_or_existing_address_withholds_preference():
    examples = [person('Bajram Sherifi', email='bajram@' + DOMAIN)]
    result = suggest(examples, known_people=[person('Agon Beispiel')])
    assert result['preferred'] is None and result['reasons'][0]['code'] == 'name_or_address_collision'
    result = suggest(examples, existing_addresses=[{'email': 'agon@' + DOMAIN, 'person_id': 'someone-else'}])
    assert result['preferred'] is None
    assert suggest(examples, target('Bajram Daci'))['preferred'] is None


def test_one_mailbox_for_distinct_people_and_ambiguous_identity_are_withheld():
    examples = [person('Bajram Sherifi', email='bajram@' + DOMAIN), person('Bajram Beispiel', email='bajram@' + DOMAIN)]
    assert suggest(examples)['reasons'][0]['code'] == 'shared_example_mailbox'
    duplicate = person('Bajram Sherifi', email='bajram.sherifi@' + DOMAIN, person_id='another-person')
    assert suggest([person('Bajram Sherifi', email='bajram.sherifi@' + DOMAIN), duplicate])['reasons'][0]['code'] == 'ambiguous_person_identity'


def test_published_person_email_is_preferred_and_earlier_generation_can_gain_publication_evidence():
    executive = person('Agon Daci', 'CEO', 'agon.private-alias@' + DOMAIN)
    result = suggest([person('Bajram Sherifi', email='bajram.sherifi@' + DOMAIN)], executive)
    assert result['status'] == 'published_preferred'
    assert result['preferred']['email'] == 'agon.private-alias@' + DOMAIN
    assert result['preferred']['generate'] is False and result['alternatives'] == []
    previous = {'email': executive['email'], 'origin': 'generated_pattern', 'pattern': 'first.last'}
    assert email_provenance(previous, executive)['origin'] == 'published'
    assert previous['origin'] == 'generated_pattern'


def test_generate_tristate_and_technical_validation_never_claim_delivery_or_send_permission():
    user = email_provenance({'email': 'someone@example.com', 'origin': 'user_provided'})
    assert user['origin'] == 'user_provided' and user['generate'] is None
    unknown = email_provenance({'email': 'someone@example.com', 'generate': False})
    assert unknown['origin'] == 'unknown' and unknown['generate'] is None
    generated = email_provenance({'email': 'someone@example.com', 'origin': 'generated_pattern'})
    assert generated['generate'] is True and generated['sending_eligible'] is False
    assert email_provenance({'email': None})['generate'] is None
    assert email_provenance({'email': 'bad..address@example.com'})['status'] == 'invalid_syntax'


def test_suppression_overrides_targets_addresses_and_examples():
    employee = person('Bajram Sherifi', email='bajram.sherifi@' + DOMAIN)
    executive = target(); executive['do_not_contact'] = True
    assert suggest([employee], executive)['status'] == 'suppressed'
    assert suggest([employee], suppressed_addresses=['agon.daci@' + DOMAIN])['preferred'] is None
    assert suggest([employee], suppressed_person_ids=[employee['person_id']])['preferred'] is None
    provenance = email_provenance({'email': 'someone@example.com', 'origin': 'generated_pattern', 'suppressed': True})
    assert provenance['email'] is None and provenance['generate'] is None


def test_manual_role_reference_records_human_claim_without_publishing_an_email():
    executive = target(); executive['evidence'] = []
    check = build_manual_role_check(executive, COMPANY, title='CEO', reference_url='https://www.linkedin.com/in/fictional-person/',
                                    checked_at=DATE, current_role='current', affiliation_confirmed=True, source_kind='manual_linkedin')
    executive['role_checks'] = [check]
    result = suggest([person('Bajram Sherifi', email='bajram.sherifi@' + DOMAIN)], executive)
    assert result['preferred']['email'] == 'agon.daci@' + DOMAIN
    assert check['verification_method'] == 'human_recorded_role_check'
    assert email_provenance({'email': 'agon.daci@' + DOMAIN}, executive)['generate'] is None
    executive['role_checks'].append({**check, 'checked_at': '2026-11-20T10:00:00+00:00', 'current_role': 'former'})
    assert suggest([person('Bajram Sherifi', email='bajram.sherifi@' + DOMAIN)], executive)['preferred'] is None


def test_manual_role_requires_stable_identity_and_safe_dated_source():
    with pytest.raises(ValueError):
        build_manual_role_check(target(), COMPANY, title='CEO', reference_url='javascript:alert(1)', checked_at=DATE)
    with pytest.raises(ValueError):
        build_manual_role_check(target(), 'another-company', title='CEO', reference_url='https://company.example/team', checked_at=DATE)


def test_real_production_canonical_dto_is_supported_without_modifying_extraction():
    legal = '<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p><p>Geschäftsführer: Anna Beispiel und Bert Muster</p><p>Registergericht: Amtsgericht Teststadt HRB 67460</p>'
    cards = '<article class="person"><h3>Anna Beispiel</h3><p>Geschäftsführerin</p><a href="mailto:anna.beispiel@fixture.example.org">anna.beispiel@fixture.example.org</a></article>'
    crawl = {'attempted': True, 'pages': [{'url': 'https://fixture.example.org/impressum', 'html': legal, 'retrieved': DATE},
                                        {'url': 'https://fixture.example.org/team', 'html': cards, 'retrieved': DATE}]}
    data = extract(copy.deepcopy(CANDIDATE), crawl, [PROFILE], ['GmbH'])
    canonical = decision_makers_for(data, COMPANY)
    anna = next(p for p in canonical if p['name'] == 'Anna Beispiel')
    bert = next(p for p in canonical if p['name'] == 'Bert Muster')
    before = copy.deepcopy((data, canonical))
    result = suggest_email_patterns(bert, [anna], company_id=COMPANY)
    assert result['preferred']['email'] == 'bert.muster@fixture.example.org'
    assert result['preferred']['generate'] is True
    assert (data, canonical) == before and data['outcome'] == 'qualified'
