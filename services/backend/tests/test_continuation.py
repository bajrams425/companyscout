import copy,json,os
from pathlib import Path
import pytest
from sqlalchemy import select
from fastapi.testclient import TestClient
from app import jobs,main
from app.db import DB,Run,Candidate,Snapshot,Export,User,now
from app.schemas import ContinueInput
from app.continuation import progress,prepare_continuation
from app.config import settings
from app.extraction import extract
from .test_integration import environment
from .fixtures import CANDIDATE,CRAWL,PROFILE

pytestmark=[pytest.mark.integration,pytest.mark.skipif(os.environ.get('RUN_INTEGRATION')!='1',reason='Real isolated infrastructure required')]


def test_real_worker_continuation_freezes_order_no_repeat_and_no_fake_review(environment,monkeypatch):
    uid,rid=environment
    with DB() as db:
        r=db.get(Run,rid);r.config={'source':'overture','profiles':[PROFILE],'legal_forms':['GmbH & Co. KG'],'geometry':{'type':'Polygon','coordinates':[[[13.3,52.5],[13.5,52.5],[13.5,52.6],[13.3,52.6],[13.3,52.5]]]},'max_candidates':3,'max_websites':1,'max_pages':3,'target_results':3,'refresh':True,'include_review':True}
        r.dataset={'discovery_complete':True};username=db.get(User,uid).username
        for index in range(4):
            data={**copy.deepcopy(CANDIDATE),'source_id':'fixture:continue:'+str(index)+':'+rid,'queue_order':index+1}
            if index==2:data['websites']=[]
            db.add(Candidate(run_id=rid,source_id=data['source_id'],data=data,status='pending' if index<3 else 'deferred'))
        db.commit();generation=r.generation
    calls=[]
    def child(module,args,*rest):
        assert module=='app.crawler','Continuation must reuse saved discovery.'
        calls.append(args[0]);Path(args[2]).write_text(json.dumps({**copy.deepcopy(CRAWL),'requests':1}))
    monkeypatch.setattr(jobs,'child',child)
    jobs.execute(rid,generation)
    with DB() as db:
        r=db.get(Run,rid);assert r.status.startswith('completed'),r.error
        assert progress(db,r)['remaining']==2 and r.counters['websites_attempted']==1
        assert len(list(db.scalars(select(Snapshot).where(Snapshot.run_id==rid))))==2
        old_export=db.scalar(select(Export).where(Export.run_id==rid));old_export_id=old_export.id
        old_export_path=settings.data_dir/'exports'/f'{old_export_id}.xlsx'
        old_export_bytes=old_export_path.read_bytes()
    monkeypatch.setattr(main,'enqueue',lambda run:'offline-queued-continuation')
    with TestClient(main.app) as client:
        csrf=client.post('/api/auth/login',json={'username':username,'password':'offline-test-password'}).json()['csrf']
        assert client.post('/api/runs/'+rid+'/continue',json={}).status_code==403
        response=client.post('/api/runs/'+rid+'/continue',json={'additional_candidates':2,'additional_websites':1},headers={'x-csrf-token':csrf})
        assert response.status_code==200,response.text
        generation=response.json()['config'];assert response.json()['progress']['remaining']==2
        assert client.post('/api/runs/'+rid+'/continue',json={},headers={'x-csrf-token':csrf}).status_code==409
    with DB() as db:generation=db.get(Run,rid).generation
    jobs.execute(rid,generation)
    with DB() as db:
        r=db.get(Run,rid);records=list(db.scalars(select(Candidate).where(Candidate.run_id==rid).order_by(Candidate.source_id)))
        assert len(calls)==2 and r.counters['websites_attempted']==2 and r.counters['requests']==2
        assert [c.status for c in records]==['done','done','done','deferred']
        assert progress(db,r)['remaining']==1
        assert not db.get(Export,old_export_id).valid
        assert old_export_path.is_file() and old_export_path.read_bytes()==old_export_bytes
        assert [c.data['queue_order'] for c in records]==[1,2,3,4]
        assert len(r.dataset['continuations'])==1


def test_legacy_budget_skip_reopens_without_reopening_actual_access_failure(environment):
    uid,rid=environment
    with DB() as db:
        r=db.get(Run,rid);r.config={'max_candidates':2,'max_websites':1,'target_results':2};r.dataset={'discovery_complete':True};r.status='completed'
        r.counters={'websites_attempted':1,'requests':1}
        for index,skip in [(0,'website_limit'),(1,None)]:
            c={**copy.deepcopy(CANDIDATE),'source_id':'fixture:legacy:'+str(index)+':'+rid,'priority':{'score':10-index},'crawl_decision':{'attempted':skip is None,'skip_reason':skip}}
            db.add(Candidate(run_id=rid,source_id=c['source_id'],data=c,status='done'))
            data=extract(c,{'pages':[],'attempted':skip is None,'skip_reason':skip},[PROFILE],['GmbH & Co. KG'])
            from app.db import Company
            company=Company(identity_key='fixture-legacy-'+str(index)+'-'+rid,data=data);db.add(company);db.flush()
            db.add(Snapshot(run_id=rid,company_id=company.id,outcome=data['outcome'],rank=data['rank'],data=data))
        db.commit();prepare_continuation(db,r,ContinueInput(additional_websites=1));db.commit()
        states={c.source_id:c.status for c in db.scalars(select(Candidate).where(Candidate.run_id==rid))}
        assert states['fixture:legacy:0:'+rid]=='pending' and states['fixture:legacy:1:'+rid]=='done'
        assert db.scalar(select(Snapshot).where(Snapshot.run_id==rid)).data['crawl']['attempted']


def test_large_deferred_queue_keeps_heartbeat_and_reads_company_cache_once(environment,monkeypatch):
    from datetime import timedelta
    from sqlalchemy import event
    from app.db import engine
    uid,rid=environment;clock=[now()]
    monkeypatch.setattr(jobs,'now',lambda:clock[0]);monkeypatch.setattr(main,'now',lambda:clock[0])
    with DB() as db:
        r=db.get(Run,rid);r.config={'source':'overture','profiles':[PROFILE],'legal_forms':['GmbH'],'geometry':{'type':'Polygon','coordinates':[[[13.3,52.5],[13.5,52.5],[13.5,52.6],[13.3,52.6],[13.3,52.5]]]},'max_candidates':4,'max_websites':1,'max_pages':3,'target_results':4,'refresh':False,'include_review':True}
        r.dataset={'discovery_complete':True};r.counters={'websites_attempted':1}
        for index in range(4):
            data={**copy.deepcopy(CANDIDATE),'source_id':'fixture:heartbeat:'+str(index)+':'+rid,'queue_order':index+1}
            db.add(Candidate(run_id=rid,source_id=data['source_id'],data=data))
        db.commit();generation=r.generation
    original=jobs.website_info;cache_reads=[]
    def check_query(conn,cursor,statement,*args):
        if 'FROM companies' in statement:cache_reads.append(statement)
    def slow_metadata(candidate):
        clock[0]+=timedelta(seconds=35)
        with DB() as db:assert main.get_run(db,rid).status=='running','Live metadata processing must keep its heartbeat.'
        return original(candidate)
    monkeypatch.setattr(jobs,'website_info',slow_metadata)
    monkeypatch.setattr(jobs,'child',lambda *a:pytest.fail('Budget skips must not crawl.'))
    event.listen(engine,'before_cursor_execute',check_query)
    try:jobs.execute(rid,generation)
    finally:event.remove(engine,'before_cursor_execute',check_query)
    with DB() as db:
        r=db.get(Run,rid);assert r.status=='completed',r.error
        assert progress(db,r)['remaining']==4 and len(cache_reads)==1
        assert not list(db.scalars(select(Snapshot).where(Snapshot.run_id==rid)))
