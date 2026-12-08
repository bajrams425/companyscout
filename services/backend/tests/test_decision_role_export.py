"""Real workbook controls for canonical role metadata and contact provenance."""
import copy
import json
import pytest
from app.benchmark import read_table
from app.decision_makers import decision_makers_for as source_people
from app.exporting import CONTACT_COLUMNS,ROLE_COLUMNS,LEGACY_ROLE_COLUMNS
from .test_executive_export import renderer,person,data,SOURCE,pattern_example


def decorated(name,title,*,priority,category,role,status='high',relevant=True,email=None):
    p=person(name,email,titles=[title])
    p.update(role_category=category,normalized_role=role,normalized_roles=[role],priority=priority,
             business_profile_relevance={'status':status,'score':95 if status=='high' else 50,
                 'profiles':['OFFLINE Marketing'],'reasons':['Explicit dated job title; configured profile mapping, not proof of authority.']},
             is_decision_maker=True,is_relevant_decision_maker=relevant,role_ranking_version='OFFLINE-role-ranking-v1')
    return p


def test_p1_p2_p3_exact_roles_and_metadata_reach_both_person_worksheets(renderer):
    people=[decorated('Anna Beispiel','Geschäftsführerin',priority='P1',category='executive_leadership',role='managing_director',status='global'),
            decorated('Bert Muster','Head of Marketing',priority='P2',category='department_leadership',role='head_of_marketing',email='bert@fixture.example.org'),
            decorated('Carla Adler','Marketing Manager',priority='P3',category='relevant_manager',role='marketing_manager')]
    d=data(people);before=copy.deepcopy(d)
    path=renderer([{'company_id':'A','outcome':'qualified','data':d}])
    rows,info=read_table(path,'Kontakte');legacy,legacy_info=read_table(path,'Contacts')
    assert info['columns'].index('Generate')==info['columns'].index('E-Mail')+1
    assert legacy_info['columns'].index('Generate')==legacy_info['columns'].index('Email')+1
    assert set(ROLE_COLUMNS)<=set(info['columns']) and set(LEGACY_ROLE_COLUMNS)<=set(legacy_info['columns'])
    assert CONTACT_COLUMNS[:6]==['Nr','Firma','Person','Position','E-Mail','Generate']
    by_name={r['Person']:r for r in rows};english={r['Entity / name']:r for r in legacy if r['Entity type']=='person'}
    for p in people:
        row=by_name[p['name']];other=english[p['name']]
        assert row['Position']==p['title']==other['Actual role / association']
        assert row['Priorität']==other['Priority']==p['priority']
        assert row['Normalisierte Rolle']==other['Normalized role']==p['normalized_role']
        assert row['Normalisierte Rollenkategorie']==other['Role category']==p['role_category']
        assert row['Geschäftsprofil-Relevanz']==other['Business-profile relevance']==p['business_profile_relevance']['status']
        assert row['Erkannte Entscheidungsperson']==other['Identified decision-maker']=='true'
        assert row['Relevante Entscheidungsperson']==other['Relevant decision-maker']=='true'
        assert other['Person source URL']==other['Position source URL']==SOURCE
        assert other['Person collected at']==p['collected']
    assert english['Bert Muster']['Individual email source URL']==SOURCE
    assert english['Anna Beispiel']['Individual email source URL']==''
    company=read_table(path,'Unternehmen')[0][0]
    assert [company[k] for k in ('Relevante Entscheidungspersonen','P1-Kontakte','P2-Kontakte','P3-Kontakte')]==['3','1','1','1']
    other=read_table(path,'Companies')[0][0]
    assert [other[k] for k in ('Relevant decision-makers','P1 contacts','P2 contacts','P3 contacts')]==['3','1','1','1']
    assert d==before,'Rendering must not annotate or change frozen source facts.'


def test_profile_relevance_is_separate_from_proven_priority_and_not_a_published_source_fact(renderer):
    p=decorated('Dora Beispiel','Head of IT',priority='P2',category='department_leadership',role='head_of_it',status='not_relevant',relevant=False)
    path=renderer([{'company_id':'A','outcome':'qualified','data':data([p])}])
    row=read_table(path,'Kontakte')[0][0]
    assert row['Priorität']=='P2' and row['Geschäftsprofil-Relevanz']=='not_relevant'
    assert row['Erkannte Entscheidungsperson']=='true' and row['Relevante Entscheidungsperson']=='false'
    company=read_table(path,'Unternehmen')[0][0]
    assert company['P2-Kontakte']=='1' and company['Relevante Entscheidungspersonen']=='0'
    sources=read_table(path,'Quellen')[0]
    proof=next(r for r in sources if r['Feld']=='derived.decision_role_ranking')
    assert proof['Quell-URL / Referenz']==SOURCE and proof['Abgerufen am']==p['collected']
    assert proof['Nachweisklassifikation']=='derived_role_relevance_not_authority_or_qualification'
    assert 'not prove authority' in proof['Nachweiskontext']
    assert any(r['Field']=='derived.decision_role_ranking' for r in read_table(path,'Sources')[0])


def test_unknown_role_metadata_stays_blank_and_generic_mail_never_fills_p3_person(renderer):
    p=person('Erik Beispiel',titles=['Vertreten durch'])
    manager=decorated('Fiona Muster','Sales Manager',priority='P3',category='relevant_manager',role='sales_manager',email='info@fixture.example.org')
    path=renderer([{'company_id':'A','outcome':'qualified','data':data([p,manager])}])
    by_name={r['Person']:r for r in read_table(path,'Kontakte')[0]}
    assert all(by_name['Erik Beispiel'][col]=='' for col in ROLE_COLUMNS)
    assert by_name['Fiona Muster']['E-Mail']==by_name['Fiona Muster']['Generate']==by_name['Fiona Muster']['Quelle - E-Mail']==''
    assert read_table(path,'Unternehmen')[0][0]['Allgemeine E-Mail']=='info@fixture.example.org'


def test_p3_generated_inference_keeps_suppression_and_history_and_has_no_email_publication_url(renderer):
    p=decorated('Greta Beispiel','Business Development Manager',priority='P3',category='relevant_manager',role='business_development_manager')
    state={'email':'greta.beispiel@fixture.example.org','generate':True,'origin':'generated_pattern','kind':'individual_business',
           'email_status':'generated_unverified','sent_count':3,'do_not_contact':True,'reason':'Existing unsubscribe',
           'email_source_url':SOURCE,'pattern_evidence':{'pattern':'first.last','supporting_people_count':1,'status':'generated_unverified'},
           'pattern_review':{'status':'generated_unverified','reasons':['Unverified generated address, not sending permission']}}
    before=copy.deepcopy(state)
    path=renderer([{'company_id':'A','outcome':'qualified','data':data([p])}],outreach_states={('A','greta beispiel'):state})
    row=read_table(path,'Kontakte')[0][0]
    assert row['Priorität']=='P3' and row['Generate']=='true' and row['Email status']=='generated_unverified'
    assert row['Quelle - E-Mail']=='' and row['Sent count']=='3' and row['Do not contact']=='true' and row['Reason']=='Existing unsubscribe'
    legacy=next(r for r in read_table(path,'Contacts')[0] if r['Entity type']=='person')
    assert legacy['Individual email source URL']=='' and legacy['Generate']=='true'
    assert state==before


def test_review_company_people_do_not_enter_qualified_default_sheets(renderer):
    p=decorated('Hanna Beispiel','Marketing Manager',priority='P3',category='relevant_manager',role='marketing_manager')
    path=renderer([{'company_id':'A','outcome':'needs_review','data':data([p])}])
    assert read_table(path,'Kontakte')[0]==read_table(path,'Unternehmen')[0]==read_table(path,'Companies')[0]==[]
    assert next(r for r in read_table(path,'Contacts')[0] if r['Entity type']=='person')['Priority']=='P3'
    assert any(r['Person']=='Hanna Beispiel' for r in read_table(path,'Prüfung erforderlich')[0])


def test_product_process_service_owner_titles_never_become_company_ownership(renderer):
    people=[person('Ines Beispiel',titles=['Product Owner']),person('Jan Muster',titles=['Process Owner']),
            person('Karla Adler',titles=['Service Owner']),person('Lars Eigentum',titles=['Inhaber'])]
    for index,p in enumerate(people):p['person_id']='OFFLINE-proven-owner-scope-'+str(index)
    path=renderer([{'company_id':'A','outcome':'qualified','data':data(people)}])
    company=read_table(path,'Companies')[0][0]
    owners=json.loads(company['Owner / shareholder entities'])
    assert [(r['name'],r['title']) for r in owners]==[('Lars Eigentum','Inhaber')]


def test_real_role_normalizer_metadata_and_profile_order_are_preserved_by_workbook(renderer):
    from app.decision_roles import decorate_person
    profiles=[{'name':'OFFLINE Marketing agency','taxonomy':['marketing_agency']}]
    people=[]
    for name,title in [('Anna Beispiel','CEO'),('Zara Muster','Head of Marketing')]:
        p=person(name,titles=[title]);p.update(company_id='A',person_id='OFFLINE-'+name)
        people.append(decorate_person(p,profiles))
    assert people[0]['priority']=='P1' and people[1]['priority']=='P2'
    assert people[1]['business_profile_relevance']['score']>people[0]['business_profile_relevance']['score']
    path=renderer([{'company_id':'A','outcome':'qualified','data':data(people)}])
    rows=read_table(path,'Kontakte')[0]
    assert [r['Person'] for r in rows]==['Zara Muster','Anna Beispiel']
    by_name={r['Person']:r for r in rows}
    for p in people:
        row=by_name[p['name']]
        assert row['Priorität']==p['priority'] and row['Normalisierte Rolle']==p['normalized_role']
        assert row['Geschäftsprofil-Relevanz']==p['business_profile_relevance']['status']
        assert json.loads(row['Ausgewählte Geschäftsprofile'])==p['business_profile_relevance']['profiles']


@pytest.mark.parametrize('status',['former','uncertain'])
def test_operational_role_status_withholds_priority_without_rewriting_snapshot_position(renderer,status):
    from app.decision_roles import decorate_person
    p=person('Mona Beispiel','mona@fixture.example.org',titles=['CEO'])
    p.update(company_id='A',person_id='OFFLINE-operational-role-person')
    d=data([decorate_person(p,[{'name':'OFFLINE IT','taxonomy':['it_consultant']}])])
    d['profile_rules']=[{'name':'OFFLINE IT','taxonomy':['it_consultant']}]
    state={'email':p['email'],'generate':False,'origin':'published','kind':'individual_business','email_source_url':SOURCE,
           'email_status':'publicly_attributed_work_email','sent_count':3,'do_not_contact':True,'reason':'Existing unsubscribe',
           'role_check':{'status':status,'reference':'https://fixture.example.org/leadership-review',
                         'role_checked_at':'2026-11-20T12:00:00+00:00','method':'manual_user_review'}}
    before=copy.deepcopy((d,state))
    path=renderer([{'company_id':'A','outcome':'qualified','data':d}],outreach_states={('A',p['person_id']):state})
    row=read_table(path,'Kontakte')[0][0]
    assert row['Position']=='CEO' and row['Erfasst am']==p['collected'] and row['Quelle - Position']==SOURCE
    assert row['Priorität']==row['Normalisierte Rolle']==''
    assert row['Erkannte Entscheidungsperson']==row['Relevante Entscheidungsperson']=='false'
    assert row['Sent count']=='3' and row['Do not contact']=='true' and row['Reason']=='Existing unsubscribe'
    assert read_table(path,'Unternehmen')[0][0]['P1-Kontakte']=='0'
    assert read_table(path,'Companies')[0][0]['Relevant decision-makers']=='0'
    proof=next(r for r in read_table(path,'Quellen')[0] if r['Feld']=='operational.role_status_review')
    assert proof['Quell-URL / Referenz']==state['role_check']['reference']
    assert proof['Nachweisklassifikation']=='operational_role_review_not_new_published_position'
    assert any(r['Field']=='operational.role_status_review' for r in read_table(path,'Sources')[0])
    assert (d,state)==before


def test_current_review_of_a_different_position_does_not_manufacture_fresh_old_title_proof(renderer):
    from app.exporting import _export_people
    from app.decision_roles import decorate_person
    p=person('Nora Beispiel',titles=['CEO']);p.update(company_id='A',person_id='OFFLINE-position-change')
    d=data([decorate_person(p,[{'name':'OFFLINE IT','taxonomy':['it_consultant']}])])
    review={'status':'current','reference':'https://fixture.example.org/new-role',
            'role_checked_at':'2026-11-20T12:00:00+00:00','checked_title':'CTO',
            'checked_person_id':p['person_id'],'checked_company_id':'A'}
    states={('A',p['person_id']):{'role_check':review}}
    # renderer installs the canonical source DTO stub; invocation then exercises
    # actual effective-role copying and normalization used by the workbook.
    path=renderer([{'company_id':'A','outcome':'qualified','data':d}],outreach_states=states)
    projected=_export_people(d,'A',states)[0]
    assert not projected.get('role_checks'),'A human check of CTO cannot become a fresh check of the frozen CEO title.'
    row=read_table(path,'Kontakte')[0][0]
    assert row['Position']=='CEO' and row['Erfasst am']==p['collected']
    assert not any(r['Feld']=='manual_role_check' for r in read_table(path,'Quellen')[0])


def test_review_company_generated_person_keeps_full_named_pattern_proofs_in_both_source_sheets(renderer):
    target=decorated('Olivia Beispiel','CEO',priority='P1',category='executive_leadership',role='chief_executive')
    examples=[pattern_example('Paula Muster','pmuster@fixture.example.org'),
              pattern_example('Rita Adler','radler@fixture.example.org')]
    details={'email':'obeispiel@fixture.example.org','pattern':'first_initial_last','domain':'fixture.example.org',
             'status':'generated_unverified','supporting_people_count':2,'evidence_level':'multiple_named_examples',
             'evidence':examples,'target_affiliation_evidence':copy.deepcopy(target['evidence'])}
    state={'email':details['email'],'generate':True,'origin':'generated_pattern','kind':'individual_business',
           'email_status':'generated_unverified','sent_count':3,'do_not_contact':True,'reason':'Existing unsubscribe',
           'pattern_evidence':details,'pattern_review':{'status':'generated_unverified','supporting_people_count':2}}
    path=renderer([{'company_id':'A','outcome':'needs_review','data':data([target])}],
                  outreach_states={('A','olivia beispiel'):state})
    assert read_table(path,'Kontakte')[0]==read_table(path,'Companies')[0]==[]
    legacy=next(r for r in read_table(path,'Contacts')[0] if r['Entity type']=='person')
    assert legacy['Generate']=='true' and legacy['Email']==details['email']
    assert legacy['Email pattern']=='first_initial_last' and legacy['Recorded pattern support count']=='2'
    assert legacy['Individual email source URL']==''
    assert legacy['Sent count']=='3' and legacy['Do not contact']=='true'
    german=read_table(path,'Quellen')[0];english=read_table(path,'Sources')[0]
    review=next(r for r in german if r['Feld']=='generated_pattern.review')
    assert 'first_initial_last' in review['Veröffentlichter Wert']
    for ex in examples:
        own=[r for r in german if r['Feld']=='generated_pattern.supporting_example' and ex['name'] in r['Veröffentlichter Wert']]
        assert len(own)==1 and own[0]['Person']==target['name']
        assert ex['email'] in own[0]['Veröffentlichter Wert'] and own[0]['Quell-URL / Referenz']==ex['source_url']
        assert own[0]['Abgerufen am']==ex['collected_at']
        assert any(r['Field']=='generated_pattern.supporting_example.evidence' and ex['email'] in r['Value']
                   and r['Source URL / reference']==ex['source_url'] and r['Retrieved at']==ex['collected_at'] for r in english)
    assert not any(r['Feld']=='roles.email' and details['email'] in r['Veröffentlichter Wert'] for r in german)


def test_assisting_an_executive_or_owner_does_not_establish_that_office_in_company_summaries(renderer):
    people=[person('Paula Beispiel',titles=['Assistenz der Geschäftsführung']),
            person('Quinn Muster',titles=['Assistentin des Geschäftsführers']),
            person('Rita Adler',titles=['Executive Assistant to CEO']),
            person('Sven Probe',titles=['Assistant to Head of Marketing']),
            person('Tina Test',titles=['Assistant to Owner']),
            person('Ute Quelle',titles=['Geschäftsführerin','CEO'])]
    for index,p in enumerate(people):p['person_id']='OFFLINE-assistant-boundary-'+str(index)
    path=renderer([{'company_id':'A','outcome':'qualified','data':data(people)}])
    company=read_table(path,'Companies')[0][0]
    for column in ('Management (actual titles)','Managing directors (explicit title)','CEO (explicit title only)'):
        assert {r['name'] for r in json.loads(company[column] or '[]')}=={'Ute Quelle'}
    assert company['Owner / shareholder entities']==''


@pytest.mark.parametrize('outcome',['qualified','needs_review'])
def test_undated_person_source_never_borrows_the_company_collection_date(renderer,outcome):
    d=data();role={'name':'Vera Beispiel','title':'CEO','entity_type':'person',
                   'email':'vera@fixture.example.org','source_url':SOURCE,'collected':None}
    d['roles']=[role]
    d['evidence'] += [
        {'field':'roles','value':copy.deepcopy(role),'url':SOURCE,'retrieved':None,
         'context':'Vera Beispiel CEO','method':'OFFLINE original undated person source'},
        {'field':'roles.email','value':role['email'],'url':SOURCE,'retrieved':None,
         'context':'Vera Beispiel vera@fixture.example.org','method':'OFFLINE original undated named contact'}]
    d['profile_rules']=[{'name':'OFFLINE IT','taxonomy':['it_consultant']}]
    canonical=source_people(d,'A');assert len(canonical)==1
    p=canonical[0]
    assert p['collected'] is None and p['priority'] is None
    assert not p.get('email') and p['email_classification']!='publicly_attributed_work_email'
    d['_test_people']=canonical;before=copy.deepcopy(d)
    path=renderer([{'company_id':'A','outcome':outcome,'data':d}])
    if outcome=='qualified':
        row=read_table(path,'Kontakte')[0][0]
        assert row['Erfasst am']==row['Priorität']==row['E-Mail']==row['Generate']==''
        assert read_table(path,'Unternehmen')[0][0]['Erfasst am']==d['collected']
    legacy=next(r for r in read_table(path,'Contacts')[0] if r['Entity type']=='person')
    assert legacy['Person collected at']==legacy['Priority']==legacy['Email']==legacy['Generate']==''
    review=[r for r in read_table(path,'Prüfung erforderlich')[0] if r['Person']=='Vera Beispiel']
    assert review and all(r['Erfasst am']=='' for r in review)
    assert d==before
