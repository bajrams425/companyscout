import copy,os
import pytest
from sqlalchemy import select,delete
from app.db import DB,Profile,Run
from app import cli
from .test_integration import environment

pytestmark=[pytest.mark.integration,pytest.mark.skipif(os.environ.get('RUN_INTEGRATION')!='1',reason='Isolated real database required')]


def test_adding_explicit_profiles_preserves_existing_edits_and_run_snapshots(environment,monkeypatch):
    uid,rid=environment
    keys=sorted({k for *_,categories in cli.DEFAULTS for k in categories})
    monkeypatch.setattr('app.sources.taxonomy',lambda:{'keys':keys,'url':'OFFLINE FIXTURE','sha256':'OFFLINE FIXTURE'})
    with DB() as db:
        initial=set(db.scalars(select(Profile.id)));existing=db.scalar(select(Profile).where(Profile.name=='Marketing consulting'))
        if existing is None:
            existing=Profile(name='Marketing consulting',config={'keywords':['OFFLINE user edited term'],'exclusions':['OFFLINE exclusion'],'taxonomy':['b2b_marketing_consultant']});db.add(existing);db.flush()
        saved_id=existing.id;saved_config=copy.deepcopy(existing.config)
        frozen={'include_review':True,'profiles':[{'id':existing.id,'name':existing.name,**saved_config}]}
        db.get(Run,rid).config=frozen;db.commit()
    try:
        cli.seed_profiles()
        with DB() as db:ids={p.name:p.id for p in db.scalars(select(Profile))}
        cli.seed_profiles()
        with DB() as db:
            assert ids=={p.name:p.id for p in db.scalars(select(Profile))}
            assert db.get(Profile,saved_id).config==saved_config
            assert db.get(Run,rid).config==frozen
            assert {'Marketing agencies & services','Process automation & IT consulting'}<=set(ids)
    finally:
        with DB() as db:
            created=set(db.scalars(select(Profile.id)))-initial
            if created:db.execute(delete(Profile).where(Profile.id.in_(created)))
            db.commit()
