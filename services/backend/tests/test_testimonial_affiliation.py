"""Literal customer roles never establish employment at the publisher."""
import copy
import pytest
from app.decision_makers import decision_makers_for
from app.decision_roles import decorate_person
from app.email_suggestions import _affiliation,suggest_email_patterns,email_provenance
from app.jobs import merge_offices
from .test_executive_contacts import parsed,card


@pytest.mark.parametrize('scope',['gb--kundenstimme slide','customer-quote','testimonial-card','kunden-zitat'])
def test_explicit_customer_ancestor_keeps_employer_facts_without_own_company_authority(scope):
    html='<div class="'+scope+'"><div class="person">Carla Beispiel – Geschäftsführerin</div><div class="firma">Fremde Kundin GmbH</div></div>'
    data=parsed(html+card('Dirk Muster','CTO','dirk@fixture.example.org'))
    people=decision_makers_for(data,'fixture-company')
    assert 'Carla Beispiel' not in {p['name'] for p in people}
    assert next(p for p in people if p['name']=='Dirk Muster')['is_relevant_decision_maker']
    proof=next(p for p in data['evidence'] if p['field']=='person_company_scope')
    assert proof['value']=={'name':'Carla Beispiel','title':'Geschäftsführerin','relationship':'testimonial_or_customer','published_employers':['Fremde Kundin GmbH']}
    assert proof['url']=='https://fixture.example.org/leadership/' and proof['retrieved']=='2026-11-10T10:01:00+00:00'


def test_corrected_same_source_scopes_cached_and_merged_roles_without_erasing_history():
    old=parsed('<div class="person">Carla Beispiel – Geschäftsführerin</div>')
    cached=next(p for p in decision_makers_for(old,'fixture-company') if p['name']=='Carla Beispiel')
    assert cached['is_relevant_decision_maker']
    fresh=parsed('<div class="kundenstimme"><div class="person">Carla Beispiel – Geschäftsführerin</div><div class="firma">Fremde Kundin GmbH</div></div>')
    merged=merge_offices(old,fresh,merge_people=True)
    canonical=next(p for p in decision_makers_for(merged,'fixture-company') if p['name']=='Carla Beispiel')
    for p in (canonical,decorate_person(cached,merged)):
        assert p['name']=='Carla Beispiel' and p['title']=='Geschäftsführerin'
        assert not p['is_decision_maker'] and not p['is_relevant_decision_maker'] and p['priority'] is None
        assert p['external_role_evidence'][0]['external_company_scope']['value']['published_employers']==['Fremde Kundin GmbH']
        assert _affiliation(p,'fixture-company',role_only=True)[1]
    result=suggest_email_patterns(cached,[],company_id='fixture-company',profile_rules=merged)
    assert result['preferred'] is None and result['status']=='withheld'
    assert any(r.get('name')=='Carla Beispiel' for r in merged['roles'])
    assert any(p.get('field')=='roles' and p.get('value',{}).get('name')=='Carla Beispiel' for p in merged['evidence'])
    assert cached['is_relevant_decision_maker'] # pure read does not rewrite history


def test_independent_own_legal_office_survives_a_same_name_customer_publication():
    data=parsed('<div class="kundenstimme"><div class="person">Anna Beispiel – Geschäftsführerin</div><div class="firma">Fremde Kundin GmbH</div></div>')
    anna=next(p for p in decision_makers_for(data,'fixture-company') if p['name']=='Anna Beispiel')
    assert anna['is_relevant_decision_maker'] and anna['priority']=='P1'
    proofs,problem=_affiliation(anna,'fixture-company',role_only=True)
    assert not problem and any(p['url'].endswith('/impressum') for p in proofs)
    assert not any(p.get('external_company_scope') for p in proofs)


def test_a_direct_pattern_helper_rejects_explicitly_scoped_cached_role_proof():
    data=parsed('<div class="person">Carla Beispiel – CEO</div>')
    cached=next(p for p in decision_makers_for(data,'fixture-company') if p['name']=='Carla Beispiel')
    cached=copy.deepcopy(cached)
    for p in cached['evidence']:
        if p['field']=='roles':p['external_company_scope']={'value':{'relationship':'testimonial_or_customer'}}
    assert _affiliation(cached,'fixture-company',role_only=True)[1]=='company_affiliation_unestablished'
    assert not decorate_person(cached,data)['is_decision_maker']


@pytest.mark.parametrize('address',['muster-stadt@t-online.de','ichmoechte@fixture.example.org'])
def test_own_company_legal_mailbox_does_not_become_personal_from_nearby_director(address):
    legal='<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p><article><p>Test Nordstern GmbH<br>Beispielstraße 1, 10115 Berlin<br>Email: '+address+'</p><p>Geschäftsführer: Carla Beispiel</p><p>Amtsgericht Teststadt HRB 67460</p></article>'
    content='<p>Sie erreichen uns per E-Mail an <a href="mailto:'+address+'">'+address+'</a>, so erreichen Sie auch den Chef selbst. Sie können uns oder Carla Beispiel auch anschreiben.</p>'
    data=parsed(content,legal=legal)
    carla=next(p for p in decision_makers_for(data,'fixture-company') if p['name']=='Carla Beispiel')
    assert carla['is_relevant_decision_maker'] and carla['email'] is None
    assert carla['email_classification']=='generic_company_email'
    assert any(c.get('value')==address and c.get('association')=='company' for c in data['contacts'])


def test_corrected_company_mailbox_scope_covers_cached_contacts_and_pattern_evidence():
    address='muster-stadt@t-online.de'
    old=parsed(card('Carla Beispiel','Geschäftsführerin',address))
    cached=next(p for p in decision_makers_for(old,'fixture-company') if p['name']=='Carla Beispiel')
    assert cached['email']==address
    fresh=parsed(legal='<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p><p>Email: '+address+'</p><p>Geschäftsführerin: Carla Beispiel</p><p>Amtsgericht Teststadt HRB 67460</p>')
    corrected=decorate_person(cached,fresh)
    assert corrected['is_relevant_decision_maker'] and corrected['email'] is None
    provenance=email_provenance({'email':address,'origin':'published','kind':'individual_business','evidence':cached['evidence']},corrected)
    assert provenance['kind']=='general_company' and provenance['origin']=='published'
    assert not provenance['sending_eligible']


def test_explicit_individual_named_team_mail_card_stays_publicly_attributed():
    data=parsed(card('Carla Beispiel','Geschäftsführerin','carla.beispiel@fixture.example.org'))
    carla=next(p for p in decision_makers_for(data,'fixture-company') if p['name']=='Carla Beispiel')
    assert carla['email']=='carla.beispiel@fixture.example.org' and carla['email_classification']=='publicly_attributed_work_email'
