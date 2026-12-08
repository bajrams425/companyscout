"""Generic category-gate regressions using the real Parquet/SQL adapter."""
import copy,io
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from shapely.geometry import box,mapping
from app import discovery
from app.cli import DEFAULTS
from app.config import settings


def preset(name):
    return next({'name':n,'keywords':words,'exclusions':excluded,'taxonomy':keys} for n,words,excluded,keys in DEFAULTS if n==name)


@pytest.mark.parametrize('names,alternate,inside,expected',[
    (['Marketing consulting'],None,True,0),
    (['IT consulting','Marketing consulting'],None,True,0),
    (['Marketing agencies & services'],None,True,1),
    (['IT consulting','Marketing agencies & services'],None,True,1),
    (['Process automation & IT consulting'],None,True,0),
    (['Marketing consulting'],['b2b_marketing_consultant'],True,1),
    (['Marketing agencies & services'],None,False,0),
])
def test_category_gate_is_explicit_before_ranking(monkeypatch,tmp_path,names,alternate,inside,expected):
    taxonomy=pa.struct([('primary',pa.string()),('hierarchy',pa.list_(pa.string())),('alternates',pa.list_(pa.string()))])
    table=pa.table({'id':['fictional-agency'],'names':[{'primary':'Fictional Agency GmbH'}],
                    'taxonomy':pa.array([{'primary':'marketing_agency','hierarchy':['services_and_business','professional_service','marketing_agency'],'alternates':alternate}],type=taxonomy),
                    'bbox':[{'xmin':13.4,'ymin':52.52}], 'geometry':[b'OFFLINE FIXTURE'],
                    'sources':[[{'dataset':'OFFLINE FIXTURE'}]],'websites':[['https://fixture.example.org/']]})
    stream=io.BytesIO();pq.write_table(table,stream);raw=stream.getvalue()
    monkeypatch.setattr(discovery,'RangeFile',lambda *args:io.BytesIO(raw))
    monkeypatch.setattr(discovery,'get_json',lambda url:{'bbox':[13,52,14,53],'assets':{'aws':{'href':'https://official.example/fixture.parquet','file:size':len(raw)}}})
    monkeypatch.setattr(settings,'data_dir',tmp_path)
    config={'profiles':[preset(n) for n in names],'geometry':mapping(box(13.3,52.5,13.5,52.6) if inside else box(13.6,52.5,13.8,52.6)),'max_candidates':200}
    dataset={'release':'OFFLINE FIXTURE','taxonomy':{'keys':sorted({k for *_,keys in DEFAULTS for k in keys})},'collection':{'links':[{'rel':'item','href':'fixture'}]}}
    result=discovery.discover({'config':config,'dataset':dataset})
    assert len(result['candidates'])==expected


def test_narrow_defaults_stay_narrow_and_broader_choices_are_separate():
    assert preset('IT consulting')['taxonomy']==['it_consultant']
    assert preset('Marketing consulting')['taxonomy']==['b2b_marketing_consultant']
    assert set(preset('Marketing agencies & services')['taxonomy'])=={'marketing_agency','advertising_agency','internet_marketing_service','b2b_marketing_consultant'}
    assert set(preset('Process automation & IT consulting')['taxonomy'])=={'automation_service','it_consultant'}
