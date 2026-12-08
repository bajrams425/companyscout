import copy
import json
from datetime import datetime,timezone
from types import SimpleNamespace
from shapely.geometry import box,mapping
import pytest
from app.extraction import extract
from app.qualification import requalify
from app.quality import flags,phone_key,phone_available
from app.assessment import assessment,assessment_metrics,presented
from app.benchmark import read_table,records,compare,relation,judgments
from app.exporting import workbook
from .fixtures import CANDIDATE,CRAWL,PROFILE


def parse(html):
    # This is a dated fictional publication. Omitting its date must no longer
    # manufacture a current retrieval timestamp during offline reprocessing.
    return extract(CANDIDATE,{'pages':[{'url':'https://fixture.example.org/impressum','html':html,'retrieved':'2026-01-01T00:00:00+00:00'}],'attempted':True},[PROFILE],['GmbH'])


@pytest.mark.parametrize('change,allowed,expected',[
    ('closed',['GmbH & Co. KG'],'excluded'),
    ('exclusion',['GmbH & Co. KG'],'excluded'),
    ('known_disallowed',['GmbH'],'excluded'),
    ('unknown_form',['GmbH'],'needs_review'),
    ('profile_missing',['GmbH & Co. KG'],'needs_review'),
    ('geography_missing',['GmbH & Co. KG'],'needs_review'),
    ('identity_conflict',['GmbH & Co. KG'],'needs_review'),
    ('all_evidenced',['GmbH & Co. KG'],'qualified'),
])
def test_exclusion_vs_uncertainty_matrix(change,allowed,expected):
    c=copy.deepcopy(CANDIDATE);crawl=copy.deepcopy(CRAWL)
    if change=='closed':c['operating_status']='permanently_closed'
    if change=='exclusion':crawl['pages'][0]['html']+='<p>Personalvermittlung</p>'
    if change=='unknown_form':crawl['pages'][0]['html']='<p>Test Nordstern</p><p>IT-Beratung</p>'
    if change=='profile_missing':crawl['pages'][0]['html']=crawl['pages'][0]['html'].replace('IT-Beratung und IT consulting','Bürobedarf')
    if change=='geography_missing':c.update(coordinates=None,geographic_match=False)
    if change=='identity_conflict':c['name']='Fremde Musterfirma'
    assert extract(c,crawl,[PROFILE],allowed)['outcome']==expected


@pytest.mark.parametrize('skip,status',[
    ('website_limit','not_assessed_budget'),('missing_website','not_assessed_no_website'),('rejected_url','not_assessed_rejected_url')])
def test_unattempted_candidates_have_no_failed_evidence_checks(skip,status):
    c=copy.deepcopy(CANDIDATE)
    if skip=='missing_website':c['websites']=[]
    if skip=='rejected_url':c['websites']=['https://www.linkedin.com/company/test']
    d=extract(c,{'pages':[],'attempted':False,'skip_reason':skip},[PROFILE],['GmbH'])
    assert d['outcome']=='needs_review' and assessment(d)['status']==status
    assert len(d['reasons'])==1
    assert not any('legal form' in r or 'Impressum' in r or 'profile' in r for r in d['reasons'])
    legacy=copy.deepcopy(d);legacy['reasons']+=['No Impressum/legal notice fetched within the crawl limits.']
    assert len(presented(legacy)['reasons'])==1 and len(legacy['reasons'])==2


def test_unicode_phone_extensions_are_complete_and_fax_not_borrowed():
    d=parse('<p>Test Nordstern GmbH</p><p>IT-Beratung</p><p>Tel.: +49 (0) 40 – 589 757 0</p><p>Fax: +49 (0)40 – 589 757 96</p>')
    phones=[c['value'] for c in d['contacts'] if c['kind']=='phone']
    assert len(phones)==1 and phone_key(phones[0])=='+49405897570'


def test_published_telephone_uri_decoding_dedup_and_suppression(monkeypatch):
    from app.privacy import scrub,fingerprint
    from app.config import settings
    d=parse('<p>Test Nordstern GmbH</p><p>IT-Beratung</p><a href="tel:+49%20(0)%2030%20233%20211%20760">Zentrale</a><p>Telefon: +49 (0) 30 233 211 760</p>')
    phones=[c for c in d['contacts'] if c['kind']=='phone']
    assert len(phones)==1 and phones[0]['value']=='+49 (0) 30 233 211 760'
    assert phone_available(phones[0]['value']) and not phone_available('+49 (0) 40')
    assert not phone_available('call 030 1234567')
    assert any(e.get('value',{}).get('published_uri_value') for e in d['evidence'] if e.get('field')=='contacts')
    monkeypatch.setattr(settings,'session_secret','offline-test-secret-which-is-at-least-32-chars')
    redacted=scrub(d,{fingerprint(phone_key(phones[0]['value']))})
    assert redacted['contacts']==[] and '233' not in json.dumps(redacted)
    legacy=scrub(d,{fingerprint('+49%20(0)%2030%20233%20211%20760')})
    assert legacy['contacts']==[] and '233' not in json.dumps(legacy)


def test_retained_contact_normalisation_requires_actual_source_proof():
    from app.qualification import normalise_retained_facts
    d={'contacts':[{'kind':'phone','value':'+49%2030%201234567','association':'company'}]}
    normalise_retained_facts(d)
    assert not d['contacts'] and d['field_warnings']
    d=parse('<p>Test Nordstern GmbH</p><p>IT-Beratung</p><p>Amtsgericht Berlin-Charlottenburg unter HRB 93818 B</p>')
    assert d['register_court']=='Berlin-Charlottenburg'
    d=parse('<p>Test Nordstern GmbH</p><a href="tel:%20+4915678517717">Zentrale</a><p>IT-Beratung</p>')
    assert d['contacts']==[{'kind':'phone','value':'+4915678517717','association':'company'}]


def test_explicit_joint_shareholders_and_management_heading_names():
    d=parse('<p>Test Nordstern GmbH</p><p>IT-Beratung</p><p>Vertreten durch</p><p>Die vertretungsberechtigten Gesellschafter Anna Beispiel und Bert Muster</p>')
    assert {r['name'] for r in d['roles']}=={'Anna Beispiel','Bert Muster'}
    assert flags(d)['explicit_owners'] and not flags(d)['director_names']
    d=parse('<p>Test Nordstern GmbH</p><p>Geschäftsführung</p><p>Anna Beispiel</p><p>Bert Muster</p><h2>Rechtliche Angaben</h2><p>IT-Beratung</p>')
    assert {r['name'] for r in d['roles']}=={'Anna Beispiel','Bert Muster'}
    old=copy.deepcopy(d);old['roles'].append({'name':'Rechtliche Angaben','entity_type':'person','title':'Geschäftsführung'})
    fixed=requalify(old,CANDIDATE,{'profiles':[PROFILE],'legal_forms':['GmbH'],'geometry':mapping(box(13,52,14,53))})
    assert not any(r['name']=='Rechtliche Angaben' for r in fixed['roles'])


def test_cms_timestamp_is_not_a_legal_name_prefix():
    d=parse('<div>Impressum Max Autor 2017-09-11T12:41:51+00:00 Test Nordstern GmbH</div><p>IT-Beratung</p>')
    assert d['legal_name']=='Test Nordstern GmbH'


def test_split_representation_heading_and_published_plain_central_email():
    d=parse('<p>Test Nordstern GmbH</p><p>Vertreten durch die Geschäftsführung:</p><p>Anna Beispiel und Bert Muster</p><p>Email: get@fixture.example.org</p><p>IT-Beratung</p>')
    assert len(d['roles'])==2 and flags(d)['director_names'] and flags(d)['general_email']
    assert not flags(d)['owner_business_email']


def test_usable_contact_does_not_mean_url_unattributed_phone_or_owner_inference():
    assert not flags({'website':'https://fixture.example.org'})['usable_contact']
    assert not flags({'contacts':[{'kind':'phone','value':'0301234567','association':'unattributed_business_contact'}]})['usable_contact']
    for title in ('Founder','Kontoinhaber','Geschäftsführer','Vertreten durch'):
        f=flags({'roles':[{'name':'Anna Beispiel','entity_type':'person','title':title,'email':None}]})
        assert not f['explicit_owners'] and not f['owner_business_email']
    owner={'name':'Anna Beispiel','entity_type':'person','title':'Gesellschafterin','email':'anna@fixture.example.org'}
    assert not flags({'roles':[owner]})['owner_business_email']
    proof={'url':'https://fixture.example.org/impressum','retrieved':'2026-01-01T00:00:00+00:00','context':'Gesellschafterin Anna Beispiel: anna@fixture.example.org','method':'explicit published owner contact'}
    f=flags({'roles':[owner],'evidence':[{**proof,'field':'roles','value':owner},{**proof,'field':'roles.email','value':owner['email']}]})
    assert f['owner_business_email'] and not f['director_email']


def test_recruiting_mailbox_is_not_a_published_person_specific_contact():
    from app.qualification import normalise_retained_facts
    d={'roles':[{'name':'Anna Beispiel','entity_type':'person','title':'Geschäftsführerin','email':'bewerbung@fixture.example.org'}],
       'contacts':[], 'evidence':[{'field':'roles.email','value':'bewerbung@fixture.example.org','url':'https://fixture.example.org/team','method':'DOM card','context':'Anna Beispiel Bewerbung bewerbung@fixture.example.org'}]}
    assert not flags(d)['management_email'] and not flags(d)['usable_contact']
    normalise_retained_facts(d)
    assert d['roles'][0]['email'] is None and d['contacts'][0]['association']=='restricted_business_contact'
    assert not flags(d)['person_business_email'] and d['evidence'][0]['field']=='contacts'


def test_benchmark_conservative_matches_and_shared_domain_entities(tmp_path):
    left=records([{'Legal name':'Alpha GmbH','Website':'https://www.alpha.de/','Company email':'info@alpha.de'},
                  {'Legal name':'Beta GmbH','Website':'https://alpha.de/'}])
    right=records([{'Firma':'Alpha GmbH','Homepage':'https://alpha.de/'},
                   {'Firma':'Alpha GmbH','Homepage':'https://alpha.de/'},
                   {'Firma':'Gamma GmbH','Homepage':'https://alpha.de/'}])
    result=compare(left,right)
    assert result['overlap']==1 and result['benchmark']['conservative_unique_groups']==2
    assert result['companyscout']['unmatched_groups']==1
    assert result['matching_accuracy'] is None and result['requires_human_matching_review']
    judged=judgments(result,[{'kind':'match','left_row':2,'right_row':2,'correct':True}])
    assert judged['matching_accuracy']['percent']==100 and judged['duplicate_accuracy'] is None
    with pytest.raises(ValueError):judgments(result,[{'kind':'match','left_row':500,'right_row':2,'correct':True}])
    a={**left[0],'court':'Berlin','reg_type':'HRB','reg_number':'1'}
    b={**left[0],'court':'Berlin','reg_type':'HRB','reg_number':'2'}
    assert relation(a,b)=='conflicting_register'
    path=tmp_path/'input.csv';path.write_text('Firma;Homepage;E-Mail\nAlpha GmbH;https://alpha.de/;info@alpha.de\n',encoding='utf-8-sig')
    rows,meta=read_table(path)
    assert records(rows)[0]['email']=='info@alpha.de' and meta['rows']==1


def test_excel_qualified_only_unknown_empty_and_source_status_columns(tmp_path):
    d=parse('<p>Test Nordstern GmbH</p><p>IT-Beratung</p>')
    unknown=copy.deepcopy(d);unknown['trading_name']='Never qualified';unknown['outcome']='needs_review'
    run=SimpleNamespace(id='release-test',status='completed',config={'include_review':True},dataset={},counters={},warnings=[],created=datetime.now(timezone.utc),finished=None)
    path=tmp_path/'acceptance.xlsx'
    workbook(path,run,[{'company_id':'yes','outcome':'qualified','data':d},{'company_id':'no','outcome':'needs_review','data':unknown}],{})
    rows,meta=read_table(path,'Companies')
    assert len(rows)==1 and rows[0]['Legal name']=='Test Nordstern GmbH'
    assert rows[0]['Owner / shareholder entities']==rows[0]['Company email']==rows[0]['Explicit service areas']==''
    assert rows[0]['Qualification status']=='qualified' and rows[0]['Impressum URLs']
    assert meta['formula_cells_ignored_or_flagged']==0
    assert len(read_table(path,'Needs review')[0])==1
