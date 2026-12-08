"""Offline comparison mechanics; no database, provider or source access."""
import importlib.util
from pathlib import Path


path=Path(__file__).resolve().parents[1]/'compare-national-manual.py'
spec=importlib.util.spec_from_file_location('manual_paired_fixture',path)
audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)


def test_academic_spelling_normalization_does_not_join_different_names():
    assert audit.name_key('Dr.Sven Beispiel')==audit.name_key('Dr. Sven Beispiel')
    assert audit.name_key('Dipl. Inf. (FH) Jürgen Muster')==audit.name_key('Jürgen Muster')
    assert audit.name_key('Jürgen Must')!=audit.name_key('Jürgen Muster')


def test_partial_published_surnames_are_preserved_but_not_complete_name_recall_targets():
    assert not audit.complete_person_name('Ben B.') and not audit.complete_person_name('Sarah G.')
    assert audit.complete_person_name('Dr.Sven Beispiel')
    label={'case':1,'people':[{'name':'Ben B.','expected_tier':'P3','actual_roles':['Entwicklung']}]}
    result=audit.compare_claims(label,[],{})
    assert result['expected_complete_priority_people']==0
    assert audit.source_people(label)[0]['name']=='Ben B.'


def test_manual_policy_adjudication_is_exact_and_preserves_source_fact():
    label={'case':3,'people':[{'name':'Anna Beispiel','priority':'P1','actual_role':'Vertreten durch'},
                             {'name':'Felix Muster','priority':'P1','actual_role':'Geschäftsführer'}]}
    policies=[{'case':3,'name':'Anna Beispiel','adjudicated_priority':None}]
    people=audit.source_people(label,policies)
    assert people[0]['manual_priority'] is None and people[0]['source_roles']==['Vertreten durch']
    assert people[1]['manual_priority']=='P1'
    assert label['people'][0]['priority']=='P1'


def test_missing_person_is_separate_from_incorrect_asserted_person_or_email():
    label={'case':1,'people':[{'name':'Anna Beispiel','expected_tier':'P1','actual_roles':['Geschäftsführerin'],
                            'individual_email':'anna@example.org'},
                            {'name':'Felix Muster','expected_tier':'P2','actual_roles':['Head of IT']}]}
    people=[{'name':'Anna Beispiel','title':'Geschäftsführerin','priority':'P1','is_decision_maker':True,
             'email':'anna@example.org','email_classification':'publicly_attributed_work_email'},
            {'name':'Projektbeispiel NORD','title':'Schulung','priority':'P3','is_decision_maker':True}]
    result=audit.compare_claims(label,people,{})
    assert result['counts']['claimed_people']==2 and result['counts']['source_supported_names']==1
    assert result['expected_complete_priority_people']==2
    assert result['expected_priority_people_captured_as_named_people']==1
    assert result['missing_expected_priority_people'][0]['name']=='Felix Muster'
    assert result['counts']['automatically_matched_source_email_associations']==1


def test_generated_address_is_never_a_published_email_claim():
    result=audit.compare_claims({'case':1,'people':[]},
        [{'name':'Anna Beispiel','email':'anna@example.org','email_classification':'generated_unverified'}],{})
    assert result['counts']['asserted_published_email_associations']==0


def test_source_correspondence_never_uses_shared_domain_or_name():
    original={'candidate_ids':['source-a']}
    possibilities=[{'id':'one','data':{'candidate_ids':['source-b'],'website':'https://same.example'}},
                   {'id':'two','data':{'candidate_ids':['source-a'],'website':'https://other.example'}}]
    assert [r['id'] for r in audit.select_corrected_snapshot(original,possibilities)]==['two']
    possibilities.append({'id':'three','data':{'candidate_ids':['source-a']}})
    assert len(audit.select_corrected_snapshot(original,possibilities))==2
