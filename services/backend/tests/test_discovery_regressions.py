"""Offline, fictional facts reproducing formats observed in the real controls."""
import copy
from scrapy import Request
from scrapy.http import HtmlResponse
from shapely.geometry import box,mapping
from app.extraction import extract,EXTRACTOR_VERSION
from app.qualification import requalify
from app.crawler import CompanySpider,link_priority
from .fixtures import CANDIDATE,PROFILE


def extract_html(html,candidate=None,geography=None):
    return extract(candidate or CANDIDATE,{'pages':[{'url':'https://fixture.example.org/impressum','html':html}]},[PROFILE],['GmbH','UG (haftungsbeschränkt)'],geography)


def test_inline_text_head_title_and_spaced_register_number():
    d=extract_html('<head><title>Impressum - Test Nordstern GmbH</title></head><body><p>Test <strong>Nordstern GmbH</strong></p><p>Teststraße 1<br>D-01001 Teststadt</p><p>IT‑Beratung</p><p>AG Teststadt, HR B 67 460 B</p><p>Geschäftsführung: <strong>Anna Beispiel</strong>, Bert Muster</p></body>')
    assert d['legal_name']=='Test Nordstern GmbH'
    assert (d['register_court'],d['register_type'],d['register_number'])==('Teststadt','HRB','67460B')
    assert {r['name'] for r in d['roles']}=={'Anna Beispiel','Bert Muster'}
    assert d['profiles'] and any(e['field']=='profiles' for e in d['evidence'])
    assert d['outcome']=='qualified' and d['extractor_version']==EXTRACTOR_VERSION


def test_comments_are_not_visible_company_names_or_second_operators():
    d=extract_html('<!-- TYPO3SEARCH_begin --><h6>Impressum</h6><p>Test Nordstern GmbH</p><p>HRB 67 460, Amtsgericht Teststadt</p><p>Geschäftsführung: Anna Beispiel</p><footer><h6>Kontakt</h6><p>Test Nordstern GmbH</p></footer>')
    assert d['legal_name']=='Test Nordstern GmbH' and d['register_number']=='67460'
    assert d['roles'][0]['name']=='Anna Beispiel'
    assert not d['entity_diagnostics'][0]['multiple_operators']


def test_contextual_consulting_requires_technology_and_advice_in_same_service_card():
    c={**CANDIDATE,'name':'Test Nordstern GmbH'}
    def run(content):return extract(c,{'pages':[{'url':'https://fixture.example.org/services/','html':content},{'url':'https://fixture.example.org/impressum','html':'<p>Test Nordstern GmbH</p>'}]},[PROFILE],['GmbH'])
    d=run('<article><h2>Softwarearchitektur</h2><p>Analyse und Beratung bei Ihren Software-Projekten.</p></article>')
    # PROFILE contains IT-Beratung; technical/advisory evidence remains explicit.
    assert d['outcome']=='qualified'
    assert any(e['method']=='explicit technology and advisory terms in same visible service block' for e in d['evidence'])
    assert run('<p>Wir entwickeln Software.</p><p>Unsere andere Marke bietet Beratung bei Möbeln.</p>')['outcome']=='needs_review'
    assert run('<article>Wir entwickeln Software. Buchen Sie ein unverbindliches Beratungsgespräch.</article>')['outcome']=='needs_review'
    assert run('<article>IT-Support für Ihr Unternehmen. Kontaktieren Sie uns für eine kostenlose Beratung.</article>')['outcome']=='needs_review'
    assert run('<p>Schöne Möbel mit Beratung.</p>')['outcome']=='needs_review'


def test_consulting_in_company_brand_is_not_a_service_claim():
    c={**CANDIDATE,'name':'Nordstern Consulting GmbH'}
    d=extract(c,{'pages':[{'url':'https://fixture.example.org/','html':'<article>Nordstern Consulting ist Ihr Partner für IT-Systeme und Software.</article>'},{'url':'https://fixture.example.org/impressum','html':'<p>Nordstern Consulting GmbH</p>'}]},[PROFILE],['GmbH'])
    assert d['outcome']=='needs_review' and not d['profiles']


def test_independent_template_markers_flag_source_without_claiming_registry_failure():
    d=extract_html('<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p><p>Musterstraße 123<br>10115 Berlin</p><p>Registergericht: Amtsgericht Berlin HRB 123456</p><p>Telefon: +49 30 12345678</p>')
    assert d['outcome']=='needs_review' and d['conflicts']
    assert d['registration_status']=='published_on_website'


def test_bare_register_number_and_actual_representative_titles_are_preserved():
    d=extract_html('<h1>Test Nordstern GmbH</h1><p>Handelsregister: 74154</p><p>Registergericht: Amtsgericht Teststadt</p><h2>Vertreten durch:</h2><p>Anna Beispiel,<br>Bert Muster</p>')
    assert d['register_number']=='74154' and d['register_type'] is None
    assert {(r['name'],r['title']) for r in d['roles']}=={('Anna Beispiel','Vertreten durch'),('Bert Muster','Vertreten durch')}
    assert all(r['title']!='CEO' for r in d['roles'])


def test_compact_legal_article_company_phone_is_never_representatives_direct_phone():
    d=extract_html('<article><h1>Test Nordstern GmbH</h1><p>HRB 74154</p><p>Vertreten durch:</p><p>Anna Beispiel &amp; Bert Muster</p><h2>Kontakt</h2><p>Telefon: +49 30 809972-0</p><a href="mailto:office-manager@fixture.example.org">office-manager@fixture.example.org</a></article>')
    assert len(d['roles'])==2
    assert all(r['phone'] is None and r['email'] is None for r in d['roles'])
    assert any(c['kind']=='phone' and c['association']=='company' for c in d['contacts'])


def test_person_email_stays_person_contact_with_explicit_card():
    d=extract(CANDIDATE,{'pages':[{'url':'https://fixture.example.org/impressum','html':'<p>Test Nordstern GmbH</p><p>Geschäftsführung: Anna Beispiel</p>'},{'url':'https://fixture.example.org/contact','html':'<div><h3>Anna Beispiel</h3><a href="mailto:anna@fixture.example.org">anna@fixture.example.org</a></div><footer><a href="mailto:info@fixture.example.org">Zentrale</a></footer>'}]},[PROFILE],['GmbH'])
    assert d['roles'][0]['email']=='anna@fixture.example.org'
    assert all(c['value']!='anna@fixture.example.org' for c in d['contacts'])
    assert any(c['value']=='info@fixture.example.org' for c in d['contacts'])


def test_german_operator_separate_from_swiss_operator_and_contacts():
    c={**CANDIDATE,'name':'Nordstern Deutschland GmbH'}
    d=extract_html('<h2>Nordstern Schweiz GmbH</h2><p>Handelsregister Zug</p><p>Geschäftsführer: Roman Beispiel</p><p>Telefon: +41 41 1234567</p><h2>Nordstern Deutschland GmbH</h2><p>HR B 44 126, Amtsgericht Teststadt</p><p>Geschäftsführung: Anna Beispiel, Bert Muster</p><p>Teststraße 1<br>01001 Teststadt</p><p>Telefon: +49 30 123456</p><h2>Datenschutz</h2><p>IT-Beratung</p><footer><h3>Nordstern Deutschland GmbH</h3><p>Anderer Weg 1<br>01001 Teststadt</p><h3>Nordstern Schweiz GmbH</h3></footer>',c)
    assert d['legal_name']=='Nordstern Deutschland GmbH' and d['register_number']=='44126'
    assert {r['name'] for r in d['roles']}=={'Anna Beispiel','Bert Muster'}
    assert all('+41' not in item['value'] for item in d['contacts'])
    assert d['registered_address'].startswith('Teststraße 1')


def test_organisation_shareholders_are_not_people_and_ug_not_rejected_by_haftung_word():
    d=extract_html('<h1>Test Nordstern UG (haftungsbeschränkt)</h1><p>IT-Beratung</p><p>Gesellschafter: Land Berlin, Handwerkskammer Berlin</p>')
    assert d['legal_form']=='UG (haftungsbeschränkt)'
    assert all(r['entity_type']=='organisation' for r in d['roles'])


def test_plain_legal_address_qualifies_csv_and_cache_uses_same_rules():
    c={**CANDIDATE,'source_adapter':'csv','coordinates':None,'geographic_match':False}
    config={'geometry':mapping(box(13,52,14,53)),'areas':[{'id':'municipality:0001','name':'Teststadt','same_name_count':1}],'profiles':[PROFILE],'legal_forms':['GmbH']}
    d=extract_html('<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p><p>Teststraße 1<br>01001 Teststadt</p>',c,config)
    assert d['geographic_match'] and d['outcome']=='qualified'
    assert requalify(d,c,config)['outcome']=='qualified'
    assert requalify(d,{**c,'operating_status':'permanently_closed'},config)['outcome']=='excluded'
    cfg=copy.deepcopy(config);cfg['areas'][0]['name']='Elsewhere'
    assert requalify(d,c,cfg)['outcome']=='needs_review'


def test_frontier_can_prioritise_later_legal_notice_and_avoids_unrelated_management_links():
    assert link_priority('https://consulting.example.org/blog/product-management','News')==0
    assert link_priority('https://consulting.example.org/random','Random')==0
    assert link_priority('https://consulting.example.org/ueber-uns','Über uns')>link_priority('https://consulting.example.org/de/services/','Leistungen')
    spider=CompanySpider('https://fixture.example.org/',6,'/tmp/test-unused.json')
    home=HtmlResponse(spider.url,body=b'<a href="/contact">Kontakt</a><a href="/services/">Services</a><a href="/blog/management">Management</a>',encoding='utf-8',request=Request(spider.url))
    first=list(spider.parse(home));assert first[0].url.endswith('/impressum')
    missing=HtmlResponse(first[0].url,status=404,request=first[0])
    contact=list(spider.parse(missing))[0];assert contact.url.endswith('/contact')
    response=HtmlResponse(contact.url,body=b'<a href="/legal/company">Impressum</a>',encoding='utf-8',request=contact)
    legal=list(spider.parse(response))[0];assert legal.url.endswith('/legal/company')


def test_request_budget_and_counts_are_shared_between_http_and_https_handlers(monkeypatch):
    from types import SimpleNamespace
    import pytest
    from app.crawler import SafeHandler
    from app.network import FetchDenied
    class Stats:
        def __init__(self):self.values={}
        def get_value(self,key):return self.values.get(key)
        def set_value(self,key,value):self.values[key]=value
    stats=Stats()
    settings=SimpleNamespace(getint=lambda key:2,get=lambda key:None)
    crawler=SimpleNamespace(settings=settings,stats=stats)
    http,https=SafeHandler(crawler),SafeHandler(crawler)
    monkeypatch.setattr('app.crawler.fetch_once',lambda *args:(200,{},b'x'))
    http.fetch('http://fixture.example.org/');https.fetch('https://fixture.example.org/')
    assert stats.get_value('actual_requests')==2 and stats.get_value('response_bytes')==2
    with pytest.raises(FetchDenied,match='request budget'):http.fetch('http://fixture.example.org/third')
