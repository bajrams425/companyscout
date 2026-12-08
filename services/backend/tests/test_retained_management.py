"""Immutable recovery from fictional, already collected publication evidence."""
import copy

import pytest

from app.decision_makers import decision_makers_for, person_name
from app.email_suggestions import suggest_email_patterns


URL='https://company.example/impressum'
DATE='2026-11-20T00:10:00+01:00'
LEGAL='Nordstern GmbH'


def proof(field,value,context,url=URL):
    return {'field':field,'value':value,'context':context,'url':url,'retrieved':DATE,'method':'DOM rules'}


def retained(names='Anna Beispiel und Felix Stern',title='Vertreten durch die Geschäftsführerinnen und Geschäftsführer'):
    return {'website':'https://www.company.example/','legal_name':LEGAL,'legal_form':'GmbH','identity_match':True,
            'legal_notice_urls':[URL],'roles':[],'contacts':[{'kind':'email','value':'info@company.example','association':'company'}],
            'evidence':[proof('legal_name',LEGAL,LEGAL),proof('identity_match',True,
                LEGAL+' Beispielstraße 11 30159 Hannover '+title+' '+names+' Kontakt Telefon 0511 123456')],
            'conflicts':[],'entity_diagnostics':[]}


def contact(data,name='Felix Stern',email='felix@company.example',title='Geschäftsführer',url='https://company.example/leistungen/beratung',context=None):
    value={'kind':'email','value':email,'association':'unattributed_business_contact'}
    data['contacts'].append(value.copy())
    data['evidence'].append(proof('contacts',value,context or name+' '+title+' '+email+' +49 151 123 45 678',url))
    return data


def test_plural_legal_directors_and_named_contact_are_recovered_without_mutation():
    data=contact(retained());before=copy.deepcopy(data)
    people=decision_makers_for(data,'company-a')
    assert data==before
    assert {p['name'] for p in people}=={'Anna Beispiel','Felix Stern'}
    anna=next(p for p in people if p['name']=='Anna Beispiel')
    felix=next(p for p in people if p['name']=='Felix Stern')
    assert anna['email'] is None and anna['email_classification']=='generic_company_email'
    assert anna['title']=='Vertreten durch die Geschäftsführerinnen und Geschäftsführer'
    assert felix['email']=='felix@company.example' and felix['email_classification']=='publicly_attributed_work_email'
    assert felix['position_source_url']==URL
    assert felix['email_source_url']=='https://company.example/leistungen/beratung'
    assert felix['phone'] is None
    assert all(e['retrieved']==DATE and e['retained_source_field'] in ('identity_match','contacts') for e in felix['evidence'])
    assert all('retained' in e['method'] for e in felix['evidence'])
    assert not any('Inhaber' in title or 'Owner' in title or 'CEO' in title for p in people for title in p['titles'])
    result=suggest_email_patterns(anna,people,company_id='company-a',known_people=people)
    assert result['status']=='generated_unverified' and result['preferred']['email']=='anna@company.example'
    assert result['preferred']['generate'] is True and result['preferred']['evidence_level']=='low_evidence'
    assert result['preferred']['evidence'][0]['name']=='Felix Stern'


def test_hyphen_only_literal_requires_legal_label_and_name_boundaries_stay_unknown():
    data=retained('Karl-Heinz-Beispiel',title='Geschäftsführer:')
    data['evidence'][1]['context']=LEGAL+' Geschäftsführer: Karl-Heinz-Beispiel Braunstraße 6a 30159 Hannover Tel.: 0511 123456'
    person=decision_makers_for(data,'company-a')[0]
    assert person['name']=='Karl-Heinz-Beispiel' and person['title']=='Geschäftsführer'
    assert person['email'] is None and person_name('Karl-Heinz-Beispiel') is None
    result=suggest_email_patterns(person,[],company_id='company-a')
    assert result['preferred'] is None and result['reasons'][0]['code']=='middle_or_compound_name_requires_review'
    no_proof=copy.deepcopy(data);no_proof['evidence']=no_proof['evidence'][:1]
    no_proof['roles']=[{'name':'Karl-Heinz-Beispiel','title':'Geschäftsführer','entity_type':'person'}]
    assert decision_makers_for(no_proof)==[]


def test_comma_directors_with_nested_legal_suffix_alias_are_not_separate_operators():
    data=retained('Daniel Beispiel, Simon Beispiel',title='Geschäftsführung')
    data['legal_name']='Nordstern. Digitale Beratung GmbH'
    for entry in data['evidence']:
        entry['context']=entry['context'].replace(LEGAL,data['legal_name'])
    data['evidence'][0]['value']=data['legal_name']
    data['evidence'][1]['context']=data['evidence'][1]['context'].replace(' Kontakt Telefon 0511 123456',' Registereintragungen Amtsgericht Hannover, HRB 111111')
    data['entity_diagnostics']=[{'url':URL,'multiple_operators':True,'selected':data['legal_name'],
                                'published_names':['Digitale Beratung GmbH',data['legal_name']]}]
    before=copy.deepcopy(data)
    assert {p['name'] for p in decision_makers_for(data)}=={'Daniel Beispiel','Simon Beispiel'}
    assert data==before
    data['entity_diagnostics'][0]['published_names'].append('Fremde Beratung GmbH')
    assert decision_makers_for(data)==[]


@pytest.mark.parametrize('change',["missing_identity","wrong_host","missing_date","missing_legal_name","other_operator","general_partner","identity_conflict","independent_alias"])
def test_retained_legal_recovery_fails_closed_without_own_operator_evidence(change):
    data=contact(retained())
    if change=='missing_identity':data['identity_match']=False
    elif change=='wrong_host':data['evidence'][1]['url']='https://outside.example/impressum'
    elif change=='missing_date':data['evidence'][1].pop('retrieved')
    elif change=='missing_legal_name':data['evidence']=data['evidence'][1:]
    elif change=='other_operator':data['entity_diagnostics']=[{'multiple_operators':True,'selected':LEGAL,'published_names':[LEGAL,'Other GmbH']}]
    elif change=='general_partner':data['legal_form']='GmbH & Co. KG'
    elif change=='identity_conflict':data['conflicts']=[{'field':'legal_identity'}]
    else:
        data['entity_diagnostics']=[{'multiple_operators':True,'selected':LEGAL,'published_names':[LEGAL,'GmbH']}]
        data['evidence'][1]['context']+=' Andere GmbH'
    assert decision_makers_for(data)==[]


@pytest.mark.parametrize('context',[
    'Kundenstimme: Felix Stern Geschäftsführer felix@company.example +49 151 1234567',
    'Unser Kunde Felix Stern Geschäftsführer felix@company.example',
    'Felix Stern Geschäftsführer privat E-Mail felix@company.example',
    'Felix Stern ehemaliger Geschäftsführer felix@company.example',
    'Felix Stern Geschäftsführer felix@company.example Anna Beispiel Geschäftsführerin anna@company.example',
    'Felix Stern und Anna Beispiel Geschäftsführer felix@company.example',
])
def test_customer_private_former_and_multi_person_contact_fragments_are_not_promoted(context):
    people=decision_makers_for(contact(retained(),context=context))
    assert len(people)==2 and all(p['email'] is None for p in people)


@pytest.mark.parametrize(('name','email','url'),[
    ('Unbekannt Muster','unbekannt@company.example','https://company.example/team'),
    ('Felix Stern','info@company.example','https://company.example/team'),
    ('Felix Stern','felix@outside.example','https://company.example/team'),
    ('Felix Stern','felix@company.example','https://outside.example/team'),
])
def test_contact_requires_corroborated_named_director_individual_exact_domain_and_own_page(name,email,url):
    people=decision_makers_for(contact(retained(),name,email,url=url))
    assert len(people)==2 and all(p['email'] is None for p in people)


def test_shared_mailbox_between_legal_managers_remains_review_not_individual():
    data=contact(retained(),'Felix Stern','gemeinsam@company.example')
    contact(data,'Anna Beispiel','gemeinsam@company.example',title='Geschäftsführerin')
    people=decision_makers_for(data)
    assert len(people)==2 and all(p['email'] is None and p['email_classification']=='needs_verification' for p in people)
    assert all(any(c['field']=='email' for c in p['conflicts']) for p in people)


@pytest.mark.parametrize('former',['Ehemalige','ehemals','früher','frühere','früherer','frueher'])
def test_legal_page_quote_or_former_director_is_not_current_management(former):
    data=retained()
    data['evidence'][1]['context']=LEGAL+' Kundenstimme: Geschäftsführer: Anna Beispiel Kontakt'
    assert decision_makers_for(data)==[]
    data['evidence'][1]['context']=LEGAL+' '+former+' Geschäftsführung Anna Beispiel Kontakt'
    assert decision_makers_for(data)==[]


def test_conflicting_retained_mailto_target_is_not_promoted():
    data=contact(retained());other=copy.deepcopy(data['evidence'][-1])
    other['value']['value']='other@company.example';other['value']['association']='conflicting_link_target'
    data['evidence'].append(other)
    assert all(p['email'] is None for p in decision_makers_for(data))


def test_newer_canonical_legal_capture_replaces_recovered_director_list_without_rewriting_history():
    data=contact(retained())
    old=copy.deepcopy(data)
    newer='2026-11-20T01:10:00+01:00'
    canonical_alias='http://www.company.example/impressum/'
    for field,value,context in [('legal_name',LEGAL,LEGAL),('identity_match',True,LEGAL+' Geschäftsführung Birte Beispiel Kontakt')]:
        entry=proof(field,value,context,canonical_alias);entry['retrieved']=newer;data['evidence'].append(entry)
    before=copy.deepcopy(data)
    people=decision_makers_for(data)
    assert {p['name'] for p in people}=={'Birte Beispiel'}
    assert people[0]['collected']==newer and people[0]['position_source_url']==canonical_alias
    assert not any('former' in str(p).lower() for p in people)
    assert data==before and data['evidence'][:len(old['evidence'])]==old['evidence']


def test_newer_legal_page_capture_without_retained_role_context_prevents_old_claim_recovery():
    data=retained()
    data['crawl']={'page_manifest':[{'url':URL+'/','retrieved':'2026-11-20T01:10:00+01:00'}]}
    assert decision_makers_for(data)==[]


def test_capture_chronology_compares_timezones_and_is_per_source_page():
    data=contact(retained())
    # This is older in absolute time despite a later local clock reading.
    old=proof('identity_match',True,LEGAL+' Geschäftsführung Other Beispiel Kontakt')
    old['retrieved']='2026-11-20T00:40:00+02:00'
    data['evidence'].append(old)
    data['crawl']={'page_manifest':[{'url':'https://company.example/contact','retrieved':'2026-11-20T02:00:00+01:00'}]}
    assert {p['name'] for p in decision_makers_for(data)}=={'Anna Beispiel','Felix Stern'}


def test_newer_contact_capture_without_personal_email_does_not_restore_an_old_email():
    data=contact(retained())
    data['crawl']={'page_manifest':[{'url':data['evidence'][-1]['url'],'retrieved':'2026-11-20T01:10:00+01:00'}]}
    people=decision_makers_for(data)
    assert {p['name'] for p in people}=={'Anna Beispiel','Felix Stern'}
    assert all(p['email'] is None for p in people)
