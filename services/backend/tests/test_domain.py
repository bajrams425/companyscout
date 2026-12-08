import copy
import io
import json
import socket
import zipfile
from types import SimpleNamespace
from datetime import datetime,timezone
import pytest
import pyarrow as pa
import pyarrow.parquet as pq
from pyproj import Transformer
from shapely.geometry import box, mapping, Point
from shapely.ops import unary_union
from app.network import normalize_url, public_addresses, FetchDenied, BoundHTTP
from app.extraction import extract, legal_form, identity_key
from app.discovery import import_csv, row_group_intersects, Budget
from app.sources import validate_taxonomy
from app.exporting import workbook
from app.privacy import scrub,fingerprint
from app.config import settings
from .fixtures import PROFILE,CANDIDATE,CRAWL


@pytest.mark.parametrize('value,expected',[('A GmbH & Co. KG','GmbH & Co. KG'),('Test UG (haftungsbeschränkt)','UG (haftungsbeschränkt)'),('TAGWERK',None),('Test AG','AG'),('Test OHG','OHG')])
def test_legal_forms(value,expected): assert legal_form(value)==expected


def test_evidence_roles_contacts_and_export_semantics():
    d=extract(CANDIDATE,CRAWL,[PROFILE],['GmbH & Co. KG'])
    assert d['outcome']=='qualified'
    assert d['legal_form']=='GmbH & Co. KG'
    assert d['register_type']=='HRA' and d['register_number']=='12345'
    assert d['registered_address'].startswith('Teststraße 1')
    assert len(d['roles'])==3
    assert any(r['entity_type']=='organisation' and r['name']=='Test Holding GmbH' for r in d['roles'])
    anna=next(r for r in d['roles'] if r['name']=='Anna Beispiel')
    assert anna['email']=='anna@fixture.example.org'
    assert 'general-partner' in anna['title']
    assert all(r.get('email')!='info@fixture.example.org' for r in d['roles'])
    assert d['registration_status']=='published_on_website'
    assert all(e['context'] and e['url'] and e['retrieved'] for e in d['evidence'])


def test_unknown_and_profile_exclusions():
    d=extract(CANDIDATE,{'pages':[]},[PROFILE],['GmbH'])
    assert d['outcome']=='needs_review' and d['legal_form'] is None
    crawl=copy.deepcopy(CRAWL);crawl['pages'][0]['html']+='<p>Personalvermittlung</p>'
    assert extract(CANDIDATE,crawl,[PROFILE],['GmbH & Co. KG'])['outcome']=='excluded'


def test_identity_and_shared_domain():
    d=extract(CANDIDATE,CRAWL,[PROFILE],['GmbH & Co. KG'])
    other=copy.deepcopy(d);other['register_number']='77777'
    assert identity_key(d,'a')!=identity_key(other,'b')
    other=copy.deepcopy(d);other['register_number']=None;other['registered_address']=None
    assert identity_key(other,'a')!=identity_key(other,'b')
    wrong={**CANDIDATE,'name':'Entirely Different Company'}
    assert extract(wrong,CRAWL,[PROFILE],['GmbH & Co. KG'])['outcome']=='needs_review'


@pytest.mark.parametrize('url',['file:///etc/passwd','http://127.0.0.1','http://[::1]','http://169.254.169.254','http://10.2.3.4','https://user:pass@example.com','https://example.com:8443','http://foo.local','http://[::ffff:127.0.0.1]'])
def test_url_restrictions(url):
    with pytest.raises(FetchDenied): normalize_url(url)


def test_dns_rebinding_and_mixed_answers():
    def answers(host,port,**kwargs):return [(socket.AF_INET,socket.SOCK_STREAM,6,'',('93.184.216.34',port)),(socket.AF_INET,socket.SOCK_STREAM,6,'',('127.0.0.1',port))]
    with pytest.raises(FetchDenied):public_addresses('example.com',443,resolver=answers)
    assert normalize_url('Example.com/#fragment')=='https://example.com/'


def test_connection_binds_checked_ip(monkeypatch):
    connected=[]
    class Sock:
        def settimeout(self,t):pass
        def connect(self,address):connected.append(address)
        def close(self):pass
    monkeypatch.setattr(socket,'socket',lambda *args:Sock())
    # Any second resolver call would fail this test: socket.connect takes the numeric checked address.
    monkeypatch.setattr(socket,'getaddrinfo',lambda *args,**kw:(_ for _ in ()).throw(AssertionError('Second DNS resolution')))
    conn=BoundHTTP('example.com',80,'93.184.216.34',False,1);conn.connect()
    assert connected==[('93.184.216.34',80)]


def test_taxonomy_missing_optional_fields_csv_budget():
    validate_taxonomy(['it_consultant'],{'keys':['it_consultant']})
    with pytest.raises(ValueError):validate_taxonomy(['typo'],{'keys':['it_consultant']})
    rows=import_csv('name,website\nExample,\n',10)
    assert rows[0]['websites']==[] and rows[0]['coordinates'] is None
    with pytest.raises(ValueError):import_csv('name,website\nA,http://localhost\n',10)
    budget=Budget(10);budget.charge(9)
    with pytest.raises(ValueError):budget.charge(2)


def test_geography_union_crs_boundary():
    tr=Transformer.from_crs('EPSG:25832','EPSG:4326',always_xy=True)
    lon,lat=tr.transform(392000,5820000)
    assert 7<lon<9 and 52<lat<53
    union=unary_union([box(13,52,14,53),box(10,50,11,51)])
    assert union.covers(Point(13,52)) and union.covers(Point(10.5,50.5)) and not union.covers(Point(12,52))


def test_row_group_spatial_statistics():
    table=pa.table({'bbox':pa.array([{'xmin':13.4,'ymin':52.5},{'xmin':13.5,'ymin':52.6}])})
    buf=io.BytesIO();pq.write_table(table,buf);buf.seek(0)
    group=pq.ParquetFile(buf).metadata.row_group(0)
    assert row_group_intersects(group,[13.3,52.4,13.6,52.7])
    assert not row_group_intersects(group,[10,50,11,51])


def test_literal_workbook_and_unknown_cells(tmp_path):
    d=extract(CANDIDATE,CRAWL,[PROFILE],['GmbH & Co. KG']);d['trading_name']='=HYPERLINK("evil")'
    run=SimpleNamespace(id='test',status='completed',config={'include_review':True},dataset={},counters={},warnings=[],created=datetime.now(timezone.utc),finished=None)
    path=tmp_path/'test.xlsx';workbook(path,run,[{'company_id':'fixture','outcome':'qualified','data':d}],{'version':1})
    with zipfile.ZipFile(path) as z:
        assert b'<f>' not in b''.join(z.read(n) for n in z.namelist() if n.startswith('xl/worksheets/'))
        strings=z.read('xl/sharedStrings.xml')
        assert b'01001' in strings and b'HYPERLINK' in strings
        assert len([n for n in z.namelist() if n.startswith('xl/worksheets/sheet')])==12


def test_contact_redaction_removes_context(monkeypatch):
    monkeypatch.setattr(settings,'session_secret','offline-test-secret-which-is-at-least-32-chars')
    d=extract(CANDIDATE,CRAWL,[PROFILE],['GmbH & Co. KG'])
    redacted=scrub(d,{fingerprint('anna@fixture.example.org')})
    assert 'anna@fixture.example.org' not in json.dumps(redacted)


def test_overture_v2_adapter_real_parquet_missing_optional_fields(monkeypatch,tmp_path):
    from app import discovery
    table=pa.table({'id':['fixture-place'], 'names':[{'primary':'Fixture'}],
        'taxonomy':pa.array([{'primary':'it_consultant','hierarchy':['business','it_consultant'],'alternates':[]}],type=pa.struct([('primary',pa.string()),('hierarchy',pa.list_(pa.string())),('alternates',pa.list_(pa.string()))])),
        'bbox':[{'xmin':13.4,'ymin':52.52}], 'geometry':[b'fixture'], 'sources':pa.array([[{'dataset':'OFFLINE FIXTURE','license':'CC0-1.0','update_time':'2026-01-01'}]])})
    memory=io.BytesIO();pq.write_table(table,memory);raw=memory.getvalue()
    monkeypatch.setattr(discovery,'RangeFile',lambda *args:io.BytesIO(raw))
    monkeypatch.setattr(discovery,'get_json',lambda url:{'bbox':[13,52,14,53],'assets':{'aws':{'href':'https://official.example/fixture.parquet','file:size':len(raw)}}})
    monkeypatch.setattr(settings,'data_dir',tmp_path)
    config={'profiles':[PROFILE],'geometry':mapping(box(13.3,52.5,13.5,52.6)),'max_candidates':10}
    dataset={'release':'OFFLINE FIXTURE','taxonomy':{'keys':['it_consultant']},'collection':{'links':[{'rel':'item','href':'fixture'}],'extent':{'spatial':{'bbox':[[0,0,180,90],[13,52,14,53]]}}}}
    result=discovery.discover({'config':config,'dataset':dataset})
    assert len(result['candidates'])==1
    c=result['candidates'][0]
    assert c['name']=='Fixture' and c.get('websites') is None
    assert c['sources'][0]['update_time']=='2026-01-01'
    assert c['release']=='OFFLINE FIXTURE' and c['coordinates']==[13.4,52.52]
    assert discovery.discover({'config':config,'dataset':dataset})['metrics']['cache_hit']


def test_robots_fail_closed_and_cross_site_redirect(monkeypatch):
    from app.crawler import SafeHandler
    from scrapy import Request
    class Settings:
        def getint(self,key):return 20
        def get(self,key):return 'example.com' if key=='SCOUT_ROOT' else None
    class Stats:
        def set_value(self,*args):pass
        def get_value(self,*args):return None
    crawler=SimpleNamespace(settings=Settings(),stats=Stats())
    handler=SafeHandler(crawler)
    monkeypatch.setattr('app.crawler.fetch_once',lambda *args:(403,{},b'Forbidden'))
    with pytest.raises(FetchDenied,match='Robots unavailable'):handler.perform(Request('https://example.com/'))
    with pytest.raises(FetchDenied):handler.perform(Request('http://127.0.0.1/private'))
    with pytest.raises(FetchDenied,match='Cross-site'):handler.perform(Request('https://different.example.org/'))
    monkeypatch.setattr('app.crawler.fetch_once',lambda *args:(200,{},b'<html><form>Login required</form></html>'))
    with pytest.raises(FetchDenied,match='HTML/login'):handler.perform(Request('https://example.com/'))


def test_register_court_ag_is_not_legal_company_name():
    crawl={'pages':[{'url':'https://fixture.example.org/impressum','html':'<h1>Test Nordstern</h1><p>IT-Beratung</p><p>Amtsgericht Berlin, AG Charlottenburg HRB 12345</p>'}]}
    d=extract(CANDIDATE,crawl,[PROFILE],['AG'])
    assert d['legal_name'] is None and d['legal_form'] is None


def test_csv_office_needs_published_corroboration():
    candidate={**CANDIDATE,'source_adapter':'csv','geographic_match':False}
    crawl=copy.deepcopy(CRAWL)
    crawl['pages'][0]['html']+='<address>Teststraße 1, 01001 Teststadt</address>'
    geography={'areas':[{'id':'municipality:000000000000','name':'Teststadt','state':'Testland','same_name_count':1}],'geometry':mapping(box(13.3,52.5,13.5,52.6))}
    d=extract(candidate,crawl,[PROFILE],['GmbH & Co. KG'],geography)
    assert d['outcome']=='qualified'
    geography['areas'][0]['same_name_count']=2
    candidate={**candidate,'coordinates':None}
    d=extract(candidate,crawl,[PROFILE],['GmbH & Co. KG'],geography)
    assert d['outcome']=='needs_review'
