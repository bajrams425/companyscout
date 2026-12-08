"""Offline synthetic mechanics only; no paid reference or provider calls."""
import copy
import pytest
from app.benchmark import compare, compare_people, person_records, records, read_tables


def companies(name='Alpha GmbH', company_id='alpha', host='alpha.example.org'):
    return records([{'Company ID':company_id,'Legal name':name,'Website':'https://'+host}])


def person(name='Anna Beispiel', email='anna.beispiel@alpha.example.org', **extra):
    return {'Company ID':'alpha','Person name':name,'Published role':'Geschäftsführerin',
            'Individual email':email,'Email classification':'publicly_attributed_work_email',
            'Email source URL':'https://alpha.example.org/team','Email source date':'2026-11-20T10:00:00+00:00',
            'Identified decision-maker':True,'Relevant decision-maker':True,**extra}


def comparison(left,right):
    lc,rc=companies(),companies(company_id='provider-alpha')
    right=[{**r,'Company ID':'provider-alpha'} for r in right]
    return compare_people(lc,rc,person_records(left,lc),person_records(right,rc,provider=True))


def test_provider_validation_is_claim_not_publication_or_deliverability():
    result=comparison([person()],[person(**{'Provider validation':'valid'})])
    assert result['matched_people']==1
    metrics=result['matched_cohort']
    assert metrics['companyscout']['published_individual_email_people']==1
    assert metrics['provider']['provider_reported_individual_email_people']==1
    assert metrics['provider']['published_individual_email_percent'] is None
    assert metrics['provider']['published_individual_email_people']==0
    assert result['provider_validation_claims']=={'valid':1}
    assert result['independently_verified_deliverability'] is None
    assert result['reported_paid_coverage']['status'].startswith('user_reported_unconfirmed')


@pytest.mark.parametrize('field,value',[
    ('Email source URL',''),('Email source URL','file:///private'),
    ('Email source date',''),('Email source date','2026-99-99'),
    ('Email classification','verified'),('Email classification','generic_company_email')])
def test_populated_address_without_exact_publication_proof_stays_uncertain(field,value):
    row=person(**{field:value})
    result=comparison([row],[person()])
    assert result['matched_cohort']['companyscout']['published_individual_email_people']==0
    assert result['matched_cohort']['companyscout']['uncertain_individual_email_people']==1


def test_generic_addresses_are_not_individual_coverage_even_on_named_rows():
    result=comparison([person(email='info@alpha.example.org')],[person(email='office@alpha.example.org')])
    assert result['matched_people']==1  # exact actual role corroborates identity
    assert result['matched_cohort']['companyscout']['without_individual_email_people']==1
    assert result['matched_cohort']['provider']['without_individual_email_people']==1


def test_generated_suggestion_cannot_support_person_identity_match():
    left=person(**{'Generate':True,'Published role':'Geschäftsführerin'})
    right=person(**{'Published role':'CEO'})
    result=comparison([left],[right])
    assert result['matched_people']==0 and result['requires_human_matching_review']
    assert result['companyscout_all_supplied_people']['generated_unverified_people']==1


def test_two_addresses_same_person_do_not_double_coverage():
    left=[person(),person(email='a.beispiel@alpha.example.org')]
    right=[person(),person(email='a.beispiel@alpha.example.org')]
    result=comparison(left,right)
    assert result['matched_people']==1
    assert result['matched_cohort']['companyscout']['unique_person_company_groups']==1
    assert result['matched_cohort']['companyscout']['published_individual_email_people']==1


def test_same_names_without_exact_role_or_non_generated_email_require_review():
    left=person(email='',**{'Published role':'Head of IT'})
    right=person(email='',**{'Published role':'CEO'})
    result=comparison([left],[right])
    assert result['matched_people']==0
    assert result['requires_human_matching_review'][0]['decision']=='human_review_same_name_no_support'


def test_distinct_legal_entities_on_shared_domain_never_match_people():
    lc,rc=companies(),companies(name='Beta GmbH',company_id='provider-alpha')
    left=person_records([person()],lc)
    right=person_records([{**person(),'Company ID':'provider-alpha'}],rc,provider=True)
    result=compare_people(lc,rc,left,right)
    assert result['company_overlap']==result['matched_people']==0


def test_initials_are_not_expanded_or_fuzzy_matched():
    result=comparison([person(name='Anna Beispiel')],[person(name='A. Beispiel')])
    assert result['matched_people']==0


def test_conflicting_registry_blocks_company_person_match():
    lc,rc=companies(),companies(company_id='provider-alpha')
    lc[0].update(court='Berlin',reg_type='HRB',reg_number='1')
    rc[0].update(court='Berlin',reg_type='HRB',reg_number='2')
    result=compare_people(lc,rc,person_records([person()],lc),person_records([{**person(),'Company ID':'provider-alpha'}],rc,provider=True))
    assert result['matched_people']==0


def test_no_cartesian_register_conflicts_for_unrelated_companies():
    left=records([{'Legal name':'Alpha GmbH','Website':'https://alpha.example.org','Register court':'Berlin','Register type':'HRB','Register number':'1'}])
    right=records([{'Legal name':'Beta GmbH','Website':'https://beta.example.org','Register court':'Hamburg','Register type':'HRB','Register number':'2'}])
    result=compare(left,right)
    assert result['overlap']==0 and result['requires_human_matching_review']==[]


def test_multipart_global_rows_and_file_hashes_preserved(tmp_path):
    paths=[]
    for i in range(2):
        p=tmp_path/f'part-{i}.csv';p.write_text(f'Legal name,Website\nTest{i} GmbH,https://test{i}.example.org\n',encoding='utf-8');paths.append(p)
    rows,meta=read_tables(paths)
    assert len(rows)==2 and [m['global_first_row'] for m in meta]==[2,3]
    assert all(len(m['sha256'])==64 for m in meta)


def test_person_table_is_not_mutated_and_non_person_rows_not_counted():
    rows=[person(),{'Company ID':'alpha','Entity type':'company','Person name':'Alpha GmbH'}]
    before=copy.deepcopy(rows)
    parsed=person_records(rows,companies())
    assert rows==before and len(parsed)==1


def test_name_only_company_join_is_rejected():
    with pytest.raises(ValueError,match='unambiguously'):
        person_records([{**person(),'Company ID':'','Company legal name':'Alpha GmbH'}],companies())
