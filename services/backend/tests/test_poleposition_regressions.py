"""Fictional, generic regressions. No company/domain special case in production."""
import copy
import json
from app.extraction import extract
from app.jobs import merge_offices
from app.quality import flags
from app.privacy import scrub,fingerprint
from app.config import settings
from .fixtures import CANDIDATE,PROFILE


def parse(html,url='https://fixture.example.org/impressum'):
    return extract(CANDIDATE,{'pages':[{'url':url,'html':html,'retrieved':'2026-01-01T00:00:00+00:00'}],'attempted':True},[PROFILE],['GmbH'])


def test_parenthetical_managing_shareholder_role_is_explicit_not_a_percentage():
    d=parse('<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p><p>Vertreten durch:</p><p>Anna Beispiel (geschäftsführende Gesellschafterin)</p>')
    assert len(d['roles'])==1
    r=d['roles'][0]
    assert r['name']=='Anna Beispiel' and r['title']=='Vertreten durch (geschäftsführende Gesellschafterin)'
    assert flags(d)['director_names'] and flags(d)['explicit_owners']
    assert r['email'] is None and not any(k in r for k in ('percentage','shares','shareholding'))


def test_email_uri_is_decoded_and_generic_email_is_never_a_director_email(monkeypatch):
    html='<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p><p>Geschäftsführerin: Anna Beispiel</p><a href="mailto:%20eMail@fixture.example.org">eMail@fixture.example.org</a>'
    d=parse(html)
    assert d['contacts']==[{'kind':'email','value':'eMail@fixture.example.org','association':'company'}]
    assert flags(d)['general_email'] and not flags(d)['management_email']
    monkeypatch.setattr(settings,'session_secret','offline-test-secret-which-is-at-least-32-chars')
    redacted=scrub(d,{fingerprint('%20eMail@fixture.example.org')})
    assert not redacted['contacts'] and 'eMail@fixture.example.org' not in json.dumps(redacted)


def test_mismatched_mail_link_is_preserved_without_silent_company_attribution():
    d=parse('<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p><a href="mailto:%20info@other.example.org">E-Mail: eMail@fixture.example.org</a>')
    assert d['outcome']=='needs_review'
    assert any(c['value']=='info@other.example.org' and c['association']=='conflicting_link_target' for c in d['contacts'])
    assert any(c['value']=='eMail@fixture.example.org' and c['association']=='company' for c in d['contacts'])
    assert any(c['field']=='contacts.email' for c in d['conflicts'])


def test_insurance_address_is_not_an_office():
    d=parse('<h1>Test Nordstern GmbH</h1><p>Teststraße 1</p><p>10115 Berlin</p><p>IT-Beratung</p><h2>Angaben zur Betriebs- und Berufs\u00adhaftpflichtversicherung</h2><p>Beispiel Versicherungs-Aktiengesellschaft</p><p>Versicherungsstraße 20</p><p>80331 München</p><h2>Kontakt aufnehmen</h2><a href="mailto:info@fixture.example.org">info@fixture.example.org</a>')
    assert d['registered_address']=='Teststraße 1, 10115 Berlin'
    assert not any(l.get('locality')=='München' for l in d['locations'])
    assert flags(d)['general_email']


def test_embedded_legal_block_does_not_turn_job_titles_into_ceos():
    d=parse('<h1>About us</h1><h2>CEO</h2><p>Customer Example</p><p>Community Managerin</p><h2>Impressum</h2><h3>Test Nordstern GmbH</h3><p>Registergericht: AG Berlin</p><p>HRB 98765</p><p>Geschäftsführerin: Anna Beispiel</p><p>IT-Beratung</p>',url='https://fixture.example.org/ueber-uns/')
    assert [r['name'] for r in d['roles']]==['Anna Beispiel']
    assert d['register_court']=='Berlin'
    d=parse('<h1>About us</h1><section><h2>Impressum</h2><h3>Test Nordstern GmbH</h3><p>Registergericht: AG Berlin</p><p>HRB 98765</p><p>Geschäftsführerin: Anna Beispiel</p></section><section><h2>FAQ</h2><p>CEO</p><p>Customer Example</p><p>Community Managerin</p></section><p>IT-Beratung</p>',url='https://fixture.example.org/ueber-uns/')
    assert [r['name'] for r in d['roles']]==['Anna Beispiel']


def test_two_legal_pages_preserve_conflicting_names_and_older_addresses():
    pages=[{'url':'https://fixture.example.org/impressum','html':'<p>Test Nordstern GmbH</p><p>Teststraße 1</p><p>10115 Berlin</p><p>HRB 98765</p><p>Registergericht: AG Berlin</p><p>IT-Beratung</p>'},
           {'url':'https://fixture.example.org/ueber-uns','html':'<h2>Impressum</h2><p>Test Nordstern Beratung GmbH</p><p>Altstraße 9</p><p>10117 Berlin</p><p>HRB 98765</p><p>Registergericht: AG Berlin</p>'}]
    d=extract(CANDIDATE,{'pages':pages,'attempted':True},[PROFILE],['GmbH'])
    assert d['outcome']=='needs_review' and d['legal_name'] is None and d['registered_address'] is None
    assert {p['value'] for p in d['published_legal_names']}=={'Test Nordstern GmbH','Test Nordstern Beratung GmbH'}
    assert len(d['published_legal_addresses'])==2 and len({p['url'] for p in d['published_legal_addresses']})==2


def test_cross_domain_same_register_keeps_conflicts_and_equivalent_addresses():
    a=parse('<p>Test Nordstern GmbH</p><p>Teststraße 1</p><p>10115 Berlin</p><p>HRB 98765</p><p>Registergericht: AG Berlin</p><p>IT-Beratung</p>')
    b=parse('<p>Test Nordstern Beratung GmbH</p><p>Teststraße 1</p><p>10115 Berlin</p><p>HRB 98765</p><p>Registergericht: AG Berlin</p><p>IT-Beratung</p>',url='https://another.example.org/impressum')
    merged=merge_offices(a,b)
    assert merged['outcome']=='needs_review' and merged['legal_name'] is None
    assert len({p['url'] for p in merged['published_legal_names']})==2
    same=copy.deepcopy(a)
    for e in same['evidence']:
        if e['field']=='registered_address':e['value']='Teststr. 1, D-10115 Berlin, Deutschland'
    same['registered_address']='Teststr. 1, D-10115 Berlin, Deutschland';same.pop('published_legal_addresses',None)
    assert merge_offices(a,same)['outcome']=='qualified'
    a['contacts']=[{'kind':'email','value':'info@fixture.example.org','association':'company'}]
    b['contacts']=[{'kind':'email','value':'service@fixture.example.org','association':'company'}]
    a['services']=['IT-Beratung'];b['services']=['IT consulting']
    merged=merge_offices(a,b)
    assert {c['value'] for c in merged['contacts']}=={'info@fixture.example.org','service@fixture.example.org'}
    assert set(merged['services'])=={'IT-Beratung','IT consulting'}
    b['profile_rules']=[{**PROFILE,'name':'Other unselected profile'}]
    assert merge_offices(a,b)['services']==['IT consulting']
