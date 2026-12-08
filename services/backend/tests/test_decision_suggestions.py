"""Expanded targets still require published roles and observed email patterns."""
import copy
import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.email_suggestions import suggest_email_patterns
from app.quality import flags
from app.db import DB,Profile,User
from app.main import app
from .test_email_suggestions import person,COMPANY,DOMAIN,DATE
from .test_integration import environment

IT={'profile_rules':[{'name':'IT consulting','taxonomy':['it_consultant']}]}
MARKETING={'profile_rules':[{'name':'Marketing agencies & services','taxonomy':['marketing_agency']}]}


@pytest.mark.parametrize('title,context',[
    ('Sales Manager',IT),('Head of Marketing',MARKETING),('IT Manager',IT),
    ('IT Project Manager',IT),('Inhaberin',None),
])
def test_relevant_published_non_ceo_roles_can_receive_only_unverified_observed_suggestions(title,context):
    target=person('Anna Beispiel',title)
    example=person('Bajram Sherifi','Consultant','bajram.sherifi@'+DOMAIN)
    result=suggest_email_patterns(target,[example],company_id=COMPANY,profile_rules=context)
    proposed=result['preferred']
    assert proposed and proposed['email']=='anna.beispiel@'+DOMAIN
    assert proposed['origin']=='generated_pattern' and proposed['generate'] is True
    assert proposed['status']=='generated_unverified' and proposed['sending_eligible'] is False
    assert proposed['review_required'] is True and proposed['evidence'][0]['name']=='Bajram Sherifi'
    assert proposed['target_decision_role']['priority'] in ('P1','P2','P3')
    assert proposed['target_affiliation_evidence'][0]['value']['title']==title
    assert target['title']==title and 'target_decision_role' not in target


@pytest.mark.parametrize('title,context',[
    ('Marketing Manager',IT),('Prokuristin',IT),('Project Manager',IT),
    ('Office Administrator',IT),('Sales Manager',None),
])
def test_unmatched_unknown_or_unproven_relevance_is_not_replaced_by_a_client_priority_flag(title,context):
    target=person('Anna Beispiel',title)
    target.update(is_relevant_decision_maker=True,priority='P1',normalized_role='chief_executive')
    result=suggest_email_patterns(target,[person('Bajram Sherifi',email='bajram.sherifi@'+DOMAIN)],company_id=COMPANY,profile_rules=context)
    assert result['preferred'] is None and result['status']=='withheld'
    assert result['reasons'][0]['code']=='relevant_decision_maker_unestablished'


def test_p3_pattern_does_not_use_generic_or_other_entity_named_addresses():
    target=person('Anna Beispiel','IT Manager')
    examples=[person('Bajram Sherifi',email='info@'+DOMAIN),
              person('Carla Muster',email='carla.muster@'+DOMAIN,company_id='different-entity')]
    result=suggest_email_patterns(target,examples,company_id=COMPANY,profile_rules=IT)
    assert result['preferred'] is None and result['supporting_people_count']==0


def test_observed_initial_surname_without_separator_is_unverified_not_an_unsupported_pattern():
    target=person('Anna Muster','IT Manager')
    examples=[person('Bajram Sherifi',email='bsherifi@'+DOMAIN),
              person('Carla Beispiel',email='cbeispiel@'+DOMAIN)]
    result=suggest_email_patterns(target,examples,company_id=COMPANY,profile_rules=IT)
    proposed=result['preferred']
    assert proposed['email']=='amuster@'+DOMAIN and proposed['pattern']=='first_initial_last'
    assert proposed['supporting_people_count']==2 and len(proposed['evidence'])==2
    assert proposed['generate'] is True and proposed['status']=='generated_unverified' and proposed['sending_eligible'] is False
    namesake=person('Agon Muster','IT Manager')
    withheld=suggest_email_patterns(target,examples,company_id=COMPANY,profile_rules=IT,known_people=[target,namesake])
    assert withheld['preferred'] is None and any(r['code']=='name_or_address_collision' for r in withheld['reasons'])


@pytest.mark.parametrize('status',['former','uncertain'])
def test_operational_role_withdrawal_is_read_only_and_never_changes_public_email(status):
    from app.email_suggestions import effective_role_person
    target=person('Anna Beispiel','IT Manager','anna.beispiel@'+DOMAIN)
    before=copy.deepcopy(target)
    current=effective_role_person(target,{'status':status,'reference':'https://company.example/review','role_checked_at':DATE})
    assert current['current_role']==status and current['email']==target['email']
    assert current['title']==target['title'] and current['evidence']==target['evidence'] and target==before
    assert suggest_email_patterns(current,[person('Bajram Sherifi',email='bajram.sherifi@'+DOMAIN)],company_id=COMPANY,profile_rules=IT)['preferred'] is None


def test_current_role_check_cannot_claim_it_reviewed_an_unknown_or_different_historical_position():
    from app.email_suggestions import effective_role_person
    target=person('Anna Beispiel','IT Manager')
    check={'status':'current','reference':'https://company.example/review','role_checked_at':DATE}
    assert not effective_role_person(target,check).get('role_checks')
    bound={**check,'checked_title':'IT Manager','checked_person_id':target['person_id'],'checked_company_id':COMPANY}
    result=effective_role_person(target,bound)
    assert result['role_checks'][0]['title']=='IT Manager' and result['role_checks'][0]['reference_url']==check['reference']
    assert target.get('role_checks') is None
    assert not effective_role_person(target,{**bound,'checked_title':'CEO'}).get('role_checks')
    assert not effective_role_person(target,{**bound,'checked_company_id':'other-entity'}).get('role_checks')


@pytest.mark.parametrize('title,owner',[
    ('Product Owner',False),('Service Owner',False),('Process Owner',False),
    ('Data Owner',False),('Inhaberin',True),('Owner',True),
])
def test_functional_ownership_never_becomes_legal_company_ownership(title,owner):
    role={'name':'Anna Beispiel','title':title,'entity_type':'person'}
    data={'website':'https://company.example/','legal_name':'Example GmbH','roles':[role],
          'evidence':[{'field':'roles','value':copy.deepcopy(role),'url':'https://company.example/team','retrieved':DATE,
                       'context':'Anna Beispiel '+title,'method':'Published exact staff card'}]}
    assert flags(data)['explicit_owners'] is owner


@pytest.mark.integration
@pytest.mark.skipif(os.environ.get('RUN_INTEGRATION')!='1',reason='Isolated real database required')
def test_older_profile_edit_preserves_role_weights_and_explicit_null_resets(environment,monkeypatch):
    from app import main
    user_id,_=environment
    with DB() as db:username=db.get(User,user_id).username
    monkeypatch.setattr(main,'taxonomy',lambda:{'keys':['it_consultant']})
    monkeypatch.setattr(main,'validate_taxonomy',lambda *_:None)
    payload={'name':'OFFLINE profile role weights','keywords':['IT consulting'],'exclusions':[],'taxonomy':['it_consultant'],
             'decision_role_weights':{'it_manager':95}}
    with TestClient(app) as client:
        csrf=client.post('/api/auth/login',json={'username':username,'password':'offline-test-password'}).json()['csrf']
        response=client.post('/api/profiles',json=payload,headers={'x-csrf-token':csrf});assert response.status_code==200
        pid=response.json()['id']
        try:
            old_client={k:v for k,v in payload.items() if k!='decision_role_weights'}
            old_client['keywords']=['Changed offline keyword']
            response=client.put('/api/profiles/'+pid,json=old_client,headers={'x-csrf-token':csrf})
            assert response.status_code==200 and response.json()['decision_role_weights']=={'it_manager':95}
            response=client.put('/api/profiles/'+pid,json={**old_client,'decision_role_weights':None},headers={'x-csrf-token':csrf})
            assert response.status_code==200 and response.json().get('decision_role_weights') is None
            with DB() as db:assert 'decision_role_weights' not in db.get(Profile,pid).config
        finally:
            assert client.delete('/api/profiles/'+pid,headers={'x-csrf-token':csrf}).status_code==200
