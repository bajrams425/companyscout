"""Offline regression tests; no fabricated records enter live discovery."""
import copy
import hashlib
import io
import json
from types import SimpleNamespace
import pytest
import osmium
from shapely.geometry import box,mapping
from app import network,osm_discovery
from app.candidates import canonical_domain,merge_candidates,priority,same_identity,website_info
from app.config import settings
from app.extraction import extract
from .fixtures import PROFILE,CANDIDATE,CRAWL


def record(sid,**changes):
    return {**copy.deepcopy(CANDIDATE),'source_id':sid,**changes}


def test_tls_host_header_does_not_create_canonical_redirect_loop(monkeypatch):
    sent=[]
    class Socket:
        def sendall(self,data):sent.append(data)
        def makefile(self,*args):
            # A canonical-host server redirects if the transport adds :443.
            status=b'301 Moved' if b'Host: fixture.example.org:443' in b''.join(sent) else b'200 OK'
            return io.BytesIO(b'HTTP/1.1 '+status+b'\r\nContent-Length: 0\r\n\r\n')
        def close(self):pass
    monkeypatch.setattr(network,'public_addresses',lambda *a:['1.1.1.1'])
    monkeypatch.setattr(network.BoundHTTP,'connect',lambda self:setattr(self,'sock',Socket()))
    assert network.fetch_once('https://fixture.example.org/robots.txt','CompanyScout')[0]==200
    assert b'Host: fixture.example.org\r\n' in b''.join(sent)


@pytest.mark.parametrize('url,expected',[
    ('https://WWW.Example.org:443/a?utm_source=x#id','example.org'),
    ('http://example.org/','example.org'),('https://127.0.0.1/',None),('ftp://example.org/',None)])
def test_canonical_domain_preserves_transport_policy(url,expected):
    assert canonical_domain(url)==expected


def test_shared_domain_never_sufficient_for_deduplication():
    a=record('a',name='Alpha GmbH')
    assert not same_identity(a,record('b',name='Beta GmbH'))
    assert not same_identity(a,record('b',name='Alpha AG'))
    assert not same_identity(a,record('b',name='Alpha GmbH',coordinates=[13.8,52.6],addresses=[]))
    assert not same_identity(a,record('b',name=None))


def test_strong_dedup_keeps_all_sources_and_locations():
    a=record('overture-a',name='Alpha GmbH')
    b=record('osm:node:1',name='Alpha GmbH',source_adapter='osm',coordinates=[13.40001,52.52],sources=[{'dataset':'OpenStreetMap','license':'ODbL-1.0'}])
    merged=merge_candidates([b,a],[PROFILE])
    assert len(merged)==1 and set(merged[0]['source_ids'])=={'overture-a','osm:node:1'}
    d=extract(merged[0],{'pages':[],'errors':[]},[PROFILE],['GmbH'])
    assert len(d['locations'])==2 and set(d['candidate_ids'])==set(merged[0]['source_ids'])
    assert any(e['url']=='https://www.openstreetmap.org/node/1' for e in d['evidence'])


def test_conflicting_register_id_overrides_shared_name_address_and_domain():
    a=record('a',register_court='Berlin',register_type='HRB',register_number='1')
    b=record('b',register_court='Berlin',register_type='HRB',register_number='2')
    assert not same_identity(a,b)
    b.update(register_number='1',name='Different trading name',websites=[])
    assert same_identity(a,b)


def test_no_transitive_geographic_bridge_merges_distant_entities():
    records=[record(str(i),addresses=[],coordinates=[13.4+i*.001,52.52]) for i in range(3)]
    assert len(merge_candidates(records,[PROFILE]))==2


def test_prioritisation_prefers_usable_url_then_profile_and_keeps_missing():
    records=[record('missing',websites=[]),record('invalid',websites=['http://127.0.0.1']),
             record('broad',osm_profile_strength=1),record('exact',taxonomy={'primary':'it_consultant'}),
             record('closed',operating_status='permanently_closed')]
    ordered=sorted(records,key=lambda c:priority(c,[PROFILE]))
    assert [c['source_id'] for c in ordered][:2]==['exact','broad']
    assert len(ordered)==5 and ordered[-1]['source_id']=='closed'
    assert website_info(records[1])[1][0]['reason']=='Non-public IP address.'


def test_osm_mapping_is_discovery_hint_not_qualification():
    assert osm_discovery.matched_tags({'office':'it'},[PROFILE])==1
    assert osm_discovery.matched_tags({'office':'consulting','consulting':'it'},[PROFILE])==3
    assert osm_discovery.matched_tags({'shop':'computer'},[PROFILE])==0
    assert osm_discovery.matched_tags({'office':'consulting','consulting':'finance'},[PROFILE])==0
    c=record('osm:node:1',source_adapter='osm')
    d=extract(c,{'pages':[],'errors':[]},[PROFILE],['GmbH'])
    assert d['geographic_match'] and d['outcome']=='needs_review' and not d['legal_form']
    with pytest.raises(ValueError,match='mapping unavailable'):
        osm_discovery.validate_profiles([{'name':'Unsupported','taxonomy':['dentist']}])


def test_real_pbf_parser_nodes_ways_relations_missing_and_rejected_websites(monkeypatch,tmp_path):
    monkeypatch.setattr(settings,'data_dir',tmp_path)
    folder=tmp_path/'osm'/'test';folder.mkdir(parents=True)
    path=folder/'region.osm.pbf'
    with osmium.SimpleWriter(str(path)) as writer:
        for ident,loc,tags in [
            (1,(13.4,52.52),{'name':'Node IT','office':'it','website':'https://node.example.org/','contact:email':'unneeded@example.org'}),
            (2,(13.41,52.52),{'name':'Missing IT','office':'it'}),
            (3,(13.42,52.52),{'name':'Rejected IT','office':'it','website':'http://127.0.0.1/'}),
            (4,(12,51),{'name':'Outside IT','office':'it'})]:
            writer.add_node(osmium.osm.mutable.Node(id=ident,location=loc,tags=tags))
        for ident,loc in [(11,(13.43,52.52)),(12,(13.44,52.52)),(13,(13.44,52.53)),(14,(13.43,52.53))]:
            writer.add_node(osmium.osm.mutable.Node(id=ident,location=loc))
        writer.add_way(osmium.osm.mutable.Way(id=20,nodes=[11,12,13,14,11],tags={'office':'it','name':'Way IT'}))
        writer.add_way(osmium.osm.mutable.Way(id=21,nodes=[11,12,13,14,11]))
        writer.add_relation(osmium.osm.mutable.Relation(id=30,members=[('w',21,'outer')],tags={'type':'multipolygon','office':'it','name':'Relation IT'}))
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    region={'region':'test','geometry':mapping(box(13,52,14,53)),'data_timestamp':'2026-01-01','sha256':digest,'url':'https://download.geofabrik.de/test.osm.pbf'}
    (folder/'manifest.json').write_text(json.dumps(region))
    config={'profiles':[PROFILE],'geometry':mapping(box(13.3,52.5,13.5,52.6)),'max_candidates':1}
    result=osm_discovery.discover({'config':config})
    assert {c['source_id'] for c in result['candidates']}=={'osm:node:1','osm:node:2','osm:node:3','osm:way:20','osm:relation:30'}
    assert result['metrics']['regional_matches']==5 and result['metrics']['regional_with_usable_websites']==1
    assert 'contact:email' not in json.dumps(result)
    assert result['candidates'][0]['sources'][0]['license']=='ODbL-1.0'
    assert osm_discovery.discover({'config':config})['metrics']['cache_hit']
    with pytest.raises(ValueError,match='cover the selected region'):
        osm_discovery.selected_regions({**config,'geometry':mapping(box(10,50,14,54))})


def test_official_download_refuses_other_hosts():
    for url in ('https://evil.example/berlin.pbf','https://download.geofabrik.de@evil.example/a','http://download.geofabrik.de/a'):
        with pytest.raises(ValueError):osm_discovery.official(url)


def test_conflicting_operating_states_require_review_not_silent_exclusion():
    a=record('a',operating_status='permanently_closed')
    b=record('b',operating_status='open',source_adapter='osm')
    c=merge_candidates([a,b],[PROFILE])[0]
    assert c['operating_status']=='conflicting_source_status'
    d=extract(c,CRAWL,[PROFILE],['GmbH & Co. KG'])
    assert d['outcome']=='needs_review'


def test_rejected_first_url_does_not_mask_a_valid_alternate():
    c=record('a',websites=['http://127.0.0.1/','https://fixture.example.org/'])
    d=extract(c,CRAWL,[PROFILE],['GmbH & Co. KG'])
    assert d['website']=='https://fixture.example.org/'


def test_customer_manager_quote_is_not_the_supplier_management():
    crawl=copy.deepcopy(CRAWL)
    crawl['pages'].append({'url':'https://fixture.example.org/expertise/mittelstand/','html':'<blockquote><p>Geschäftsführer: Steuerberater Knapp, Walz &amp; Partner</p></blockquote>'})
    d=extract(CANDIDATE,crawl,[PROFILE],['GmbH & Co. KG'])
    assert {r['name'] for r in d['roles']}=={'Test Holding GmbH','Anna Beispiel','Bert Muster'}
    crawl['pages'].append({'url':'https://fixture.example.org/management/','html':'<article class="team-member"><p>Geschäftsführer: Carla Beispiel</p></article>'})
    assert 'Carla Beispiel' in {r['name'] for r in extract(CANDIDATE,crawl,[PROFILE],['GmbH & Co. KG'])['roles']}


def test_inline_provider_label_is_separate_from_legal_company_name():
    crawl={'pages':[{'url':'https://fixture.example.org/impressum','html':'<p><strong>Anbieter</strong> Test Nordstern GmbH</p><p>IT-Beratung</p>'}]}
    d=extract(CANDIDATE,crawl,[PROFILE],['GmbH'])
    assert d['legal_name']=='Test Nordstern GmbH'
