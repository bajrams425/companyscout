"""Fictional offline geometry/address/subject regressions; no live requests."""
import copy
import pytest
from shapely.geometry import box,mapping
from app.extraction import extract
from app.qualification import requalify

PROFILE={'name':'OFFLINE IT consulting','keywords':['IT-Beratung'],'exclusions':[],'taxonomy':['it_consultant']}
GEOGRAPHY={'geometry':mapping(box(8,49,9,50)),'areas':[{'id':'municipality:fixture-selected','name':'Teststadt','state':'Testland','district':'Testkreis','same_name_count':1}]}
CANDIDATE={'source_id':'fixture:geo-office','source_adapter':'overture','name':'OFFLINE Geo Research','websites':['https://geo-fixture.example.org/'],'coordinates':[8.5,49.5],'addresses':[{'freeform':'Einstweg7','postcode':'01001','locality':'Teststadt'}],'geographic_match':True,'sources':[]}

def crawl(city='Teststadt',extra=''):
    html='<html><body><h1>OFFLINE Geo Research GmbH</h1><p>IT-Beratung</p><p>Kontakt</p><p>Testweg7</p><p>01001 '+city+'</p><p>Geschäftsführer: Anna Beispiel</p><p>Amtsgericht Teststadt HRB90871</p>'+extra+'</body></html>'
    return {'pages':[{'url':'https://geo-fixture.example.org/impressum','retrieved':'2026-11-20T10:00:00+00:00','html':html}],'requests':1,'errors':[]}

@pytest.mark.parametrize('adapter',['overture','osm'])
def test_discovered_point_inside_does_not_override_published_office_elsewhere(adapter):
    candidate={**copy.deepcopy(CANDIDATE),'source_adapter':adapter}
    result=extract(candidate,crawl('Nebenstadt'),[PROFILE],['GmbH'],GEOGRAPHY)
    assert result['legal_name']=='OFFLINE Geo Research GmbH' and result['legal_form']=='GmbH'
    assert result['identity_match'] is True and result['profiles']==[PROFILE['name']]
    assert result['geographic_match'] is False and result['outcome']=='needs_review'
    assert any('Nebenstadt' in reason and 'Teststadt' in reason for reason in result['reasons'])
    assert any(loc['kind']=='discovered_office' for loc in result['locations'])
    assert any(loc.get('locality')=='Nebenstadt' for loc in result['locations'])
    assert result['geographic_conflicts'][0]['url'].endswith('/impressum')


def test_published_selected_branch_corroborates_company_registered_elsewhere():
    branch='<h2>Niederlassung Teststadt</h2><address><p>Lokalerweg8</p><p>01001 Teststadt</p></address>'
    result=extract(CANDIDATE,crawl('Nebenstadt',branch),[PROFILE],['GmbH'],GEOGRAPHY)
    assert result['registered_address']=='Testweg7, 01001 Nebenstadt'
    assert result['geographic_match'] is True and result['outcome']=='qualified'
    assert not result.get('geographic_conflicts')
    assert {'Teststadt','Nebenstadt'}<={loc.get('locality') for loc in result['locations'] if loc['kind']=='published_office'}


def test_geographic_requalification_uses_same_conflict_policy_without_mutating_frozen_data():
    saved=extract(CANDIDATE,crawl('Nebenstadt'),[PROFILE],['GmbH'],GEOGRAPHY)
    # A previously accepted legacy snapshot must not preserve discovery-only
    # proof once explicitly conflicting published office evidence is reviewed.
    saved['outcome']='qualified';saved['geographic_match']=True;before=copy.deepcopy(saved)
    result=requalify(saved,CANDIDATE,{**GEOGRAPHY,'profiles':[PROFILE],'legal_forms':['GmbH']})
    assert result['outcome']=='needs_review' and not result['geographic_match']
    assert saved==before


def test_state_and_custom_bbox_modes_are_not_mistaken_for_municipal_office_conflicts():
    for areas in [[{'id':'state:fixture','name':'Testland'}],[{'name':'Custom diagnostic bounding box'}]]:
        result=extract(CANDIDATE,crawl('Nebenstadt'),[PROFILE],['GmbH'],{**GEOGRAPHY,'areas':areas})
        assert result['geographic_match'] is True and not result.get('geographic_conflicts')


def test_inline_regulator_address_is_evidence_about_third_party_not_company_office():
    external='<p>Erlaubnis nach §34d Gewerbeordnung, Aufsichtsbehörde: Industrie- und Handelskammer, Außenweg9, 99999 Fernstadt</p><h2>Kontakt</h2><address><p>Filialweg9</p><p>01001 Teststadt</p></address>'
    result=extract(CANDIDATE,crawl('Teststadt',external),[PROFILE],['GmbH'],GEOGRAPHY)
    assert result['outcome']=='qualified'
    assert not any(loc.get('locality')=='Fernstadt' or 'Aufsichtsbehörde' in loc.get('street','') for loc in result['locations'])
    assert any(loc.get('locality')=='Teststadt' for loc in result['locations'] if loc['kind']=='published_office')
    assert any(e['field']=='published_third_party_address' and '99999' in e['context'] for e in result['evidence'])


def test_partner_geography_does_not_become_company_service_area_but_own_service_survives():
    foreign='Wir setzen in unseren Projekten professionelle Lösungen namhafter Partner ein. Dabei ist es nicht wichtig, ob diese national oder international tätig.'
    own='Wir betreuen Kunden bundesweit und international.'
    result=extract(CANDIDATE,crawl('Teststadt','<p>'+foreign+'</p><p>'+own+'</p>'),[PROFILE],['GmbH'],GEOGRAPHY)
    assert foreign not in result['service_areas'] and own in result['service_areas']
    assert any(e['field']=='published_third_party_service_area' and e['value']['published_context']==foreign for e in result['evidence'])


def test_repeated_own_legal_name_before_representation_must_not_hide_prior_address():
    html='<h1>OFFLINE Geo Research GmbH</h1><p>Fernstraße97</p><p>99009 Nebenstadt</p>'
    html+='<p>Vertreten durch:</p><p>OFFLINE Geo Research GmbH,</p><p>vertreten durch die Geschäftsführerin Anna Beispiel</p>'
    html+='<p>IT-Beratung</p><p>Registergericht Teststadt HRB90871</p>'
    result=extract(CANDIDATE,{'pages':[{'url':'https://geo-fixture.example.org/impressum','retrieved':'2026-11-20T10:00:00+00:00','html':html}]},[PROFILE],['GmbH'],GEOGRAPHY)
    assert result['registered_address']=='Fernstraße97, 99009 Nebenstadt'
    assert any(loc.get('locality')=='Nebenstadt' for loc in result['locations'] if loc['kind']=='published_office')
    assert result['geographic_match'] is False and result['outcome']=='needs_review'
    assert any('Nebenstadt' in reason for reason in result['reasons'])


def test_same_operator_repetition_does_not_absorb_a_different_legal_entity_address():
    html='<h1>Andere GmbH</h1><p>Ausweg8</p><p>99009 Nebenstadt</p><p>Amtsgericht Nebenstadt HRB57891</p>'
    html+='<h1>OFFLINE Geo Research GmbH</h1><p>Testweg7</p><p>01001 Teststadt</p>'
    html+='<p>OFFLINE Geo Research GmbH</p><p>IT-Beratung</p><p>Amtsgericht Teststadt HRB90871</p>'
    result=extract(CANDIDATE,{'pages':[{'url':'https://geo-fixture.example.org/impressum','retrieved':'2026-11-20T10:00:00+00:00','html':html}]},[PROFILE],['GmbH'],GEOGRAPHY)
    assert result['legal_name']=='OFFLINE Geo Research GmbH'
    assert not any(loc.get('locality')=='Nebenstadt' for loc in result['locations'] if loc['kind']=='published_office')


def test_narrow_register_dom_preserves_earlier_own_address_even_when_footer_is_auxiliary():
    address='<p>OFFLINE Geo Research GmbH</p><p>Fernstraße97</p><p>99009 Nebenstadt</p>'
    legal='<p>OFFLINE Geo Research GmbH,</p><p>Vertreten durch: Anna Beispiel</p><p>Amtsgericht Teststadt HRB90871</p>'
    legal+='<p>IT-Beratung</p><h2>Website Gestaltung durch einen Dienstleister</h2>'+address
    html='<article><div>'+address+'</div><section>'+legal+'</section><p>'+('Weitere rechtliche Hinweise. '*350)+'</p></article>'
    result=extract(CANDIDATE,{'pages':[{'url':'https://geo-fixture.example.org/impressum','retrieved':'2026-11-20T10:00:00+00:00','html':html}]},[PROFILE],['GmbH'],GEOGRAPHY)
    assert result['registered_address']=='Fernstraße97, 99009 Nebenstadt'
    assert result['geographic_match'] is False and result['outcome']=='needs_review'


def alias_case(**changes):
    candidate={**copy.deepcopy(CANDIDATE),'addresses':[{'freeform':'Teststr. 7','postcode':'01001','locality':'Teststadt an der Höhe'}],**changes}
    geography={**GEOGRAPHY,'areas':[{**GEOGRAPHY['areas'][0],'name':'Teststadt an der Höhe'}]}
    source=crawl('Teststadt')
    source['pages'][0]['html']=source['pages'][0]['html'].replace('Testweg7','Teststraße 7')
    return candidate,source,geography


def test_full_same_street_house_and_postcode_inside_polygon_corroborate_short_locality():
    candidate,source,geography=alias_case()
    result=extract(candidate,source,[PROFILE],['GmbH'],geography)
    assert result['geographic_match'] is True and result['outcome']=='qualified'
    assert not result.get('geographic_conflicts')


@pytest.mark.parametrize('changed',[
    {'addresses':[{'freeform':'Teststr. 8','postcode':'01001','locality':'Teststadt an der Höhe'}]},
    {'addresses':[{'freeform':'Teststr. 7','postcode':'99009','locality':'Teststadt an der Höhe'}]},
    {'addresses':[{'freeform':'Andersstr. 7','postcode':'01001','locality':'Teststadt an der Höhe'}]},
    {'addresses':[{'freeform':'Teststr. 7','locality':'Teststadt an der Höhe'}]},
    {'coordinates':[11.5,51.5]},
    {'source_adapter':'csv'},
])
def test_short_locality_cannot_match_by_prefix_or_incomplete_address(changed):
    candidate,source,geography=alias_case(**changed)
    result=extract(candidate,source,[PROFILE],['GmbH'],geography)
    assert result['geographic_match'] is False and result['outcome']=='needs_review'
