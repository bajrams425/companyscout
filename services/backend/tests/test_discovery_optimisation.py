"""Generic fictional regressions; live validation is kept outside the suite."""
import copy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import pytest
import osmium
from shapely.geometry import box,mapping
from app.candidates import priority_details,priority,saved_order
from app.schemas import ContinueInput
from app import osm_regional
from app.config import settings
from .fixtures import CANDIDATE,PROFILE


def test_category_does_not_double_count_old_keyword_strength():
    c={**copy.deepcopy(CANDIDATE),'taxonomy':{'primary':'it_consultant'},'discovery_profile_strength':3}
    a=priority_details(c,[PROFILE]);c['discovery_profile_strength']=999
    assert priority_details(c,[PROFILE])==a
    assert a['signals']['business_category']==32
    c['taxonomy']={'primary':'computer_shop','hierarchy':['it_consultant']}
    assert priority_details(c,[PROFILE])['signals']['business_category']==12


def test_selected_keyword_spelling_is_bounded_and_not_a_substring():
    p={**PROFILE,'keywords':['IT-Beratung','SEO']}
    a=priority_details({**CANDIDATE,'name':'Nordlicht ITBeratung GmbH'},[p])
    assert a['matched_keywords']==['IT-Beratung']
    assert not priority_details({**CANDIDATE,'name':'Museologie GmbH'},[p])['matched_keywords']
    assert priority_details({**CANDIDATE,'name':None},[p])['signals']['legal_name_clue']==0


def test_saved_queue_ignores_later_ranking_changes():
    a={**CANDIDATE,'source_id':'a','queue_order':2,'priority':{'score':999}}
    b={**CANDIDATE,'source_id':'b','queue_order':1,'priority':{'score':0}}
    assert sorted([a,b],key=saved_order)==[b,a]
    a.pop('queue_order');b.pop('queue_order')
    assert sorted([a,b],key=saved_order)==[a,b]


def test_continuation_has_explicit_batch_bounds():
    from pydantic import ValidationError
    assert ContinueInput().additional_websites==50
    for body in ({'additional_websites':201},{'additional_candidates':1001},{'additional_websites':0}):
        with pytest.raises(ValidationError):ContinueInput(**body)


def test_osm_agency_and_automation_mapping_is_a_discovery_clue():
    from app.osm_discovery import matched_tags,validate_profiles
    profiles=[{'name':'Agency','taxonomy':['marketing_agency'],'keywords':['Marketingagentur']}]
    validate_profiles(profiles)
    assert matched_tags({'office':'advertising_agency'},profiles)==1
    assert matched_tags({'office':'it'},profiles)==0
    automation=[{'name':'Automation','taxonomy':['automation_service'],'keywords':['Prozessautomatisierung']}]
    assert matched_tags({'office':'consulting','description':'Prozessautomatisierung'},automation)==3
    assert matched_tags({'office':'consulting','description':'Steuerberatung'},automation)==0


def test_regional_cache_city_cut_is_real_bounded_and_reused(tmp_path,monkeypatch):
    monkeypatch.setattr(settings,'data_dir',tmp_path)
    geometry=mapping(box(13.3,52.5,13.5,52.6))
    class DB:
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def get(self,*args):return SimpleNamespace(kind='municipality',geometry=geometry,name='Fixture city')
    monkeypatch.setattr(osm_regional,'DB',DB)
    parent=tmp_path/'osm-regional'/'fixture';parent.mkdir(parents=True)
    pbf=parent/'region.osm.pbf'
    with osmium.SimpleWriter(str(pbf)) as writer:
        for ident,loc in [(1,(13.4,52.52)),(2,(13.41,52.52)),(3,(13.41,52.53)),(4,(13.4,52.53)),(5,(12,50))]:
            writer.add_node(osmium.osm.mutable.Node(id=ident,location=loc,tags={'office':'it'} if ident==1 else {}))
        writer.add_way(osmium.osm.mutable.Way(id=9,nodes=[1,2,3,4,1],tags={'building':'office'}))
    manifest={'sha256':osmium_regional_hash(pbf),'bytes':pbf.stat().st_size,'geometry':mapping(box(10,49,15,54)),
              'url':'https://download.geofabrik.de/fixture-261101.osm.pbf','last_modified':'2026-11-01'}
    (parent/'manifest.json').write_text(json.dumps(manifest))
    monkeypatch.setattr('httpx.Client',lambda *a,**kw:pytest.fail('Cached preparation must never download again.'))
    first=osm_regional.prepare('fixture','municipality:fixture')
    assert first['regional_cache_reused'] and not first['city_cache_reused'] and first['network_pbf_bytes']==0
    second=osm_regional.prepare('fixture','municipality:fixture')
    assert second['city_cache_reused'] and second['city_manifest']['sha256']==first['city_manifest']['sha256']
    pbf.write_bytes(b'corrupt')
    with pytest.raises(ValueError,match='integrity'):osm_regional.prepare('fixture','municipality:fixture')


def osmium_regional_hash(pbf):
    return hashlib.sha256(pbf.read_bytes()).hexdigest()


def test_regional_preparation_refuses_insufficient_storage(tmp_path,monkeypatch):
    monkeypatch.setattr(settings,'data_dir',tmp_path)
    monkeypatch.setattr(osm_regional.shutil,'disk_usage',lambda p:SimpleNamespace(free=1024))
    with pytest.raises(ValueError,match='4 GiB'):osm_regional.prepare('fixture','municipality:fixture')


@pytest.mark.parametrize('observed',[4,None])
def test_interrupted_crawl_accounting_uses_durable_stats_or_bounded_unknown(tmp_path,monkeypatch,observed):
    from app.request_budget import recover_inflight,charged
    monkeypatch.setattr(settings,'data_dir',tmp_path)
    stats=tmp_path/'checkpoints'/'fixture'/'attempt.stats';stats.parent.mkdir(parents=True)
    if observed is not None:stats.write_text(json.dumps({'requests':observed}))
    run=SimpleNamespace(id='fixture',config={'max_pages':6},counters={'requests':100,'websites_attempted':1,'inflight':{'candidate_id':'c','request_limit':24,'stats_path':str(stats)}})
    recover_inflight(run,0)
    assert charged(run.counters)==(104 if observed is not None else 124)
    assert run.counters['requests']==(104 if observed is not None else 100)
    before=copy.deepcopy(run.counters);recover_inflight(run,0)
    assert run.counters==before and not stats.exists()


def test_legacy_uncheckpointed_attempt_is_not_assumed_zero_requests():
    from app.request_budget import recover_inflight,charged
    run=SimpleNamespace(id='fixture',config={'max_pages':6},counters={'requests':380,'websites_attempted':59})
    recover_inflight(run,58)
    assert run.counters['unfinished_attempts']==1 and charged(run.counters)==404
    recover_inflight(run,58)
    assert charged(run.counters)==404


def test_contact_conflict_is_presented_specifically_without_claiming_bad_legal_identity():
    from app.assessment import assessment,presented
    data={'outcome':'needs_review','identity_match':True,'legal_form':'GmbH','profiles':['IT consulting'],'geographic_match':True,'legal_notice_urls':['https://fixture.example.org/impressum'],
          'crawl':{'page_count':1},'conflicts':[{'field':'contacts.email','url':'https://fixture.example.org/impressum','context':'Visible email differs from link target.'}],
          'reasons':['Conflicting company identity evidence requires review.']}
    original=copy.deepcopy(data);view=presented(data)
    assert view['assessment']['categories']==['conflicting_contacts']
    assert 'contacts.email' in view['reasons'][0] and 'link target' in view['reasons'][0]
    assert 'https://fixture.example.org/impressum' in view['reasons'][0]
    assert data==original and view['outcome']=='needs_review'
