"""Fictional bilingual positions and profile evidence; no mailbox/network."""
import copy
import pytest
from datetime import datetime,timezone
from pydantic import ValidationError
from app.decision_makers import decision_makers_for,category_for,person_name,_legal_literal_name
from app.decision_roles import decorate_person,decision_maker_eligible,decision_rank,explicit_owner_title,normalized_role_claims
from app.extraction import extract
from app.schemas import ProfileInput
from app.crawler import link_priority
from .fixtures import CANDIDATE,PROFILE
from .test_executive_contacts import card

DATE='2026-11-20T10:00:00+00:00'
MARKETING={'name':'Marketing agencies & services','taxonomy':['marketing_agency'],'keywords':['Marketingberatung'],'exclusions':[]}
INDUSTRIAL={'name':'Industrial & engineering consulting','taxonomy':['manufacturing_and_industrial_consultant'],'keywords':['Ingenieurberatung'],'exclusions':[]}


def person(title,*,context=None):
    role={'name':'Anna Beispiel','title':title,'entity_type':'person'}
    return {'company_id':'fixture-company','person_id':'fixture-person','name':role['name'],'title':title,'titles':[title],
            'evidence':[{'field':'roles','value':role,'url':'https://fixture.example.org/team/','retrieved':DATE,'context':context or 'Anna Beispiel '+title}], 'conflicts':[]}


@pytest.mark.parametrize('title,role,priority',[
 ('Geschäftsführerin','managing_director','P1'),('Geschaeftsfuehrerin','managing_director','P1'),('Geschäftsleitung','executive_management','P1'),('Managing Director','managing_director','P1'),('CEO','chief_executive','P1'),
 ('Chief Technology Officer','chief_technology','P1'),('Owner','explicit_owner','P1'),('Inhaberin','explicit_owner','P1'),('Vorstand','executive_board','P1'),('Managing Partner','managing_partner','P1'),
 ('Vertriebsleiterin','head_of_sales','P2'),('Head of Sales','head_of_sales','P2'),('Sales Director','head_of_sales','P2'),
 ('Marketingleiter','head_of_marketing','P2'),('Marketing-Leiterin','head_of_marketing','P2'),('Director of Marketing','head_of_marketing','P2'),
 ('IT-Leiter','head_of_it','P2'),('IT Director','head_of_it','P2'),('Head of IT','head_of_it','P2'),
 ('Betriebsleiter','head_of_operations','P2'),('Director of Operations','head_of_operations','P2'),('Entwicklungsleiterin','head_of_engineering','P2'),('Technical Director','head_of_engineering','P2'),
 ('Head of Production','head_of_production','P2'),('Produktionsleiter','head_of_production','P2'),('Head of Digital Transformation','head_of_digital_transformation','P2'),
 ('Head of Consulting','head_of_consulting','P2'),('Leiter Consulting','head_of_consulting','P2'),('Business Development Director','business_development_director','P2'),('Department Director','department_director','P2'),
 ('Business Development Manager','business_development_manager','P3'),('Marketing Manager','marketing_manager','P3'),('Digital Transformation Manager','digital_transformation_manager','P3'),('IT Manager','it_manager','P3'),('Sales Manager','sales_manager','P3'),('Engineering Manager','engineering_manager','P3'),
 ('IT-Support','it_support_specialist','P3'),('Consulting/Entwicklung','consulting_specialist','P3'),('Art Direction','creative_design_specialist','P3'),('Junior Marketing Management','marketing_specialist','P3'),('Web Development & Operations','software_development_specialist','P3'),
])
def test_explicit_bilingual_positions_normalize_without_changing_actual_title(title,role,priority):
    result=decorate_person(person(title),[MARKETING,PROFILE,INDUSTRIAL])
    assert result['title']==title and result['titles']==[title]
    assert role in result['normalized_roles'] and result['priority']==priority and result['is_decision_maker']


def test_profile_ranking_prefers_explicit_functional_match_not_email_completeness():
    cmo=person('CMO');cto={**person('CTO'),'name':'Bert Muster','person_id':'bert'}
    # Keep the role source's person name consistent in the second fixture.
    cto['evidence'][0]['value']['name']='Bert Muster'
    a=[decorate_person(p,[MARKETING]) for p in (cto,cmo)]
    b=[decorate_person(p,[PROFILE]) for p in (cto,cmo)]
    assert sorted(a,key=decision_rank)[0]['title']=='CMO'
    assert sorted(b,key=decision_rank)[0]['title']=='CTO'
    assert all(p['is_relevant_decision_maker'] for p in a+b) # global executive eligibility
    cmo['email']='guessed@fixture.example.org'
    assert decorate_person(cmo,[MARKETING])['business_profile_relevance']['score']==100


def test_profile_mapping_does_not_change_role_or_infer_department_authority():
    sales=person('Art Direction')
    marketing=decorate_person(sales,[MARKETING]);it=decorate_person(sales,[PROFILE])
    assert marketing['priority']=='P3' and marketing['is_relevant_decision_maker']
    assert it['priority']=='P3' and it['business_profile_relevance']['status']=='not_relevant' and not it['is_relevant_decision_maker']
    assert category_for('Art Direction')=='professional_specialist'


@pytest.mark.parametrize('title',['Product Owner','Process Owner','Service Owner','System Owner','Platform Owner','Data Owner','Business Owner','Product-Owner'])
def test_functional_ownership_never_becomes_company_equity(title):
    assert not explicit_owner_title(title)
    result=decorate_person(person(title),[PROFILE])
    assert result['priority']!='P1' and 'explicit_owner' not in result['normalized_roles']
    assert category_for(title)=='functional_specialist'


@pytest.mark.parametrize('title',['Executive Assistant to the CEO','Assistenz der Geschäftsführung','Assistentin des Geschäftsführers','Assistant to Head of Marketing','Assistant to CEO & CFO','Personal Assistant to Owner','Assistenz der Inhaberin'])
def test_assistance_reporting_lines_are_not_the_persons_own_offices(title):
    assert not normalized_role_claims(title) and not explicit_owner_title(title)
    assert category_for(title)=='assistant_role'
    actual=decorate_person(person(title),[MARKETING,PROFILE])
    assert actual['priority'] is None and not actual['is_decision_maker']


def test_separately_published_operational_office_survives_an_assistance_clause():
    a=decorate_person(person('Managing Director / Executive Assistant to CEO'),[PROFILE])
    assert a['priority']=='P1' and a['normalized_roles']==['managing_director']
    b=decorate_person(person('Assistenz der Geschäftsführung / Marketing Manager'),[MARKETING])
    assert b['priority']=='P3' and b['normalized_roles']==['marketing_manager']
    c=decorate_person(person('CEO & Executive Assistant to Head of Marketing'),[MARKETING])
    assert c['priority']=='P1' and c['normalized_roles']==['chief_executive']


def test_combined_real_ownership_is_separate_and_supervisory_or_founder_not_promoted():
    assert explicit_owner_title('Product Owner / Inhaber') and explicit_owner_title('Gesellschafterin')
    for title in ('Founder','Gesellschafter','Supervisory Board Member','Aufsichtsratsvorsitzender'):
        assert not decorate_person(person(title),[PROFILE])['is_decision_maker']
    owner=decorate_person(person('Owner / CEO'),[PROFILE]);assert owner['priority']=='P1' and owner['is_relevant_decision_maker']


def test_missing_former_or_conflicting_affiliation_cannot_be_rescued_by_priority_flag():
    for update in ({'evidence':[]},{'current_role':'former'},{'conflicts':[{'field':'company_relationship','context':'unresolved entity'}]}):
        value={**person('Head of IT'),**update,'is_relevant_decision_maker':True,'priority':'P1'}
        result=decorate_person(value,[PROFILE]);assert result['priority'] is None and not decision_maker_eligible(value,[PROFILE])


def test_generic_project_manager_needs_published_profile_specialization():
    generic=decorate_person(person('Project Manager'),[PROFILE]);assert generic['is_decision_maker'] and not generic['is_relevant_decision_maker']
    assert generic['business_profile_relevance']['status']=='unknown' and generic['business_profile_relevance']['score'] is None
    explicit=decorate_person(person('Project Manager',context='Anna Beispiel Project Manager: Software- und Cloudprojekte'),[PROFILE]);assert explicit['is_relevant_decision_maker']
    marketing=decorate_person(person('Project Manager',context='Anna Beispiel Project Manager: Werbekampagnen und Kommunikation'),[MARKETING]);assert marketing['is_relevant_decision_maker']


def test_configured_weights_validate_and_reorder_without_profile_side_effects():
    rule={**PROFILE,'decision_role_weights':{'sales_manager':99,'it_manager':10}}
    old=copy.deepcopy(rule)
    a=decorate_person(person('Sales Manager'),[rule]);assert a['business_profile_relevance']['score']==99 and rule==old
    for value in ({'unrecognized_role':90},{'sales_manager':True},{'sales_manager':101},{'sales_manager':-1}):
        with pytest.raises((ValidationError,ValueError)):ProfileInput(name='Test profile',keywords=['IT-Beratung'],taxonomy=['it_consultant'],decision_role_weights=value)
    malformed=decorate_person(person('Sales Manager'),[{**rule,'decision_role_weights':{'invented':100}}]);assert not malformed['is_relevant_decision_maker'] and malformed['business_profile_relevance']['status']=='unknown'


def extracted(content):
    legal='<h1>Test Nordstern GmbH</h1><p>IT-Beratung Marketingberatung</p><p>Amtsgericht Teststadt HRB 67460</p>'
    return extract(copy.deepcopy(CANDIDATE),{'attempted':True,'pages':[{'url':'https://fixture.example.org/impressum','html':legal,'retrieved':DATE},{'url':'https://fixture.example.org/team/','html':content,'retrieved':DATE}]},[PROFILE,MARKETING],['GmbH'])


def test_multiple_seniorities_and_one_person_multiple_titles_preserve_named_email_boundaries():
    data=extracted(card('Anna Beispiel','Geschäftsführerin','anna@fixture.example.org')+card('Bert Muster','Head of IT','info@fixture.example.org')+card('Carla Fiktiv','Sales Manager','carla@fixture.example.org')+card('Carla Fiktiv','Marketing Manager','carla@fixture.example.org'))
    before=copy.deepcopy(data);people=decision_makers_for(data,'fixture-company');assert data==before
    by={p['name']:p for p in people};assert {p['priority'] for p in people}=={'P1','P2','P3'}
    assert by['Bert Muster']['email'] is None and by['Carla Fiktiv']['email']=='carla@fixture.example.org'
    assert set(by['Carla Fiktiv']['titles'])=={'Sales Manager','Marketing Manager'} and len(people)==3
    assert by['Carla Fiktiv']['email_source_url']=='https://fixture.example.org/team/'


def test_same_mailbox_for_different_specialists_is_not_individual_attribution():
    data=extracted(card('Anna Beispiel','Marketing Manager','ambiguous@fixture.example.org')+card('Bert Muster','Sales Manager','ambiguous@fixture.example.org'))
    people=decision_makers_for(data,'fixture-company');assert len(people)==2
    assert all(p['email'] is None and p['email_classification']=='needs_verification' for p in people)
    assert all(p['priority']=='P3' for p in people) # email uncertainty is not role uncertainty


def test_role_text_and_cloud_service_labels_never_become_fictitious_people():
    data=extracted('<article class="team-member"><h3>AWS Consulting</h3><p>Consulting</p></article>'
       '<div><p><strong>ALINA BEISPIEL<br></strong>Final Artwork</p></div>'
       '<div><p><strong>DANIELA MUSTER<br></strong>Art Direction</p></div>')
    people=decision_makers_for(data,'fixture-company')
    assert {p['name'] for p in people}=={'ALINA BEISPIEL','DANIELA MUSTER'}
    assert all(p['priority']=='P3' and p['normalized_role']=='creative_design_specialist' for p in people)
    assert not any('Artwork' in p['name'] or 'Direction' in p['name'] for p in people)


def test_inline_cms_staff_spans_and_literal_middle_dot_functions_are_independent():
    content='<ul><li><img alt="Anna-Marie Beispiel"><span>Anna-Marie Beispiel</span><span>Consulting</span></li><li><span>Kai Muster</span><span>Consulting / Entwicklung</span></li></ul>'
    content+='<article class="custom-person"><h3>Nicole Fiktiv</h3><span>Prokuristin · Vertrieb</span><a href="mailto:nicole@fixture.example.org">Mail</a></article>'
    content+='<article class="custom-person"><h3>Jennifer Nordlicht</h3><span>Support &amp; Vertrieb</span><a href="mailto:jennifer@fixture.example.org">Mail</a></article>'
    content+='<article class="custom-person"><h3>Philipp Beispiel</h3><span>Product One &amp; Product Two · Seminare</span><p>Vertrieb von Software und Kundenschulungen.</p><a href="mailto:philipp@fixture.example.org">Mail</a></article>'
    people={p['name']:p for p in decision_makers_for(extracted(content),'fixture-company')}
    assert set(people)=={'Anna-Marie Beispiel','Kai Muster','Nicole Fiktiv','Jennifer Nordlicht','Philipp Beispiel'}
    assert all(p['priority']=='P3' and p['is_relevant_decision_maker'] for p in people.values())
    assert people['Nicole Fiktiv']['category']=='authorized_signatory' and 'sales_specialist' in people['Nicole Fiktiv']['normalized_roles']
    assert people['Philipp Beispiel']['titles']==['Product One & Product Two · Seminare']
    assert all(people[n]['email'] for n in ('Nicole Fiktiv','Jennifer Nordlicht','Philipp Beispiel'))


def test_published_abbreviated_name_particle_and_parenthesized_owner_preserved():
    data=extracted('<p>Paul v. Beispiel (Inhaber)</p>')
    owner=next(p for p in decision_makers_for(data,'fixture-company') if p['name']=='Paul v. Beispiel')
    assert owner['priority']=='P1' and owner['titles']==['Inhaber'] and owner['normalized_role']=='explicit_owner'


@pytest.mark.parametrize('url,label',[
 ('https://fixture.example.org/departments/sales/team','Vertriebsteam'),('https://fixture.example.org/marketing/contact','Marketing contacts'),
 ('https://fixture.example.org/business-development/people','Business development contacts'),('https://fixture.example.org/events/press-contact','Press contact'),
 ('https://fixture.example.org/staff/anna-beispiel','Biography'),('https://fixture.example.org/contact-cards.pdf','Contact cards'),
])
def test_permitted_first_party_professional_contact_frontier(url,label):assert link_priority(url,label)>0


def test_contact_frontier_keeps_linkedin_product_posts_and_general_events_out():
    assert link_priority('https://www.linkedin.com/in/fictional/','CEO contact')==0
    assert link_priority('https://fixture.example.org/blog/marketing-automation-trends','Marketing automation')==0
    assert link_priority('https://fixture.example.org/events/summer-party','Summer party')==0


def test_offline_reprocessing_preserves_actual_html_document_and_person_dates(monkeypatch):
    import app.extraction as extraction
    processed=datetime(2026,11,20,12,0,tzinfo=timezone.utc)
    monkeypatch.setattr(extraction,'now',lambda:processed)
    old='2026-10-30T10:00:00+00:00';later='2026-11-01T11:00:00Z'
    legal={'url':'https://fixture.example.org/impressum','html':'<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p><p>Amtsgericht Teststadt HRB 67460</p>','retrieved':old}
    staff={'url':'https://fixture.example.org/team/','html':card('Anna Beispiel','IT Manager','anna@fixture.example.org'),'retrieved':old}
    document={'url':'https://fixture.example.org/company.vcf','document_type':'vcard','retrieved':later,'named_contacts':[]}
    data=extract(copy.deepcopy(CANDIDATE),{'attempted':True,'pages':[legal,staff,document]},[PROFILE],['GmbH'])
    assert data['collected']==later and data['processed_at']==processed.isoformat() and data['collection_date_basis']=='latest_dated_source'
    actual=decision_makers_for(data,'fixture-company')[0]
    assert actual['collected']==old and actual['email_source_url']==staff['url']
    assert all(p['retrieved']==old for p in actual['evidence'])
    assert data['evidence'] and not any(p['retrieved']==processed.isoformat() for p in data['evidence'] if p.get('url') in (legal['url'],staff['url']))
    assert legal['retrieved']==old and staff['retrieved']==old and document['retrieved']==later


def test_undated_page_never_inherits_another_pages_or_processing_retrieval_date():
    legal={'url':'https://fixture.example.org/impressum','html':'<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p><p>Amtsgericht Teststadt HRB 67460</p>','retrieved':DATE}
    undated={'url':'https://fixture.example.org/team/','html':card('Anna Beispiel','Sales Manager','anna@fixture.example.org')}
    data=extract(copy.deepcopy(CANDIDATE),{'attempted':True,'pages':[legal,undated]},[PROFILE],['GmbH'])
    person=decision_makers_for(data,'fixture-company')[0]
    assert data['collected']==DATE and person['collected'] is None and not person['is_decision_maker']
    assert not any(p.get('retrieved') for p in data['evidence'] if p.get('url')==undated['url'])


@pytest.mark.parametrize('label',['DE-10825 Berlin','10115 Berlin','COMMERCIAL REGISTER NO.','Commercial Register Number','Registration Number','REGISTER COURT','Registered Office','Commercial-Register-No','Umsatzsteuer-Identifikationsnummer'])
def test_addresses_legal_fields_and_unsplit_legal_fallback_never_become_people(label):
    assert person_name(label) is None and _legal_literal_name(label) is None


def test_address_support_footer_keeps_published_generic_mail_out_of_person_rows():
    data=extracted('<div class="person"><h3>DE-10825 Berlin</h3><span>Support</span><a href="mailto:get@fixture.example.org">get@fixture.example.org</a></div>')
    assert decision_makers_for(data,'fixture-company')==[]
    assert not any(e['field']=='roles.email' for e in data['evidence'])


def test_english_legal_register_heading_terminates_explicit_director_list():
    legal='<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p><p>MANAGING DIRECTORS</p><p>Anna Beispiel</p><p>Bert Muster</p><p>COMMERCIAL REGISTER NO.</p><p>HRB 67460</p>'
    data=extract(copy.deepcopy(CANDIDATE),{'attempted':True,'pages':[{'url':'https://fixture.example.org/impressum','html':legal,'retrieved':DATE}]},[PROFILE],['GmbH'])
    people=decision_makers_for(data,'fixture-company')
    assert {p['name'] for p in people}=={'Anna Beispiel','Bert Muster'}
    assert all(p['priority']=='P1' for p in people)


def grouped_contact(content):
    legal='<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p><p>Geschäftsführerin: Anna Beispiel</p><p>Amtsgericht Teststadt HRB 67460</p><p>Email: get@fixture.example.org</p><h2>Foreign Division AG</h2><p>Geschäftsführer: Bert Muster</p><p>Amtsgericht Foreignstadt HRB 98765</p>'
    return extract(copy.deepcopy(CANDIDATE),{'attempted':True,'pages':[{'url':'https://fixture.example.org/impressum','html':legal,'retrieved':DATE},{'url':'https://fixture.example.org/contact/','html':content,'retrieved':'2026-11-19T10:00:00+00:00'}]},[PROFILE],['GmbH'])


def test_group_mailbox_enrichment_requires_exact_own_legal_role_and_keeps_role_source_separate():
    data=grouped_contact('<article><h3>Anna Beispiel</h3><p>Group Industry Lead / Partner</p><a href="mailto:anna@fixture.example.org">anna@fixture.example.org</a></article><article><h3>Bert Muster</h3><p>Managing Partner</p><a href="mailto:bert@fixture.example.org">bert@fixture.example.org</a></article>')
    assert any(d.get('multiple_operators') for d in data['entity_diagnostics'])
    people=decision_makers_for(data,'fixture-company');assert len(people)==1
    anna=people[0];assert anna['name']=='Anna Beispiel' and anna['email']=='anna@fixture.example.org'
    assert anna['titles']==['Geschäftsführerin'] and anna['position_source_url']=='https://fixture.example.org/impressum'
    assert anna['email_source_url']=='https://fixture.example.org/contact/'
    assert all(e['url']=='https://fixture.example.org/impressum' for e in anna['evidence'] if e['field']=='roles')
    contact_proof=next(e for e in anna['evidence'] if e['field']=='roles.email')
    assert contact_proof['retrieved']=='2026-11-19T10:00:00+00:00' and contact_proof['role_link']['retrieved']==DATE


@pytest.mark.parametrize('extra,email',[
    ('<p>Foreign Division AG</p>','anna@fixture.example.org'),('', 'get@fixture.example.org'),
    ('<p>Our client</p>','anna@fixture.example.org')])
def test_group_cross_page_link_rejects_foreign_contact_cards_and_general_mailbox(extra,email):
    data=grouped_contact('<article><h3>Anna Beispiel</h3><p>Partner</p>'+extra+'<a href="mailto:'+email+'">'+email+'</a></article>')
    anna=next(p for p in decision_makers_for(data,'fixture-company') if p['name']=='Anna Beispiel')
    assert anna['email'] is None
    if email.startswith('get@'):assert any(c.get('value')==email and c.get('association')=='company' for c in data['contacts'])


def test_parenthetical_office_enriches_existing_representation_without_duplicate_but_keeps_other_office():
    legal='<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p><p>Vertreten durch:</p><article class="person"><h3>Anna Beispiel (geschäftsführende Gesellschafterin)</h3><a href="mailto:anna@fixture.example.org">anna@fixture.example.org</a></article>'
    pages=[{'url':'https://fixture.example.org/impressum','html':legal,'retrieved':DATE},
           {'url':'https://fixture.example.org/team/','html':card('Anna Beispiel','CTO','anna@fixture.example.org'),'retrieved':DATE}]
    data=extract(copy.deepcopy(CANDIDATE),{'attempted':True,'pages':pages},[PROFILE],['GmbH'])
    assert len(data['roles'])==2
    assert {r['title'] for r in data['roles']}=={'Vertreten durch (geschäftsführende Gesellschafterin)','CTO'}
    person=decision_makers_for(data,'fixture-company')[0]
    assert person['name']=='Anna Beispiel' and person['email']=='anna@fixture.example.org'
    assert set(person['titles'])=={'Vertreten durch (geschäftsführende Gesellschafterin)','CTO'}
    assert any(e['field']=='roles.email' and e['url']=='https://fixture.example.org/impressum' and e['retrieved']==DATE for e in person['evidence'])
