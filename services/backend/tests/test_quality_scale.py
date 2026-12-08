import copy
import pytest
from app.extraction import extract
from app.quality import flags,quality_metrics,phone_key
from app.candidates import priority_details,priority,website_info
from app.privacy import scrub,fingerprint
from app.config import settings
from .fixtures import CANDIDATE,PROFILE,CRAWL


def parse(html):
    return extract(CANDIDATE,{'pages':[{'url':'https://fixture.example.org/impressum','html':html}]},[PROFILE],['GmbH'])


def test_same_block_labelled_address_and_central_nonstandard_mailbox():
    d=parse('<p>Test Nordstern GmbH</p><div>Adresse: Kurfürstendamm 11 10719 Berlin Deutschland Telefonnummer: +49 30 1234567</div><p>Email: <a href="mailto:konnekt@fixture.example.org">konnekt@fixture.example.org</a></p><p>IT-Beratung</p>')
    assert d['registered_address']=='Kurfürstendamm 11, 10719 Berlin'
    assert next(c for c in d['contacts'] if c['kind']=='email')['association']=='company'


def test_offices_are_not_a_service_area_and_coverage_claim_survives():
    d=parse('<p>Test Nordstern GmbH</p><p>Offices in Frankfurt, München und Berlin - für unsere Kunden sind wir uneingeschränkt tätig</p><p>Wir betreuen unsere Kunden bundesweit.</p>')
    assert d['service_areas']==['Wir betreuen unsere Kunden bundesweit.']


def test_phone_formats_deduplicate_without_collapsing_support_extension():
    d=parse('<p>Test Nordstern GmbH</p><a href="tel:+4930123450">Zentrale</a><p>Telefon: +49 (0) 30 123450</p><p>Telefon: 0049 30 123450</p><a href="tel:+49301234550">Support</a>')
    assert len([c for c in d['contacts'] if c['kind']=='phone'])==2
    assert phone_key('030 123450')==phone_key('+49 (0) 30 123450')==phone_key('0049 30 123450')


def test_contact_metrics_distinguish_managers_owners_and_person_emails():
    d=extract(CANDIDATE,CRAWL,[PROFILE],['GmbH & Co. KG'])
    d['roles']=[{'name':'Anna Beispiel','title':'Geschäftsführerin','entity_type':'person','email':'anna@fixture.example.org','phone':None}]
    f=flags(d)
    assert f['management_names'] and f['management_email'] and f['person_business_email']
    assert not f['explicit_owners'] and f['verified_service_categories']
    d['roles'].append({'name':'Bert Muster','title':'Founder','entity_type':'person','email':None,'phone':None})
    assert not flags(d)['explicit_owners']
    d['roles'].append({'name':'Example Holding GmbH','title':'Gesellschafter','entity_type':'organisation','email':None,'phone':None})
    assert not flags(d)['explicit_owners']
    d['evidence'].append({'field':'roles','value':copy.deepcopy(d['roles'][-1]),'url':'https://fixture.example.org/impressum',
                          'retrieved':'2026-11-20T10:00:00+00:00','method':'Published shareholder statement',
                          'context':'Gesellschafter: Example Holding GmbH'})
    assert flags(d)['explicit_owners']


def test_metrics_denominator_and_unknown_are_explicit():
    d=extract(CANDIDATE,CRAWL,[PROFILE],['GmbH & Co. KG'])
    q=quality_metrics([{'outcome':'qualified','data':d},{'outcome':'needs_review','data':d}])
    assert q['qualified']==1 and q['counts']['telephone']==1 and q['percentages']['telephone']==100
    assert quality_metrics([])['percentages']['telephone'] is None
    missing=flags({'roles':[],'contacts':[{'kind':'email','value':'jobs@example.org','association':'company'}],'profiles':['IT consulting']})
    assert not missing['general_email'] and not missing['usable_contact'] and not missing['verified_service_categories']


def test_priority_keyword_agreement_geography_cache_clues_are_not_qualification():
    c={**copy.deepcopy(CANDIDATE),'name':'Test IT-Beratung IT consulting','taxonomy':{'primary':'it_consultant'}}
    base=priority_details(c,[PROFILE])
    c['discovery_records']=[{**c,'source_adapter':'overture'},{**c,'source_adapter':'osm'}]
    c['cache_hint']={'identity':True,'profile':True,'collected':'2026-01-01'}
    improved=priority_details(c,[PROFILE])
    assert improved['score']>base['score'] and improved['signals']['source_agreement']==10
    assert improved['signals']['profile_keywords']==12
    assert extract(c,{'pages':[]},[PROFILE],['GmbH'])['outcome']=='needs_review'
    missing={**c,'source_id':'missing','websites':[]}
    assert priority(c,[PROFILE])<priority(missing,[PROFILE])


def test_non_company_urls_rejected_without_hiding_candidate():
    c={**CANDIDATE,'websites':['https://www.linkedin.com/company/example','https://fixture.example.org/']}
    usable,rejected=website_info(c)
    assert usable==['https://fixture.example.org/'] and len(rejected)==1
    assert c['websites'][0].startswith('https://www.linkedin')


def test_phone_suppression_removes_duplicate_format_evidence(monkeypatch):
    monkeypatch.setattr(settings,'session_secret','offline-test-secret-which-is-at-least-32-chars')
    d={'contacts':[{'kind':'phone','value':'030 123450','association':'company'}],
       'evidence':[{'field':'contacts','value':{'kind':'phone','value':'+49 (0) 30 123450'},'context':'Telephone'},
                   {'field':'registered_address','value':'Teststraße 1','context':'Teststraße 1. Telephone: 0049 30 123450'}]}
    redacted=scrub(d,{fingerprint(phone_key('030 123450'))})
    assert redacted['contacts']==[] and redacted['evidence']==[]


def test_insurer_in_legal_notice_is_not_the_researched_company():
    html='<h1>Test Nordstern</h1><p>IT-Beratung</p><h2>Berufshaftpflichtversicherung</h2><p>Fiktive Versicherung AG</p>'
    d=parse(html)
    assert d['outcome']=='needs_review' and d['legal_name'] is None and d['legal_form'] is None
    assert 'trading name' in d['entity_attribution_reason']
    assert any(x.get('unattributed_legal_name')=='Fiktive Versicherung AG' for x in d['entity_diagnostics'])


def test_management_title_suffix_is_not_a_person_and_name_is_parsed():
    d=parse('<p>Test Nordstern GmbH</p><p>IT-Beratung</p><h2>VERTRETUNGSBERECHTIGTER GESCHÄFTSFÜHRER</h2><p>Vertreten durch den Geschäftsführer: Anna Beispiel</p>')
    assert any(r['name']=='Anna Beispiel' for r in d['roles'])
    assert not any(r['name']=='ER GESCHÄFTSFÜHRER' for r in d['roles'])


def test_branch_legal_notice_requires_operator_attribution():
    c={**CANDIDATE,'websites':['https://fixture.example.org/standorte/berlin/']}
    d=extract(c,{'pages':[{'url':'https://fixture.example.org/impressum','html':'<p>Test Nordstern AG</p><p>IT-Beratung</p>'}]},[PROFILE],['AG'])
    assert d['outcome']=='needs_review' and d['legal_name'] is None
    assert 'local branch/subsidiary' in d['entity_attribution_reason']


def test_explicit_structured_brand_operator_relationship_is_evidence():
    import json
    c={**CANDIDATE,'name':'Nordstern Marke'}
    obj={'@type':'Organization','name':'Nordstern Marke','legalName':'Fiktiver Betreiber GmbH'}
    html='<script type="application/ld+json">'+json.dumps(obj)+'</script><p>Nordstern Marke</p><p>Fiktiver Betreiber GmbH</p><p>IT-Beratung</p>'
    d=extract(c,{'pages':[{'url':'https://fixture.example.org/impressum','html':html}]},[PROFILE],['GmbH'])
    assert d['legal_name']=='Fiktiver Betreiber GmbH' and d.get('explicit_operator_relationship')
    assert not d.get('entity_attribution_reason')


@pytest.mark.parametrize('name',['Test Nordstern GmbH & CO. KG','Test Nordstern Gmbh & Co. Kg','Test Nordstern GMBH & CO. KG','Test Nordstern gmbh & co. kg'])
def test_compound_legal_form_recognition_ignores_typographic_case(name):
    from app.extraction import legal_form
    assert legal_form(name)=='GmbH & Co. KG'
    d=parse('<p>'+name+'</p><p>IT-Beratung</p>')
    assert d['legal_form']=='GmbH & Co. KG'


def test_impressum_provider_credit_is_not_a_company_name():
    d=parse('<h1>Test Nordstern</h1><p>IT-Beratung</p><p>Dieses Impressum wurde erstellt und wird laufend aktualisiert durch die Beispielrecht AG</p>')
    assert d['legal_name'] is None and d['outcome']=='needs_review'
