"""Fictional controls for actual national-pilot source defects; no network."""
import copy
import pytest
from app.decision_makers import decision_makers_for, person_name
from app.extraction import extract

DATE='2026-11-20T15:00:00+00:00'
PROFILE={'name':'Marketing agencies & services','taxonomy':['marketing_agency'],'keywords':['Marketingberatung'],'exclusions':[]}
CANDIDATE={'source_id':'fictional-national-source','name':'Nordstern GmbH','websites':['https://nordstern.example/'],
           'addresses':[{'locality':'Berlin','country':'DE'}],'coordinates':[13.4,52.5],'sources':[]}
LEGAL='''<h1>Nordstern GmbH</h1><p>Kanalstraße11<br>10115 Berlin</p>
<p>Amtsgericht Berlin HRB57891</p><p>Marketingberatung</p>'''


def extraction(extra='', legal_extra=''):
    crawl={'pages':[{'url':'https://nordstern.example/impressum','retrieved':DATE,'html':LEGAL+legal_extra},
                    {'url':'https://nordstern.example/team','retrieved':DATE,'html':extra}],
           'page_count':2,'attempted':True}
    return extract(CANDIDATE,crawl,[PROFILE],['GmbH'])


def retained(context):
    url='https://nordstern.example/impressum'
    return {'website':'https://nordstern.example/','legal_name':'Nordstern GmbH','legal_form':'GmbH',
            'identity_match':True,'legal_notice_urls':[url],'roles':[],'conflicts':[],
            'evidence':[{'field':'legal_name','value':'Nordstern GmbH','url':url,'retrieved':DATE,'context':'Nordstern GmbH'},
                        {'field':'identity_match','value':True,'url':url,'retrieved':DATE,'context':context}]}


def test_retained_excerpt_terminal_partial_surname_is_never_a_complete_person():
    assert decision_makers_for(retained('Nordstern GmbH Geschäftsführer Jürgen Must')) == []
    people=decision_makers_for(retained('Nordstern GmbH Geschäftsführer Jürgen Muster Kontakt Telefon03012398765'))
    assert [p['name'] for p in people] == ['Jürgen Muster']


@pytest.mark.parametrize('label',['Projektbeispiel NORD','Project Example NORTH','Case Study FALKEN','Referenzprojekt WEISS'])
def test_document_and_project_headings_are_not_humans(label):
    assert person_name(label) is None
    data=extraction('<section><h3>'+label+'</h3><p>Schulung</p></section>')
    assert not data['decision_makers']


def test_form_option_cannot_borrow_name_heading_from_unrelated_container():
    data=extraction('<section><form><label>Schulung</label><input type="checkbox"><h3>Anna Beispiel</h3></form></section>')
    assert not data['decision_makers']


def test_bounded_staff_sibling_is_preserved_beside_a_contact_form():
    data=extraction('<article class="person"><h3>Anna Beispiel</h3><p>Geschäftsführerin</p></article>'
                    '<form><input><label>Schulung</label></form>')
    assert [(p['name'],p['priority']) for p in data['decision_makers']]==[('Anna Beispiel','P1')]


def test_standalone_provider_heading_is_not_a_legal_name_prefix():
    data=extract(CANDIDATE,{'pages':[{'url':'https://nordstern.example/impressum','retrieved':DATE,
                 'html':'<div><strong>Dienstanbieter</strong> Nordstern GmbH</div><p>Marketingberatung</p>'}]},[PROFILE],['GmbH'])
    assert data['legal_name']=='Nordstern GmbH'


def test_table_provider_header_is_not_legal_company_name():
    data=extract(CANDIDATE,{'pages':[{'url':'https://nordstern.example/impressum','retrieved':DATE,
                 'html':'<table><tr><th>Dienstanbieter</th><td>Nordstern GmbH</td></tr></table><p>Marketingberatung</p>'}]},[PROFILE],['GmbH'])
    assert data['legal_name']=='Nordstern GmbH'
    assert data['legal_name_structure_corrections'][0]['legal_name']=='Nordstern GmbH'


def test_provider_word_inside_actual_company_name_is_not_silently_removed():
    candidate={**CANDIDATE,'name':'Dienstanbieter Nordstern GmbH'}
    data=extract(candidate,{'pages':[{'url':'https://nordstern.example/impressum','retrieved':DATE,
                 'html':'<p>Dienstanbieter Nordstern GmbH</p><p>Marketingberatung</p>'}]},[PROFILE],['GmbH'])
    assert data['legal_name']=='Dienstanbieter Nordstern GmbH'


def test_explicit_authorized_director_typographic_variant_keeps_full_person_name():
    data=extraction(legal_extra='<h3>Vertretungsberechtiger Geschäftsführer</h3><p>Jürgen Muster</p>')
    assert [p['name'] for p in data['decision_makers']]==['Jürgen Muster']
    assert data['decision_makers'][0]['priority']=='P1'


def test_published_academic_qualification_does_not_hide_director():
    data=extraction(legal_extra='<p>Geschäftsführer Dipl. Inf. (FH) Jürgen Muster</p>')
    assert len(data['decision_makers'])==1
    assert data['decision_makers'][0]['name'].endswith('Jürgen Muster')
    assert data['decision_makers'][0]['priority']=='P1'


def test_current_biography_establishes_office_only_at_explicit_researched_company():
    data=extraction('<article><h3>Dr. Sven Beispiel</h3><p>Er studierte in Berlin. Seit1998 ist er '
                    'geschäftsführender Gesellschafter der Nordstern GmbH und leitet Beratungsprojekte.</p></article>'
                    '<article><h3>Christian Muster</h3><p>Seit2007 ist Christian Muster auch Partner und Geschäftsführer '
                    'der Nordstern GmbH.</p></article>')
    assert {p['name'] for p in data['decision_makers']}=={'Dr. Sven Beispiel','Christian Muster'}
    assert all(p['priority']=='P1' and p['email'] is None for p in data['decision_makers'])


def test_historical_or_other_company_biography_does_not_establish_current_office():
    data=extraction('<article><h3>Anna Beispiel</h3><p>Von2001bis2010 war sie Geschäftsführerin der Nordstern GmbH.</p></article>'
                    '<article><h3>Felix Muster</h3><p>Seit2007 ist er Geschäftsführer der Andere GmbH.</p></article>')
    assert not data['decision_makers']


def test_adjacent_name_and_bio_grid_never_joins_the_whole_management_row():
    data=extraction('<div class="row"><div><div>Dr. Sven Beispiel</div></div><div><p>Sven Beispiel studierte in Berlin.</p>'
                    '<p>Seit1998 ist er geschäftsführender Gesellschafter der Nordstern GmbH.</p></div>'
                    '<div><div>Anna Muster</div></div><div><p>Anna Muster studierte in Bonn.</p>'
                    '<p>Bis2010 war sie Geschäftsführerin der Andere GmbH.</p></div></div>')
    assert {p['name'] for p in data['decision_makers']}=={'Dr. Sven Beispiel'}


def test_performance_account_manager_published_title_is_preserved_and_deduplicated():
    card='<article class="person"><h3>Nina Beispiel</h3><p>Performance Account Manager</p></article>'
    data=extraction(card+card)
    assert len(data['decision_makers'])==1
    person=data['decision_makers'][0]
    assert person['title']=='Performance Account Manager' and person['priority']=='P3'
    assert person['email'] is None


def test_company_merge_cannot_resurrect_old_partial_name_or_project_heading():
    from app.jobs import merge_offices
    old=retained('Nordstern GmbH Geschäftsführer Jürgen Must')
    old['roles']=[{'name':'Projektbeispiel NORD','title':'Schulung','entity_type':'person'}]
    old['evidence'].append({'field':'roles','value':copy.deepcopy(old['roles'][0]),'url':'https://nordstern.example/kontakt',
                            'retrieved':DATE,'context':'Schulung Projektbeispiel NORD','method':'bounded first-party leadership card'})
    before=copy.deepcopy(old)
    fresh=extraction(legal_extra='<p>Geschäftsführer Jürgen Muster</p>')
    merged=merge_offices(old,fresh,merge_people=True)
    assert old==before
    assert {p['name'] for p in decision_makers_for(merged)}=={'Jürgen Muster'}
    assert any('Jürgen Must' in str(e) for e in merged['evidence'])
    assert any('Projektbeispiel NORD' in str(e) for e in merged['evidence'])


@pytest.mark.parametrize('name,title,retained_field', [('Projektbeispiel NORD','Schulung',False),
                                                     ('Jürgen Must','Geschäftsführer',True)])
def test_stale_contact_metadata_cannot_restore_nonperson_or_truncated_retained_identity(name,title,retained_field):
    from app.decision_roles import decorate_person,decision_maker_eligible
    role={'name':name,'title':title,'entity_type':'person'}
    proof={'field':'roles','value':role,'url':'https://nordstern.example/impressum','retrieved':DATE,
           'context':'Nordstern GmbH '+title+' '+name,'method':'bounded first-party leadership card'}
    if retained_field:proof.update(method='retained first-party legal context: explicit management label',retained_source_field='identity_match')
    person={'name':name,'company_id':'company-a','person_id':'retained-person','title':title,'titles':[title],
            'evidence':[proof],'conflicts':[],'sent_count':3,'do_not_contact':True}
    before=copy.deepcopy(person)
    result=decorate_person(person,[PROFILE])
    assert not result['is_decision_maker'] and not decision_maker_eligible(person,[PROFILE])
    assert result['priority'] is None and result['business_profile_relevance']['status']=='unknown'
    assert person==before and result['sent_count']==3 and result['do_not_contact'] is True


def provider_data():
    return extract(CANDIDATE,{'pages':[{'url':'https://nordstern.example/impressum','retrieved':DATE,
        'html':'<table><tr><th>Dienstanbieter</th><td>Nordstern GmbH</td></tr></table><p>Marketingberatung</p>'}]},[PROFILE],['GmbH'])


def old_prefix_claim(date=DATE,url='https://nordstern.example/impressum'):
    return {'legal_name':'Dienstanbieter Nordstern GmbH','published_legal_names':[],
        'evidence':[{'field':'legal_name','value':'Dienstanbieter Nordstern GmbH','url':url,
                     'retrieved':date,'context':'Dienstanbieter Nordstern GmbH','method':'DOM rules'}]}


def test_same_capture_computed_provider_prefix_is_explicitly_superseded_not_deleted():
    from app.jobs import merge_offices
    old=old_prefix_claim();before=copy.deepcopy(old)
    merged=merge_offices(old,provider_data())
    assert old==before
    assert merged['legal_name']=='Nordstern GmbH'
    assert not any(c.get('field')=='legal_name' for c in merged['conflicts'])
    prior=next(c for c in merged['published_legal_names'] if c['value']=='Dienstanbieter Nordstern GmbH')
    assert prior['superseded_extraction_claim']['corrected_value']=='Nordstern GmbH'
    assert any(e.get('value')=='Dienstanbieter Nordstern GmbH' for e in merged['evidence'])


def test_established_parse_correction_survives_future_merge_without_a_new_header_marker():
    from app.jobs import merge_offices
    corrected=merge_offices(old_prefix_claim(),provider_data())
    later=extraction(legal_extra='<p>Geschäftsführer Anna Beispiel</p>')
    for proof in later['evidence']:
        if proof.get('url','').startswith('https://nordstern.example/'):
            proof['retrieved']='2026-11-21T15:00:00+00:00'
    later['legal_name_structure_corrections']=[]
    merged=merge_offices(corrected,later)
    assert merged['legal_name']=='Nordstern GmbH'
    assert not any(c.get('field')=='legal_name' for c in merged['conflicts'])
    assert any(c.get('superseded_extraction_claim') for c in merged['published_legal_names'])


@pytest.mark.parametrize('change',[{'date':'2026-11-19T15:00:00+00:00'},
                                  {'url':'https://nordstern.example/other-legal-notice'}])
def test_provider_prefix_on_different_publication_date_or_url_remains_conflicting(change):
    from app.jobs import merge_offices
    merged=merge_offices(old_prefix_claim(**change),provider_data())
    assert merged['legal_name'] is None
    assert any(c.get('field')=='legal_name' for c in merged['conflicts'])


def test_unrelated_legal_name_or_manual_conflict_is_never_silently_resolved():
    from app.jobs import merge_offices
    old=old_prefix_claim();old['evidence'][0]['value']='Andere GmbH'
    old['conflicts']=[{'field':'legal_name','context':'Independent unresolved source conflict','method':'manual review'}]
    merged=merge_offices(old,provider_data())
    assert merged['legal_name'] is None
    assert any(c.get('method')=='manual review' for c in merged['conflicts'])
