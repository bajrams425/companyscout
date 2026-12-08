import copy
import json
import os
import subprocess
import sys
import time
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select,delete,text
from app.db import DB,User,Run,Company,Snapshot,Candidate,Session,Export,ManualCheck,Suppression,now
from app.auth import hasher
from app.config import settings
from app.main import app
from app.jobs import queue,persist_result,child,Cancelled,recover
from app.exporting import generate_export
from app.extraction import extract
from app.privacy import suppress_contact,suppress_company
from .fixtures import CANDIDATE,CRAWL,PROFILE

pytestmark=[pytest.mark.integration,pytest.mark.skipif(os.environ.get('RUN_INTEGRATION')!='1',reason='Explicit real infrastructure test required')]


def persist_fixture(run_id):
    with DB() as db:
        run=db.get(Run,run_id);run.status='running';run.heartbeat=now();db.commit()
        candidate=Candidate(run_id=run_id,source_id=CANDIDATE['source_id'],data=CANDIDATE);db.add(candidate);db.commit();cid=candidate.id
    persist_result(run_id,cid,extract(CANDIDATE,CRAWL,[PROFILE],['GmbH & Co. KG']))
    with DB() as db:
        run=db.get(Run,run_id);run.status='completed';run.finished=now();db.commit()
    generate_export(run_id)


def test_suppress_a_historical_uri_contact_after_current_format_changes(environment):
    from app.qualification import normalise_retained_facts
    uid,rid=environment
    encoded='+49%20(0)%2030%20233%20211%20760'
    old=extract(CANDIDATE,CRAWL,[PROFILE],['GmbH & Co. KG'])
    old['roles']=[];old['contacts']=[{'kind':'phone','value':encoded,'association':'company'}]
    old['evidence']=[{'field':'contacts','value':copy.deepcopy(old['contacts'][0]),'url':'https://fixture.example.org/impressum','retrieved':old['collected'],'method':'DOM rules','context':'Published telephone link'}]
    with DB() as db:
        candidate=Candidate(run_id=rid,source_id=CANDIDATE['source_id'],data=CANDIDATE);db.add(candidate);db.commit();candidate_id=candidate.id
    persist_result(rid,candidate_id,old)
    with DB() as db:
        snap=db.scalar(select(Snapshot).where(Snapshot.run_id==rid));company=db.get(Company,snap.company_id)
        current=copy.deepcopy(company.data);normalise_retained_facts(current);company.data=current;db.commit()
        assert company.data['contacts'][0]['value']!=encoded
        suppress_contact(db,company,encoded,uid)
        assert not company.data['contacts'] and not db.get(Snapshot,snap.id).data['contacts']
        db.commit()
    # A later real parsing of the encoded publication remains suppressed.
    current=copy.deepcopy(old);normalise_retained_facts(current)
    persist_result(rid,candidate_id,current)
    with DB() as db:
        snap=db.scalar(select(Snapshot).where(Snapshot.run_id==rid))
        assert not snap.data['contacts'] and not db.get(Company,snap.company_id).data['contacts']


def test_export_endpoint_regenerates_older_workbook_format(environment,monkeypatch):
    from types import SimpleNamespace
    from app import main
    uid,rid=environment
    persist_fixture(rid)
    with DB() as db:
        old=db.scalar(select(Export).where(Export.run_id==rid));old_id=old.id
        old.manifest={**old.manifest,'export_version':'legacy-format'}
        username=db.get(User,uid).username;db.commit()
    calls=[];q=queue()
    fake=SimpleNamespace(connection=q.connection,serializer=q.serializer,enqueue=lambda *a,**kw:calls.append((a,kw)))
    with TestClient(app) as client:
        csrf=client.post('/api/auth/login',json={'username':username,'password':'offline-test-password'}).json()['csrf']
        monkeypatch.setattr(main,'queue',lambda:fake)
        response=client.post('/api/runs/'+rid+'/export',json={},headers={'x-csrf-token':csrf})
        assert response.status_code==200 and response.json()['status']=='queued'
        assert calls[0][0]==('app.exporting.generate_export',rid)
        new_id=generate_export(rid)
        assert new_id!=old_id
        response=client.post('/api/runs/'+rid+'/export',json={},headers={'x-csrf-token':csrf})
        assert response.json()['status']=='ready' and response.json()['url'].endswith(new_id)


@pytest.mark.parametrize('contradiction',[False,True])
def test_same_register_post_crawl_merge_reviews_conflicts_but_preserves_good_office(environment,contradiction):
    uid,rid=environment
    first={**copy.deepcopy(CANDIDATE),'source_id':'fixture:first:'+rid}
    second={**copy.deepcopy(CANDIDATE),'source_id':'fixture:second:'+rid,'websites':['https://other.example.org/']}
    def parsed(candidate,name,url):
        html='<h1>'+name+'</h1><p>IT-Beratung</p><p>Teststraße 1</p><p>10115 Berlin</p><p>Amtsgericht Berlin, HRB 98765</p>'
        return extract(candidate,{'pages':[{'url':url,'html':html}],'attempted':True},[PROFILE],['GmbH'])
    a=parsed(first,'Test Nordstern GmbH','https://fixture.example.org/impressum')
    b=parsed(second,'Test Nordstern Beratung GmbH' if contradiction else 'Test Nordstern GmbH','https://other.example.org/impressum')
    if not contradiction:b.update(outcome='needs_review',profiles=[],reasons=['Less evidence at the second office.'])
    with DB() as db:
        ca=Candidate(run_id=rid,source_id=first['source_id'],data=first);cb=Candidate(run_id=rid,source_id=second['source_id'],data=second)
        db.add_all([ca,cb]);db.commit();ids=[ca.id,cb.id]
    persist_result(rid,ids[0],a);persist_result(rid,ids[1],b)
    with DB() as db:
        rows=list(db.scalars(select(Snapshot).where(Snapshot.run_id==rid)))
        assert len(rows)==1
        assert rows[0].outcome==('needs_review' if contradiction else 'qualified')
        if contradiction:
            assert rows[0].data['legal_name'] is None
            assert {c['url'] for c in rows[0].data['published_legal_names']}=={'https://fixture.example.org/impressum','https://other.example.org/impressum'}


@pytest.mark.parametrize('incoming_kind',['fetched','cached','access_failed'])
def test_weaker_office_preserves_own_candidate_crawl_audit_while_qualified_snapshot_wins(environment,incoming_kind):
    uid,rid=environment
    first={**copy.deepcopy(CANDIDATE),'name':'Nordstern Test GmbH','source_id':'fixture:audit:first:'+rid}
    second={**copy.deepcopy(first),'source_id':'fixture:audit:second:'+rid,'websites':['https://branch.example.org/']}
    def parsed(candidate,url):
        html='<h1>Nordstern Test GmbH</h1><p>IT-Beratung</p><p>Teststraße 1</p><p>10115 Berlin</p><p>Amtsgericht Berlin, HRB 98765</p>'
        return extract(candidate,{'pages':[{'url':url,'html':html,'retrieved':'2026-11-20T10:00:00+00:00'}],
                                  'attempted':True},[PROFILE],['GmbH'])
    strong=parsed(first,'https://fixture.example.org/impressum')
    weak=parsed(second,'https://branch.example.org/impressum')
    assert strong['outcome']=='qualified'
    strong['crawl'].update(page_count=8,requests=30,errors=[])
    weak.update(outcome='needs_review',profiles=[],reasons=['Less service evidence at this office.'])
    weak['crawl'].update(attempted=incoming_kind!='cached',page_count=0 if incoming_kind=='access_failed' else 2,
                         requests=0 if incoming_kind=='cached' else 4,errors=['HTTP503: a branch page was unavailable.'],
                         url_rejections=[{'value':'ftp://branch.example.org/old','reason':'Unsupported URL scheme.'}])
    if incoming_kind=='cached':weak['cache_reused']=True
    expected=copy.deepcopy({k:v for k,v in weak['crawl'].items()
                          if k in ('attempted','skip_reason','errors','requests','page_count','url_rejections')})
    with DB() as db:
        ca=Candidate(run_id=rid,source_id=first['source_id'],data=first)
        cb=Candidate(run_id=rid,source_id=second['source_id'],data=second)
        db.add_all([ca,cb]);db.commit();first_id,second_id=ca.id,cb.id
    persist_result(rid,first_id,strong)
    persist_result(rid,second_id,weak)
    with DB() as db:
        snapshots=list(db.scalars(select(Snapshot).where(Snapshot.run_id==rid)))
        assert len(snapshots)==1 and snapshots[0].outcome=='qualified'
        assert snapshots[0].data['crawl']['page_count']==8,'The stronger company snapshot must still win.'
        first_audit=db.get(Candidate,first_id).data
        second_audit=db.get(Candidate,second_id).data
        assert first_audit['crawl_decision']['page_count']==8
        assert first_audit['crawl_decision']['errors']==[]
        assert second_audit['crawl_decision']==expected
        expected_processing='cache_reused' if incoming_kind=='cached' else 'website_attempt_failed' if incoming_kind=='access_failed' else 'website_fetched'
        assert second_audit['processing_decision']==expected_processing
        assert db.get(Run,rid).counters['qualified']==1 and db.get(Run,rid).counters['processed']==2


@pytest.fixture
def environment():
    with DB() as db:
        u=User(username='offline-test-'+str(time.time_ns()),password_hash=hasher.hash('offline-test-password'))
        db.add(u);db.commit()
        r=Run(user_id=u.id,title='OFFLINE TEST integration',config={'include_review':True},status='queued');db.add(r);db.commit()
        uid,rid=u.id,r.id
    yield uid,rid
    with DB() as db:
        company_ids=list(db.scalars(select(Snapshot.company_id).where(Snapshot.run_id==rid)))
        for e in db.scalars(select(Export).where(Export.run_id==rid)):(settings.data_dir/'exports'/f'{e.id}.xlsx').unlink(missing_ok=True)
        db.execute(delete(Export).where(Export.run_id==rid));db.execute(delete(Snapshot).where(Snapshot.run_id==rid));db.execute(delete(Candidate).where(Candidate.run_id==rid));db.execute(delete(Run).where(Run.id==rid))
        db.execute(delete(ManualCheck).where(ManualCheck.actor_id==uid));db.execute(delete(Suppression).where(Suppression.actor_id==uid));db.execute(delete(Session).where(Session.user_id==uid));db.execute(delete(User).where(User.id==uid))
        for cid in company_ids:
            if not db.scalar(select(Snapshot.id).where(Snapshot.company_id==cid)):db.execute(delete(Company).where(Company.id==cid))
        db.commit()


def test_rq_roundtrip_snapshot_auth_and_suppression(environment):
    uid,rid=environment
    from rq import Queue
    from rq.serializers import JSONSerializer
    q=Queue('integration-'+rid,connection=queue().connection,serializer=JSONSerializer)
    job=q.enqueue('tests.test_integration.persist_fixture',rid,job_timeout=90)
    # A real separate RQ worker uses the real Valkey queue, not a synchronous mock.
    proc=subprocess.run(['rq','worker',q.name,'--burst','--url',settings.valkey_url,'--serializer','json'],capture_output=True,timeout=120)
    job.refresh();assert job.is_finished,proc.stderr.decode()
    with DB() as db:
        s=db.scalar(select(Snapshot).where(Snapshot.run_id==rid));assert s and s.outcome=='qualified';cid=s.company_id;frozen=json.dumps(s.data,sort_keys=True)
        c=db.get(Company,cid);new=dict(c.data);new['legal_name']='Later update GmbH';c.data=new;db.commit()
        assert json.dumps(db.get(Snapshot,s.id).data,sort_keys=True)==frozen
        exp=db.scalar(select(Export).where(Export.run_id==rid));eid=exp.id
        username=db.get(User,uid).username
    with TestClient(app) as client:
        assert client.get('/api/runs').status_code==401
        assert client.get('/api/exports/'+eid).status_code==401
        response=client.post('/api/auth/login',json={'username':username,'password':'offline-test-password'})
        assert response.status_code==200
        csrf=response.json()['csrf']
        assert 'HttpOnly' in response.headers['set-cookie'] and 'SameSite=strict' in response.headers['set-cookie']
        assert client.post('/api/companies/'+cid+'/checks',json={'claim':'status','state':'manually_verified','reference':'document test','notes':'Checked fixture'}).status_code==403
        assert client.get('/api/exports/'+eid).content.startswith(b'PK')
        check={'claim':'identity/registration','state':'manually_verified','reference':'official document reference TEST','notes':'OFFLINE TEST: verified only the fixture identity; source contact anna@fixture.example.org.'}
        assert client.post('/api/companies/'+cid+'/checks',json=check,headers={'x-csrf-token':csrf}).status_code==200
        assert client.post('/api/companies/'+cid+'/suppress-contact',json={'value':'anna@fixture.example.org'},headers={'x-csrf-token':csrf}).status_code==200
        assert client.get('/api/exports/'+eid).status_code==404
        assert 'anna@fixture.example.org' not in json.dumps(client.get('/api/companies/'+cid,params={'run_id':rid}).json())
        # Reprocessing a checkpoint stays idempotent and cannot reintroduce contacts.
        with DB() as db: candidate=db.scalar(select(Candidate).where(Candidate.run_id==rid));candidate_id=candidate.id
        persist_result(rid,candidate_id,extract(CANDIDATE,CRAWL,[PROFILE],['GmbH & Co. KG']))
        with DB() as db:
            assert len(db.scalars(select(Snapshot).where(Snapshot.run_id==rid)).all())==1
            assert 'anna@fixture.example.org' not in json.dumps(db.get(Company,cid).data)
        new_eid=generate_export(rid);assert new_eid!=eid
        assert client.post('/api/companies/'+cid+'/suppress',headers={'x-csrf-token':csrf}).status_code==200
        assert client.get('/api/companies/'+cid,params={'run_id':rid}).status_code==404
        assert client.get('/api/exports/'+new_eid).status_code==404


def test_cancellation_terminates_process_and_stale_recovery(environment,tmp_path):
    _,rid=environment
    with DB() as db:
        run=db.get(Run,rid);run.status='running';run.cancel_requested=True;db.commit()
    # Real child is launched then cancelled. PID recorded before process group teardown.
    from app import jobs
    recorded=[]
    real=jobs.subprocess.Popen
    def capture(*a,**kw):
        p=real(*a,**kw);recorded.append(p);return p
    original=jobs.subprocess.Popen;jobs.subprocess.Popen=capture
    try:
        with pytest.raises(Cancelled):child('timeit',['-n','100000000','sum(range(100))'],rid,60,512,tmp_path)
    finally:jobs.subprocess.Popen=original
    assert recorded and recorded[0].poll() is not None
    from datetime import timedelta
    with DB() as db:
        r=db.get(Run,rid);r.status='running';r.cancel_requested=False;r.heartbeat=now()-timedelta(minutes=5);db.commit()
    recover()
    with DB() as db:assert db.get(Run,rid).status=='interrupted'


def test_resume_checkpoints_and_multiple_offices(environment,monkeypatch):
    from app import jobs
    from tests.fixture_worker import fixture_child
    from shapely.geometry import box,mapping
    uid,rid=environment
    config={'source':'overture','profiles':[PROFILE],'legal_forms':['GmbH & Co. KG'],'geometry':mapping(box(13,52,14,53)),'max_candidates':10,'max_websites':5,'max_pages':3,'target_results':10,'refresh':True,'include_review':True}
    with DB() as db:
        r=db.get(Run,rid);r.config=config;db.commit()
    monkeypatch.setattr(jobs,'child',fixture_child)
    monkeypatch.setattr(jobs,'resolve_release',lambda override='':{'release':'OFFLINE TEST FIXTURE','collection':{}})
    monkeypatch.setattr(jobs,'taxonomy',lambda:{'keys':['it_consultant']})
    jobs._execute(rid,1)
    with DB() as db:
        run=db.get(Run,rid);assert run.status=='completed'
        first=db.scalar(select(Snapshot).where(Snapshot.run_id==rid));frozen=copy.deepcopy(first.data);snapshot_id=first.id
        second=copy.deepcopy(CANDIDATE);second['source_id']='fixture:office-2';second['coordinates']=[13.41,52.53]
        db.add(Candidate(run_id=rid,source_id=second['source_id'],data=second))
        run.status='queued';run.generation=2;db.commit()
    jobs._execute(rid,2)
    with DB() as db:
        run=db.get(Run,rid);assert run.status=='completed'
        snaps=db.scalars(select(Snapshot).where(Snapshot.run_id==rid)).all()
        assert len(snaps)==1 and snaps[0].id==snapshot_id
        assert len([loc for loc in snaps[0].data['locations'] if loc['kind']=='discovered_office'])==2
        assert any(loc['kind']=='published_office' for loc in snaps[0].data['locations'])
        assert set(snaps[0].data['candidate_ids'])=={'fixture:office-1','fixture:office-2'}
        assert len(db.scalars(select(Candidate).where(Candidate.run_id==rid,Candidate.status=='done')).all())==2


def test_frozen_initial_and_additive_migrations_preserve_existing_schema():
    import importlib.util
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from alembic.autogenerate import compare_metadata
    from app.db import engine,Base
    spec=importlib.util.spec_from_file_location('initial',Path('alembic/versions/0001_initial.py'))
    migration=importlib.util.module_from_spec(spec);spec.loader.exec_module(migration)
    # Transactional PostgreSQL DDL: isolated schema, rolled back even on failure.
    with engine.connect() as conn:
        transaction=conn.begin()
        try:
            conn.execute(text('CREATE SCHEMA companyscout_migration_fixture'))
            conn.execute(text('SET LOCAL search_path TO companyscout_migration_fixture'))
            context=MigrationContext.configure(conn)
            with Operations.context(context):migration.upgrade()
            conn.execute(text("INSERT INTO users(id,username,password_hash) VALUES ('migration-user','migration-admin','original-password-hash')"))
            for path in sorted(Path('alembic/versions').glob('*.py')):
                if path.name=='0001_initial.py':continue
                spec=importlib.util.spec_from_file_location('additive_'+path.stem,path)
                additive=importlib.util.module_from_spec(spec);spec.loader.exec_module(additive)
                with Operations.context(context):additive.upgrade()
                assert conn.scalar(text("SELECT password_hash FROM users WHERE id='migration-user'"))=='original-password-hash'
            assert compare_metadata(context,Base.metadata)==[]
            assert conn.scalar(text("SELECT password_hash FROM users WHERE id='migration-user'"))=='original-password-hash'
        finally:transaction.rollback()


@pytest.mark.parametrize('source',['overture','osm','both'])
def test_discovery_modes_production_orchestration_caps_aliases_audit_and_privacy(environment,monkeypatch,source):
    from app import jobs,osm_discovery
    uid,rid=environment
    primary={**copy.deepcopy(CANDIDATE),'taxonomy':{'primary':'it_consultant'}}
    missing={**copy.deepcopy(CANDIDATE),'source_id':'missing-'+rid,'name':'Missing site','websites':[]}
    duplicate={**copy.deepcopy(CANDIDATE),'source_id':'osm:node:'+rid,'source_adapter':'osm'}
    other={**copy.deepcopy(duplicate),'source_id':'osm:way:'+rid,'name':'Different legal company'}
    osm_missing={**copy.deepcopy(missing),'source_id':'osm:relation:'+rid,'source_adapter':'osm'}
    monkeypatch.setattr(jobs,'resolve_release',lambda *a:{'release':'OFFLINE COVERAGE TEST','collection':{}})
    monkeypatch.setattr(jobs,'taxonomy',lambda:{})
    monkeypatch.setattr(osm_discovery,'selected_regions',lambda c:[{'region':'test','sha256':'offline'}])
    def external(module,args,*a):
        if module=='app.crawler':Path(args[2]).write_text(json.dumps(CRAWL))
        else:
            records=[primary,missing] if module=='app.discovery' else [duplicate,other,osm_missing]
            Path(args[1]).write_text(json.dumps({'candidates':records,'metrics':{'offline_fixture':True}}))
    monkeypatch.setattr(jobs,'child',external)
    with DB() as db:
        run=db.get(Run,rid)
        run.config={'source':source,'profiles':[PROFILE],'legal_forms':['GmbH & Co. KG'],'geometry':{'type':'Polygon','coordinates':[[[13.3,52.5],[13.5,52.5],[13.5,52.6],[13.3,52.6],[13.3,52.5]]]},'max_candidates':2,'max_websites':1,'max_pages':3,'target_results':2,'refresh':True,'include_review':True}
        generation=run.generation;username=db.get(User,uid).username;db.commit()
    jobs.execute(rid,generation)
    with DB() as db:
        run=db.get(Run,rid)
        assert run.status in ('completed','completed_with_warnings') and run.counters['processed']==(2 if source=='overture' else 1)
        assert run.counters['websites_attempted']==1 and run.counters['no_website']>=1
        assert run.counters['qualified']==1
        if source=='both':assert run.dataset['deduplication_merges']==1
        if source!='overture':assert run.counters['deferred']>=1
    with TestClient(app) as client:
        assert client.get('/api/runs/'+rid+'/candidates').status_code==401
        client.post('/api/auth/login',json={'username':username,'password':'offline-test-password'})
        rows=client.get('/api/runs/'+rid+'/candidates').json()
        assert any(r['websites']==[] for r in rows)
        if source!='overture':assert any(r['processing_decision']=='candidate_limit' for r in rows)
        if source=='both':
            with DB() as db:
                snap=db.scalar(select(Snapshot).where(Snapshot.run_id==rid,Snapshot.outcome=='qualified'))
                assert duplicate['source_id'] in snap.data['candidate_ids']
                suppress_company(db,db.get(Company,snap.company_id),uid);db.commit()
            assert all(duplicate['source_id'] not in row['source_ids'] for row in client.get('/api/runs/'+rid+'/candidates').json())


def test_osm_api_creation_does_not_depend_on_overture_metadata(environment,monkeypatch):
    from app import main,osm_discovery
    from app.db import Profile
    uid,rid=environment
    with DB() as db:
        profile=Profile(name='OFFLINE independent OSM '+rid,config=copy.deepcopy(PROFILE))
        db.add(profile);db.commit();pid=profile.id;username=db.get(User,uid).username
    monkeypatch.setattr(main,'taxonomy',lambda:(_ for _ in ()).throw(AssertionError('Overture must not be contacted')))
    monkeypatch.setattr(main,'enqueue',lambda run:'offline-no-queue')
    monkeypatch.setattr(osm_discovery,'selected_regions',lambda config:[{'region':'offline-test'}])
    created=None
    try:
        with TestClient(app) as client:
            csrf=client.post('/api/auth/login',json={'username':username,'password':'offline-test-password'}).json()['csrf']
            response=client.post('/api/runs',headers={'x-csrf-token':csrf},json={'source':'osm','profile_ids':[pid],'legal_forms':['GmbH'],'geography_mode':'bbox','bbox':[13.3,52.5,13.5,52.6]})
            assert response.status_code==200
            created=response.json()['id']
    finally:
        with DB() as db:
            if created:db.execute(delete(Run).where(Run.id==created))
            db.execute(delete(Profile).where(Profile.id==pid));db.commit()


def test_cached_site_facts_keep_new_discovery_provenance_without_refetch(environment,monkeypatch):
    from app import jobs,osm_discovery
    from app.crawler import CRAWLER_VERSION
    from app.extraction import identity_key
    from shapely.geometry import box,mapping
    uid,rid=environment
    config={'source':'both','profiles':[PROFILE],'legal_forms':['GmbH & Co. KG'],'geometry':mapping(box(13.3,52.5,13.5,52.6)),
            'max_candidates':10,'max_websites':1,'max_pages':3,'target_results':10,'refresh':False,'include_review':True}
    candidate={**copy.deepcopy(CANDIDATE),'source_id':'fixture:cache:'+rid}
    crawl=copy.deepcopy(CRAWL)
    for page in crawl['pages']:page['html']=page['html'].replace('HRA 12345','HRA '+str(time.time_ns()%1000000000))
    saved=extract(candidate,crawl,[PROFILE],config['legal_forms'],config)
    saved['crawl']['crawler_version']=CRAWLER_VERSION
    osm={**copy.deepcopy(candidate),'source_id':'osm:node:'+rid,'source_adapter':'osm','sources':[{'dataset':'OpenStreetMap','license':'ODbL-1.0','record_id':'osm:node:'+rid}]}
    with DB() as db:
        db.add(Company(identity_key=identity_key(saved,candidate['source_id']),data=saved))
        run=db.get(Run,rid);run.config=config;generation=run.generation;db.commit()
    monkeypatch.setattr(jobs,'resolve_release',lambda *a:{'release':'OFFLINE CACHE TEST','collection':{}})
    monkeypatch.setattr(jobs,'taxonomy',lambda:{})
    monkeypatch.setattr(osm_discovery,'selected_regions',lambda c:[{'region':'test'}])
    def external(module,args,*a):
        assert module!='app.crawler','Existing exact-ID website facts must not be fetched again'
        Path(args[1]).write_text(json.dumps({'candidates':[candidate if module=='app.discovery' else osm],'metrics':{'offline_fixture':True}}))
    monkeypatch.setattr(jobs,'child',external)
    jobs.execute(rid,generation)
    with DB() as db:
        run=db.get(Run,rid);snap=db.scalar(select(Snapshot).where(Snapshot.run_id==rid))
        assert run.status=='completed' and run.counters.get('websites_attempted',0)==0
        assert snap.data['cache_reused'] and snap.data['collected']==saved['collected']
        assert osm['source_id'] in snap.data['candidate_ids']
        assert any(s['dataset']=='OpenStreetMap' for s in snap.data['sources'])
        assert any(e['url']=='https://www.openstreetmap.org/node/'+rid for e in snap.data['evidence'])


@pytest.mark.parametrize('retain_snapshot,frozen',[(True,True),(False,True),(True,False)])
def test_frozen_evidence_revalidation_never_crawls_or_injects_missing_facts(environment,monkeypatch,retain_snapshot,frozen):
    from app import jobs
    from shapely.geometry import box,mapping
    uid,parent_id=environment
    config={'source':'overture','profiles':[PROFILE],'legal_forms':['AG','GmbH & Co. KG'],'geometry':mapping(box(13.3,52.5,13.5,52.6)),
            'max_candidates':10,'max_websites':1,'max_pages':3,'target_results':10,'refresh':True,'include_review':True}
    legacy=extract(CANDIDATE,CRAWL,[PROFILE],config['legal_forms'],config)
    legacy.update(legal_name='Fiktive Versicherung AG',legal_form='AG',outcome='qualified',qualification_version='legacy-fixture')
    # Deliberate historical test defect; production receives only retained snapshots.
    with DB() as db:
        parent=db.get(Run,parent_id);parent.config=config;parent.dataset={'discovery_complete':True}
        source=Candidate(run_id=parent_id,source_id=CANDIDATE['source_id'],data=CANDIDATE);db.add(source);db.commit();source_id=source.id
    if retain_snapshot:persist_result(parent_id,source_id,legacy)
    with DB() as db:
        parent=db.get(Run,parent_id);parent.status='completed';parent.finished=now()
        replay=Run(user_id=uid,title='OFFLINE TEST retained evidence',config={**config,'refresh':False,'evidence_replay_of':parent_id},dataset={'discovery_complete':frozen})
        db.add(replay);db.flush();rid=replay.id;generation=replay.generation
        db.add(Candidate(run_id=rid,source_id=CANDIDATE['source_id'],data=CANDIDATE));db.commit()
    monkeypatch.setattr(jobs,'child',lambda *a:(_ for _ in ()).throw(AssertionError('No network child is allowed')))
    try:
        jobs.execute(rid,generation)
        with DB() as db:
            replay=db.get(Run,rid)
            assert replay.counters.get('websites_attempted',0)==0 and replay.counters.get('requests',0)==0
            if retain_snapshot and frozen:
                assert replay.status=='completed'
                snap=db.scalar(select(Snapshot).where(Snapshot.run_id==rid))
                assert snap.outcome=='needs_review' and snap.data['legal_name'] is None and snap.data['cache_reused']
                assert snap.data['collected']==legacy['collected']
                original=db.scalar(select(Snapshot).where(Snapshot.run_id==parent_id))
                assert original.outcome=='qualified' and original.data['legal_name']=='Fiktive Versicherung AG'
                assert db.get(Company,original.company_id).data['unattributed_identity_invalidated']
            else:
                assert replay.status=='failed' and ('No retained source snapshot' if frozen else 'frozen discovery dataset') in replay.error
    finally:
        with DB() as db:
            companies=list(db.scalars(select(Snapshot.company_id).where(Snapshot.run_id==rid)))
            for e in db.scalars(select(Export).where(Export.run_id==rid)):(settings.data_dir/'exports'/f'{e.id}.xlsx').unlink(missing_ok=True)
            db.execute(delete(Export).where(Export.run_id==rid));db.execute(delete(Snapshot).where(Snapshot.run_id==rid));db.execute(delete(Candidate).where(Candidate.run_id==rid));db.execute(delete(Run).where(Run.id==rid))
            for cid in companies:
                if not db.scalar(select(Snapshot.id).where(Snapshot.company_id==cid)):db.execute(delete(Company).where(Company.id==cid))
            db.commit()
