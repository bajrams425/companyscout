"""Expanded role views use fictional facts, with no transport or DB writes."""
import copy
from types import SimpleNamespace as NS

import pytest

from app import email_dashboard as dashboard
from .test_email_dashboard import contact,address,DATE
from .test_email_suggestions import person as published_person


PROFILE={'name':'Marketing agencies & services','taxonomy':['marketing_agency'],
         'keywords':['Marketingagentur'],'exclusions':[]}


def actor(name,title,*,email=None,company='company-a'):
    row=contact(name,company,email=email)
    row.data['position']=title
    row.data['person']=published_person(name,title,email,company_id=company)
    return row


def read_rows(people,emails=(),profile=PROFILE):
    companies=[NS(id='company-a',data={'legal_name':'Fictional Company GmbH','website':'https://company.example/',
                                     'profile_rules':[copy.deepcopy(profile)]})]
    return dashboard.build_rows(people,list(emails),[],[],[],[],companies,global_reason='Sending disabled')


def test_read_model_exposes_proven_tiers_profiles_and_preserves_original_person_evidence():
    chief=actor('Anna Beispiel','Geschäftsführerin',email='anna@company.example')
    department=actor('Bert Muster','Head of Marketing')
    manager=actor('Carla Fiktiv','Marketing Manager')
    representative=actor('Dora Nordlicht','Vertretungsberechtigter')
    people=[chief,department,manager,representative]
    before=copy.deepcopy([p.data for p in people]);emails=[address(chief,'anna@company.example')]
    result,_=read_rows(people,emails)
    rows={r['name']:r for r in result}
    assert [rows[n]['priority'] for n in ('Anna Beispiel','Bert Muster','Carla Fiktiv')]==['P1','P2','P3']
    assert rows['Bert Muster']['role_category']=='department_leadership'
    assert rows['Carla Fiktiv']['role_category']=='relevant_manager'
    assert rows['Carla Fiktiv']['position']=='Marketing Manager'
    assert rows['Carla Fiktiv']['normalized_roles'] and rows['Carla Fiktiv']['is_relevant_decision_maker']
    assert rows['Carla Fiktiv']['role_collected'] and rows['Carla Fiktiv']['role_attribution_evidence']
    assert rows['Dora Nordlicht']['is_decision_maker'] is False and rows['Dora Nordlicht']['priority'] is None
    assert [p.data for p in people]==before
    assert rows['Anna Beispiel']['published_individual'] and rows['Bert Muster']['missing_individual_email']
    assert all(r['sent_count']==0 for r in result)


def test_forged_stored_priority_and_relevance_never_replace_missing_role_proof():
    who=actor('Anna Beispiel','CTO')
    who.data['person'].update(evidence=[],priority='P1',is_decision_maker=True,is_relevant_decision_maker=True,
                              business_profile_relevance={'status':'high','score':100})
    result,_=read_rows([who]);row=result[0]
    assert row['is_decision_maker'] is False and row['priority'] is None
    assert row['is_relevant_decision_maker'] is False
    assert not dashboard.matches_role_filters(row,'decision_makers')
    assert dashboard.matches_role_filters(row,'all','unknown')


@pytest.mark.parametrize('wrong_scope',['different_legal_entity','unlinked_contact'])
def test_foreign_or_unlinked_person_namespace_cannot_become_this_company_decision_maker(wrong_scope):
    who=actor('Anna Beispiel','CEO',email='anna@company.example')
    foreign='other-legal-company' if wrong_scope=='different_legal_entity' else None
    if wrong_scope=='unlinked_contact':who.company_id=None
    who.data['person']['company_id']=foreign
    who.data['person']['evidence'][0]['value']['company_id']=foreign
    before=copy.deepcopy(who.data)
    result,_=read_rows([who]);row=result[0]
    assert row['priority'] is None and row['is_decision_maker'] is False and row['is_relevant_decision_maker'] is False
    assert row['_identified_executive'] is False and row['business_profile_relevance']['status']=='unknown'
    assert who.data==before


@pytest.mark.parametrize('wrong_scope',['different_person_id','different_displayed_person'])
def test_other_source_person_cannot_supply_current_contact_role_or_individual_email(wrong_scope):
    who=actor('Anna Beispiel','CEO',email='anna@company.example')
    if wrong_scope=='different_person_id':who.person_id='another-stable-person'
    else:who.data['name']='Bert Muster'
    before=copy.deepcopy(who.data)
    result,_=read_rows([who],[address(who,'anna@company.example')]);row=result[0]
    assert row['priority'] is None and not row['is_decision_maker'] and not row['published_individual']
    assert dashboard.in_view(row,'review') and row['name']==who.data['name']
    assert who.data==before


@pytest.mark.parametrize('scope',['role_company_value','role_person_value','email_company','email_person'])
def test_explicit_foreign_proof_scope_is_not_a_legacy_unscoped_named_publication(scope):
    who=actor('Anna Beispiel','CEO',email='anna@company.example')
    who.data['person']['company_id']=None
    if scope=='role_company_value':who.data['person']['evidence'][0]['value']['company_id']='foreign-legal-company'
    elif scope=='role_person_value':who.data['person']['evidence'][0]['value']['person_id']='foreign-person'
    elif scope=='email_company':who.data['person']['evidence'][-1]['company_id']='foreign-legal-company'
    else:who.data['person']['evidence'][-1]['person_id']='foreign-person'
    before=copy.deepcopy(who.data)
    result,_=read_rows([who],[address(who,'anna@company.example')]);row=result[0]
    assert not row['published_individual'] and dashboard.in_view(row,'review')
    assert dashboard.present_row(row,'published')['email'] is None
    if scope.startswith('role_'):assert row['priority'] is None and not row['is_decision_maker']
    assert who.data==before


def test_legacy_unscoped_named_email_remains_published_without_any_job_title_proof():
    who=actor('Anna Beispiel','Published employee',email='anna@company.example')
    who.data['person']['company_id']=None
    who.data['person']['evidence']=[p for p in who.data['person']['evidence'] if p['field']=='roles.email']
    result,_=read_rows([who],[address(who,'anna@company.example')]);row=result[0]
    assert row['published_individual'] and not row['is_decision_maker']
    assert dashboard.present_row(row,'published')['email']=='anna@company.example'
    assert dashboard.present_row(row,'published')['generate'] is False


@pytest.mark.parametrize('status',['former','uncertain'])
def test_recorded_role_review_blocks_current_role_ranking_without_resubscribing_or_erasing_history(status):
    who=actor('Anna Beispiel','CEO',email='anna@company.example')
    who.prior_sent_count=2;who.do_not_contact=True;who.reason_code='unsubscribed';who.reason='Existing explicit opt-out'
    who.data['role_check']={'status':status,'reference':'https://company.example/team/anna',
                            'role_checked_at':DATE.isoformat(),'notes':'Human recorded source review'}
    before=copy.deepcopy(who.data)
    result,_=read_rows([who],[address(who,'anna@company.example')]);row=result[0]
    assert row['priority'] is None and row['is_decision_maker'] is False and row['is_relevant_decision_maker'] is False
    assert row['_identified_executive'] is False
    assert row['published_individual'] # Retained named publication, not current-role or delivery verification.
    assert row['sent_count']==2 and row['unsubscribed'] and row['do_not_contact']
    assert who.data==before and who.do_not_contact


def test_role_collection_date_is_paired_with_actual_manual_role_reference_not_email_source():
    who=actor('Anna Beispiel','CEO',email='anna@company.example')
    checked='2026-11-20T12:00:00+00:00';reference='https://company.example/leadership/anna'
    who.data['role_check']={'status':'current','reference':reference,'role_checked_at':checked,'notes':'Human source review',
                            'checked_title':'CEO','checked_person_id':who.person_id,'checked_company_id':who.company_id}
    before=copy.deepcopy(who.data)
    result,_=read_rows([who],[address(who,'anna@company.example')]);row=result[0]
    assert row['priority']=='P1' and row['role_source_url']==reference and row['role_collected']==checked
    assert dashboard.present_row(row,'published')['email_source_url']=='https://company.example/team'
    assert who.data==before


@pytest.mark.parametrize('binding',['legacy_unbound','different_title','different_person','different_company'])
def test_current_role_check_cannot_refresh_another_or_unreviewed_published_position(binding):
    who=actor('Anna Beispiel','CEO',email='anna@company.example')
    checked='2026-11-20T12:00:00+00:00';reference='https://company.example/later-current-role'
    check={'status':'current','reference':reference,'role_checked_at':checked,'notes':'Human source review',
           'checked_title':'CEO','checked_person_id':who.person_id,'checked_company_id':who.company_id}
    if binding=='legacy_unbound':
        for key in ('checked_title','checked_person_id','checked_company_id'):check.pop(key)
    elif binding=='different_title':check['checked_title']='Marketing Manager'
    elif binding=='different_person':check['checked_person_id']='a-different-person'
    else:check['checked_company_id']='a-different-legal-company'
    who.data['role_check']=check;before=copy.deepcopy(who.data)
    result,_=read_rows([who],[address(who,'anna@company.example')]);row=result[0]
    assert row['role_collected']!=checked and row['role_source_url']!=reference
    assert not any(p.get('reference_url')==reference for p in row['role_attribution_evidence'])
    assert who.data==before


def test_role_check_endpoint_binds_server_side_person_company_and_published_title(monkeypatch):
    from app import outreach_api
    who=actor('Anna Beispiel','Head of Marketing')
    events=[];commits=[]
    monkeypatch.setattr(outreach_api,'get_contact',lambda db,cid:who)
    monkeypatch.setattr(outreach_api.service,'lock',lambda db:None)
    monkeypatch.setattr(outreach_api.service,'event',lambda *args,**kwargs:events.append(kwargs['data']))
    db=NS(commit=lambda:commits.append(True))
    body=outreach_api.RoleCheck(status='current',reference='https://company.example/marketing/anna',
                                role_checked_at=DATE.isoformat(),notes='Human source review')
    outreach_api.role_check(who.id,body,auth=(NS(id='fictional-admin'),None),db=db)
    check=who.data['role_check']
    assert check['checked_title']=='Head of Marketing'
    assert check['checked_person_id']==who.person_id and check['checked_company_id']==who.company_id
    assert events==[check] and commits==[True]


def test_role_metrics_keep_all_identified_priorities_separate_from_relevant_subset():
    rows=[{'company_id':'one','priority':'P1','is_decision_maker':True,'is_relevant_decision_maker':True,'published_individual':True,'generated_suggestion':False,'missing_individual_email':False},
          {'company_id':'one','priority':'P2','is_decision_maker':True,'is_relevant_decision_maker':False,'published_individual':False,'generated_suggestion':False,'missing_individual_email':True},
          {'company_id':'two','priority':'P3','is_decision_maker':True,'is_relevant_decision_maker':True,'published_individual':False,'generated_suggestion':True,'missing_individual_email':False},
          {'company_id':'three','priority':'P1','is_decision_maker':False,'is_relevant_decision_maker':False,'published_individual':False,'generated_suggestion':False,'missing_individual_email':True}]
    metrics=dashboard.decision_role_metrics(rows)
    assert metrics['identified_decision_makers']==3 and metrics['relevant_decision_makers']==2
    assert [metrics['decision_makers_'+p] for p in ('p1','p2','p3')]==[1,1,1]
    assert [metrics['relevant_decision_makers_'+p] for p in ('p1','p2','p3')]==[1,0,1]
    assert metrics['companies_with_relevant_decision_makers']==2
    assert metrics['decision_makers_with_published_individual_email']==1
    assert metrics['decision_makers_with_generated_suggestions']==1


def test_role_filters_remain_orthogonal_to_email_views_and_validate_unknown_values(monkeypatch):
    people=[actor('Anna Beispiel','CEO',email='anna@company.example'),actor('Bert Muster','Head of Marketing'),actor('Carla Fiktiv','Marketing Manager')]
    result,groups=read_rows(people,[address(people[0],'anna@company.example')])
    monkeypatch.setattr(dashboard,'load_dashboard',lambda db:(result,groups,dashboard.decision_role_metrics(result)))
    monkeypatch.setattr(dashboard,'redact_payload',lambda db,value:value)
    assert dashboard.query_contacts(None)['total']==1 # published default
    missing=dashboard.query_contacts(None,view='missing',role_scope='department_leadership')
    assert missing['total']==1 and missing['items'][0]['name']=='Bert Muster' and missing['items'][0]['email'] is None
    assert dashboard.query_contacts(None,view='all',role_scope='relevant_manager')['items'][0]['priority']=='P3'
    assert dashboard.query_contacts(None,view='all',relevance='matched')['total']>=2
    assert dashboard.query_contacts(None,view='all',sort='priority')['items'][0]['priority']=='P1'
    assert dashboard.query_contacts(None,view='all',sort='company',direction='desc')['items'][0]['name']=='Bert Muster'
    assert dashboard.query_contacts(None,view='all',sort='relevance',direction='desc')['items'][0]['name']=='Bert Muster'
    for filters in ({'role_scope':'invented'},{'relevance':'verified_mailbox'},{'sort':'inferred_authority'}):
        with pytest.raises(ValueError):dashboard.query_contacts(None,**filters)


def test_research_role_filters_are_additive_and_do_not_reclassify_company():
    from app.contact_filters import matches_contact_filter
    from .test_executive_api_privacy import facts
    data=facts(title='Marketing Manager');data['profile_rules']=[copy.deepcopy(PROFILE)]
    before=copy.deepcopy(data)
    assert matches_contact_filter(data,'decision_makers')
    assert matches_contact_filter(data,'relevant_manager')
    assert matches_contact_filter(data,'profile_relevant')
    assert not matches_contact_filter(data,'executive_leadership')
    assert not matches_contact_filter(data,'department_leadership')
    assert data==before and data['outcome']=='qualified'
