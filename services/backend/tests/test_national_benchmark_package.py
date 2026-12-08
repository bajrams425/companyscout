"""Bounded national-package mechanics on synthetic fixtures, no DB/network."""
import copy
import json
import pytest
from app.benchmark import benchmark_identity, benchmark_identity_corroborated,same_benchmark_company
from app.national_package import IdentityIndex,Output,csv_safe,source_mode,publication_dates,selected_run_ids,workbook_inputs,comparison_person_eligible


def facts(**extra):
    return {'identity_match':True,'legal_name':'Alpha GmbH','legal_form':'GmbH','website':'https://alpha.example.org',
            'registered_address':'Musterstr.1,10115Berlin','register_court':'Berlin','register_type':'HRB','register_number':'1',**extra}


def test_target_count_requires_strong_explicit_identity_not_domain_or_pages_alone():
    assert benchmark_identity_corroborated(facts())
    assert not benchmark_identity_corroborated(facts(identity_match=False))
    assert not benchmark_identity_corroborated(facts(legal_form=None))
    assert not benchmark_identity_corroborated(facts(legal_name=None))
    assert not benchmark_identity_corroborated(facts(register_court=None,registered_address=None))
    assert benchmark_identity_corroborated(facts(register_court=None))


@pytest.mark.parametrize('conflict',[{'field':'legal_name'},{'field':'company_identity'},{'field':'registered_address'},{'field':'unrecognized'},{} ,'malformed'])
def test_identity_and_unknown_conflicts_withhold_target_count(conflict):
    assert not benchmark_identity_corroborated(facts(conflicts=[conflict]))


def test_contact_only_conflict_does_not_erase_supported_legal_identity():
    assert benchmark_identity_corroborated(facts(conflicts=[{'field':'contacts.email'},{'field':'roles.phone'}]))


def test_strict_company_grouping_no_domain_only_or_conflicting_register_merge():
    a=benchmark_identity(facts());b=benchmark_identity(facts(legal_name='Beta GmbH',register_number='2'))
    assert not same_benchmark_company(a,b)
    assert same_benchmark_company(a,benchmark_identity(facts()))
    a['court']='';b={**a,'address':'Different city'}
    assert not same_benchmark_company(a,b)


def test_disk_index_is_pairwise_no_transitive_identity_bridge(tmp_path):
    index=IdentityIndex(tmp_path/'index.sqlite')
    try:
        a=benchmark_identity(facts());b={**a,'court':'','reg_type':'','reg_number':''};c={**a,'reg_number':'2'}
        first=index.add('company','a',a,same_benchmark_company)
        assert index.add('company','b',b,same_benchmark_company)==first
        assert index.add('company','c',c,same_benchmark_company)!=first
    finally:index.db.close()


def test_summary_never_counts_unassessed_or_uncorroborated_toward_target(tmp_path):
    index=IdentityIndex(tmp_path/'index.sqlite')
    try:
        entries=[(1,'a','group-a','run1','a','qualified',1,1,'fresh_live_crawl'),
                 (2,'a2','group-a','run2','a','needs_review',0,1,'no_website_evidence_assessed'),
                 (3,'b','group-b','run1','b','needs_review',0,0,'fresh_live_attempt_no_pages'),
                 (4,'c','group-c','run1','c','needs_review',1,0,'fresh_live_crawl')]
        index.db.executemany('INSERT INTO companies VALUES(?,?,?,?,?,?,?,?,?)',entries)
        index.db.executemany('INSERT INTO persons VALUES(?,?,?,?,?,?,?,?)',[
          ('a','person1',1,1,1,0,0,'P1'),('a','person2',1,1,0,1,0,'P3'),('a','person3',1,1,0,0,0,'P2')])
        result=index.summary()
        assert result['actually_investigated_unique_corroborated_companies']==1
        assert result['website_evidence_evaluated_unique_groups']==2
        assert result['conservative_unique_company_groups']==3
        assert result['unique_group_outcomes']=={'qualified':1,'needs_review':2}
        assert result['qualified_relevant_decision_makers']==3
        assert result['qualified_relevant_published_individual_email_people']==1
        assert result['pipeline_qualified_snapshot_observations']==1
        assert result['strict_identity_supported_qualified_company_groups']==1
        assert result['published_individual_email_percent']==33.33
        assert result['generated_unverified_percent']==33.33
    finally:index.db.close()


def test_pipeline_qualified_rows_do_not_inflate_strict_identity_target(tmp_path):
    index=IdentityIndex(tmp_path/'index.sqlite')
    try:
        index.db.executemany('INSERT INTO companies VALUES(?,?,?,?,?,?,?,?,?)',[
          (1,'a','legal-a','run','a','qualified',1,1,'fresh_live_crawl'),
          (2,'b','unresolved-b','run','b','qualified',1,0,'fresh_live_crawl')])
        result=index.summary()
        assert result['pipeline_qualified_snapshot_observations']==2
        assert result['page_evaluated_snapshot_observations']==2
        assert result['actually_investigated_unique_corroborated_companies']==1
        assert result['strict_identity_supported_qualified_company_groups']==1
        assert result['pipeline_qualified_observations_without_strict_target_identity_support']==1
        assert result['pipeline_qualified_candidate_groups_without_strict_identity_support']==1
        assert result['unique_group_outcomes']=={'qualified':2}
    finally:index.db.close()


def test_source_layers_do_not_rebrand_cache_as_fresh_crawl():
    data={'crawl':{'attempted':True,'page_count':2}}
    assert source_mode(data,{})=='fresh_live_crawl'
    assert source_mode({**data,'cache_reused':True},{})=='cached_extraction'
    assert source_mode(data,{'evidence_replay_of':'previous'})=='retained_evidence_replay'
    assert source_mode({'crawl':{'attempted':True,'page_count':0}},{})=='fresh_live_attempt_no_pages'


def test_email_date_comes_from_selected_email_proof_not_role_company_timestamp():
    person={'collected':'2026-11-20T11:00:00Z','evidence':[
      {'field':'roles','value':{'name':'Anna Beispiel','title':'CEO'},'url':'https://alpha.example.org/impressum','retrieved':'2026-11-20T11:00:00Z'},
      {'field':'roles.email','value':'anna@alpha.example.org','url':'https://alpha.example.org/team','retrieved':'2026-11-01T10:00:00Z'}]}
    state={'email':'anna@alpha.example.org','email_source_url':'https://alpha.example.org/team'}
    assert publication_dates(person,state)==['2026-11-01T10:00:00Z']
    assert publication_dates(person,{**state,'email':'other@alpha.example.org'})==[]


@pytest.mark.parametrize('value',['=HYPERLINK("bad")','+49123','-cmd','@SUM(1)','\t=evil','\ufeff=evil'])
def test_csv_literals_cannot_become_spreadsheet_formulas(value):
    assert csv_safe(value).startswith("'")


def test_streamed_output_preserves_json_and_escapes_csv_without_mutation(tmp_path):
    row={'company_id':'0001','value':'=bad','missing':None};before=copy.deepcopy(row)
    output=Output(tmp_path)
    output.emit('companies',row,['company_id','value','missing']);output.close()
    assert row==before
    assert json.loads((tmp_path/'companies.jsonl').read_text(encoding='utf-8'))==row
    assert "'=bad" in (tmp_path/'companies.csv').read_text(encoding='utf-8-sig')


def test_checkpoint_scope_is_explicit_and_preserves_order(tmp_path):
    path=tmp_path/'checkpoint.json';path.write_text(json.dumps({'runs':{'first':{'id':'run-a'},'second':{'id':'run-b'}}}),encoding='utf-8')
    assert selected_run_ids(None,path)==['run-a','run-b']
    assert selected_run_ids(['run-b'],path)==['run-b']
    with pytest.raises(ValueError,match='outside'):selected_run_ids(['unrelated'],path)
    with pytest.raises(ValueError,match='Repeated'):selected_run_ids(['run-a','run-a'],path)
    with pytest.raises(ValueError,match='required'):selected_run_ids([])


def test_actual_generation_metadata_directory_preserves_hash_and_http_status(tmp_path):
    folder=tmp_path/'workbooks';folder.mkdir()
    for generation in (1,2):
        path=folder/f'run-generation-{generation}.json'
        path.write_text(json.dumps({'run_id':'run-a','generation':generation,'path':f'generation-{generation}.xlsx','sha256':'actualhash','bytes':123,'download_http_status':200}),encoding='utf-8')
    result=workbook_inputs(folder)
    assert [r['generation'] for r in result]==[1,2]
    assert result[0]['download_http_status']==200 and result[0]['sha256']=='actualhash'
    assert result[0]['path']==str(folder/'generation-1.xlsx')


@pytest.mark.parametrize('outcome,identified,relevant,expected',[
  ('qualified',True,True,True),('qualified',True,False,True),
  ('qualified',False,True,False),('needs_review',True,True,False)])
def test_primary_provider_cohort_includes_all_identified_not_only_relevant(outcome,identified,relevant,expected):
    assert comparison_person_eligible(outcome,{'is_decision_maker':identified,'is_relevant_decision_maker':relevant}) is expected
