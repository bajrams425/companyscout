"""Audit projection cannot join a new legal entity by a fallback source hash."""
import runpy
from pathlib import Path
import pytest

continuity=runpy.run_path(str(Path(__file__).resolve().parents[1]/'build-executive-quality-cohort.py'))['continuity']


def original():
    return {'legal_name':'Fictional Example GmbH','legal_form':'GmbH','website':'https://example.invalid/',
            'legal_notice_urls':['https://example.invalid/impressum']}


def test_identical_consistent_published_identity_is_linkable():
    assert continuity(original(),original(),{'exact_identity_key_match':True})['review_required'] is False


@pytest.mark.parametrize('change',[
    {'legal_name':'Other Company GmbH'}, {'legal_form':'AG'}, {'website':'https://other.invalid/'},
    {'register_number':'2'}, {'legal_name':None},
])
def test_fallback_source_hash_never_overrides_identity_contradiction(change):
    old=original();new={**old,**change}
    if 'register_number' in change:old['register_number']='1'
    assert continuity(old,new,{'exact_identity_key_match':True})['status']=='unresolved_identity_link'
