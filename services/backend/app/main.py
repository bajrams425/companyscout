import json
from datetime import timedelta
from functools import lru_cache
from pathlib import Path
from fastapi import FastAPI, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select, func
from sqlalchemy.orm import Session as OrmSession
from .db import DB, get_db, User, Session, Area, Profile, Run, Company, Snapshot, Candidate, ManualCheck, Export, now
from .config import settings
from .auth import authenticate, hasher, new_session, digest
from .schemas import RunInput, ProfileInput, CheckInput, ContinueInput, LEGAL_FORMS
from .geography import resolve_geometry
from .sources import taxonomy, validate_taxonomy,SourceUnavailable
from .jobs import enqueue, queue, recover
from .privacy import suppress_company, suppress_contact, privacy_lock

app=FastAPI(title='CompanyScout',docs_url=None,redoc_url=None)
from .outreach_api import router as outreach_router
app.include_router(outreach_router)


@app.exception_handler(ValueError)
async def invalid(request,exc): return JSONResponse(status_code=422,content={'detail':str(exc)})


@app.exception_handler(SourceUnavailable)
async def unavailable(request,exc):return JSONResponse(status_code=503,content={'detail':str(exc)})


@app.middleware('http')
async def boundaries(request,call_next):
    if request.method not in ('GET','HEAD','OPTIONS'):
        public_optout=request.url.path.startswith(('/api/outreach/unsubscribe/','/api/outreach/one-click/'))
        origin=request.headers.get('origin')
        if not public_optout and origin and origin.rstrip('/')!=settings.app_origin.rstrip('/'):
            return JSONResponse(status_code=403,content={'detail':'Cross-origin mutations are disabled.'})
        if not public_optout and request.headers.get('sec-fetch-site')=='cross-site':
            return JSONResponse(status_code=403,content={'detail':'Cross-site request blocked.'})
        try: declared_size=int(request.headers.get('content-length','0'))
        except ValueError: return JSONResponse(status_code=400,content={'detail':'Invalid Content-Length.'})
        if declared_size<0 or declared_size>300000:
            return JSONResponse(status_code=413,content={'detail':'Request exceeds size limit.'})
        chunks=[];size=0
        async for chunk in request.stream():
            size+=len(chunk)
            if size>300000:return JSONResponse(status_code=413,content={'detail':'Request exceeds size limit.'})
            chunks.append(chunk)
        request._body=b''.join(chunks)
    result=await call_next(request)
    result.headers['X-Content-Type-Options']='nosniff'
    result.headers['Cache-Control']='no-store'
    result.headers['X-Frame-Options']='DENY'
    return result


class Login(BaseModel):
    username:str=Field(min_length=1,max_length=100)
    password:str=Field(min_length=1,max_length=300)


@app.get('/api/health')
def health(): return {'status':'ok'}


@app.post('/api/auth/login')
def login(body:Login,request:Request,response:Response,db:OrmSession=Depends(get_db)):
    redis=queue().connection
    key='login:'+digest(body.username.lower()+'|'+(request.client.host if request.client else 'local'))
    attempts=redis.incr(key)
    if attempts==1: redis.expire(key,900)
    if attempts>10: raise HTTPException(429,'Too many login attempts. Try again in 15 minutes.')
    user=db.scalar(select(User).where(User.username==body.username))
    try:
        if not user: hasher.verify(hasher.hash('unavailable-account'),body.password)
        else: hasher.verify(user.password_hash,body.password)
    except Exception: raise HTTPException(401,'Invalid username or password.')
    if not user: raise HTTPException(401,'Invalid username or password.')
    redis.delete(key)
    token,session=new_session(db,user)
    response.set_cookie('scout_session',token,httponly=True,secure=settings.cookie_secure,samesite='strict',max_age=43200,path='/')
    return {'username':user.username,'csrf':session.csrf}


@app.get('/api/auth/me')
def me(auth=Depends(authenticate)): return {'username':auth[0].username,'csrf':auth[1].csrf}


@app.post('/api/auth/logout')
def logout(response:Response,auth=Depends(authenticate),db:OrmSession=Depends(get_db)):
    db.delete(db.get(Session,auth[1].id)); db.commit(); response.delete_cookie('scout_session'); return {'ok':True}


@app.get('/api/setup')
def setup(auth=Depends(authenticate),db:OrmSession=Depends(get_db)):
    count=db.scalar(select(func.count()).select_from(Area))
    from .osm_discovery import regional_catalog
    regions=[{k:r[k] for k in ('region','name','data_timestamp','imported')} for r in regional_catalog()]
    return {'discovery_sources':['overture','osm','both'],'osm_regions':regions,'area_count':count,'message':None if count else 'Import the official BKG geography: docker compose exec api python -m app.cli bootstrap-geography', 'legal_forms':LEGAL_FORMS,'browser_rendering':False,'country':'Germany','limits':{'max_candidates':1000,'max_pages':20,'discovery_bytes':settings.discovery_bytes,'request_budget':settings.request_budget}}


@app.get('/api/areas')
def areas(q:str='',kind:str='municipality',auth=Depends(authenticate),db:OrmSession=Depends(get_db)):
    if kind not in ('state','municipality') or len(q)>100: raise HTTPException(422,'Invalid area search.')
    statement=select(Area).where(Area.kind==kind)
    if q: statement=statement.where(Area.name.ilike('%'+q.replace('%','').replace('_','')+'%'))
    return [{'id':a.id,'name':a.name,'state':a.state,'district':a.district,'ags':a.ags} for a in db.scalars(statement.order_by(Area.name,Area.id).limit(40))]


def profile_dict(p): return {'id':p.id,'name':p.name,**p.config}


@app.get('/api/profiles')
def profiles(auth=Depends(authenticate),db:OrmSession=Depends(get_db)):
    return [profile_dict(p) for p in db.scalars(select(Profile).order_by(Profile.name))]


@app.get('/api/taxonomy')
def taxonomy_keys(auth=Depends(authenticate)):
    try: return taxonomy()
    except Exception as e: raise HTTPException(503,f'Official taxonomy unavailable: {str(e)[:300]}')


@app.post('/api/profiles')
def create_profile(body:ProfileInput,auth=Depends(authenticate),db:OrmSession=Depends(get_db)):
    validate_taxonomy(body.taxonomy,taxonomy())
    if db.scalar(select(Profile.id).where(Profile.name==body.name)): raise HTTPException(409,'A profile already uses this name.')
    p=Profile(name=body.name,config=body.model_dump(exclude={'name'},exclude_none=True)); db.add(p); db.commit(); return profile_dict(p)


@app.put('/api/profiles/{pid}')
def update_profile(pid:str,body:ProfileInput,auth=Depends(authenticate),db:OrmSession=Depends(get_db)):
    p=db.get(Profile,pid)
    if not p: raise HTTPException(404,'Profile not found.')
    other=db.scalar(select(Profile.id).where(Profile.name==body.name,Profile.id!=pid))
    if other: raise HTTPException(409,'A profile already uses this name.')
    validate_taxonomy(body.taxonomy,taxonomy())
    config=body.model_dump(exclude={'name'},exclude_none=True)
    # Older clients edit taxonomy/keywords without submitting role weights.
    # Omission preserves the configured ranking; explicit null resets it.
    if 'decision_role_weights' not in body.model_fields_set and 'decision_role_weights' in p.config:
        config['decision_role_weights']=p.config['decision_role_weights']
    p.name=body.name;p.config=config;db.commit();return profile_dict(p)


@app.delete('/api/profiles/{pid}')
def delete_profile(pid:str,auth=Depends(authenticate),db:OrmSession=Depends(get_db)):
    p=db.get(Profile,pid)
    if not p: raise HTTPException(404,'Profile not found.')
    db.delete(p);db.commit();return {'ok':True}


def run_dict(r,detail=False):
    config={k:v for k,v in r.config.items() if k not in ('csv_text','geometry')}
    dataset={k:v for k,v in r.dataset.items() if k not in ('collection','taxonomy')}
    result={'id':r.id,'title':r.title,'status':r.status,'phase':r.phase,'created':r.created,'started':r.started,'finished':r.finished,'heartbeat':r.heartbeat,'counters':r.counters,'dataset':dataset,'config':config,'warnings':r.warnings if detail else r.warnings[:2],'error':r.error,'cancel_requested':r.cancel_requested}
    if detail:
        from .quality import quality_metrics
        from .assessment import assessment_metrics
        with DB() as current:
            snapshots=current.scalars(select(Snapshot).join(Company).where(Snapshot.run_id==r.id,Company.suppressed==False)).all()
            result['quality']=quality_metrics([{'outcome':s.outcome,'data':s.data} for s in snapshots])
            result['assessments']=assessment_metrics([{'outcome':s.outcome,'data':s.data} for s in snapshots])
            from .continuation import progress
            result['progress']=progress(current,r)
    return result


@app.post('/api/runs')
def create_run(body:RunInput,auth=Depends(authenticate),db:OrmSession=Depends(get_db)):
    config=body.model_dump()
    geometry,areas=resolve_geometry(config,db)
    selected=db.scalars(select(Profile).where(Profile.id.in_(body.profile_ids))).all()
    if len(selected)!=len(set(body.profile_ids)): raise HTTPException(422,'Select existing business profiles.')
    if body.source!='osm':
        reference=taxonomy()
        for p in selected: validate_taxonomy(p.config['taxonomy'],reference)
    config.update(geometry=geometry,areas=areas,profiles=[profile_dict(p) for p in selected])
    if body.source in ('osm','both'):
        from .osm_discovery import selected_regions,validate_profiles
        validate_profiles(config['profiles']); selected_regions(config)
    if body.source=='csv':
        from .discovery import import_csv
        import_csv(body.csv_text,body.max_candidates)
    run=Run(user_id=auth[0].id,title=body.title,config=config);db.add(run);db.commit()
    try: run.job_id=enqueue(run); db.commit()
    except Exception:
        run.status='failed';run.error='Queue unavailable. Resume once Valkey is healthy.';db.commit()
        raise HTTPException(503,'Run saved, but the queue is unavailable. Resume it from history.')
    return run_dict(run,True)


@app.get('/api/runs')
def history(auth=Depends(authenticate),db:OrmSession=Depends(get_db)):
    return [run_dict(r) for r in db.scalars(select(Run).order_by(Run.created.desc()).limit(100))]


def get_run(db,rid):
    run=db.get(Run,rid)
    if not run: raise HTTPException(404,'Run not found.')
    if run.status=='running' and run.heartbeat and run.heartbeat<now()-timedelta(seconds=90):
        run.status='interrupted';run.error='Worker heartbeat expired. Resume saved checkpoints.';run.finished=now();db.commit()
    return run


@app.get('/api/runs/{rid}')
def run_status(rid:str,auth=Depends(authenticate),db:OrmSession=Depends(get_db)):
    return run_dict(get_run(db,rid),True)


@app.get('/api/runs/{rid}/results')
def results(rid:str,outcome:str='qualified',offset:int=0,contact_filter:str='all',auth=Depends(authenticate),db:OrmSession=Depends(get_db)):
    get_run(db,rid)
    if outcome not in ('qualified','needs_review','excluded') or not 0<=offset<=1000: raise HTTPException(422,'Invalid result query.')
    from .contact_filters import CONTACT_FILTERS,matches_contact_filter
    if contact_filter not in CONTACT_FILTERS:raise HTTPException(422,'Unsupported contact filter.')
    stmt=select(Snapshot).join(Company).where(Snapshot.run_id==rid,Snapshot.outcome==outcome,Company.suppressed==False).order_by(Snapshot.rank.desc(),Snapshot.company_id)
    if contact_filter=='all':rows=list(db.scalars(stmt.offset(offset).limit(10)))
    else:
        # Apply contact filters before pagination. Cohorts remain bounded by
        # the existing 1,000-company run ceiling; no new website requests.
        rows=[s for s in db.scalars(stmt) if matches_contact_filter(s.data,contact_filter)][offset:offset+10]
    from .assessment import presented
    return [{'id':s.id,'company_id':s.company_id,'outcome':s.outcome,'rank':s.rank,'data':presented(s.data,s.company_id)} for s in rows]


@app.get('/api/runs/{rid}/candidates')
def candidate_audit(rid:str,offset:int=0,auth=Depends(authenticate),db:OrmSession=Depends(get_db)):
    run=get_run(db,rid)
    if not 0<=offset<=2000: raise HTTPException(422,'Invalid candidate offset.')
    from .candidates import audit_row
    candidates=db.scalars(select(Candidate).where(Candidate.run_id==rid,Candidate.status!='suppressed').order_by(Candidate.data['queue_order'].as_integer().asc().nullslast(),Candidate.source_id).offset(offset).limit(50)).all()
    return [audit_row(c,run) for c in candidates]


@app.post('/api/runs/{rid}/cancel')
def cancel(rid:str,auth=Depends(authenticate),db:OrmSession=Depends(get_db)):
    run=get_run(db,rid)
    if run.status not in ('queued','running'): raise HTTPException(409,'This run has already stopped.')
    run.cancel_requested=True
    if run.status=='queued': run.status='cancelled';run.finished=now();run.phase='stopped'
    db.commit();return run_dict(run,True)


@app.post('/api/runs/{rid}/retry')
def retry(rid:str,auth=Depends(authenticate),db:OrmSession=Depends(get_db)):
    run=db.scalar(select(Run).where(Run.id==rid).with_for_update())
    if not run: raise HTTPException(404,'Run not found.')
    if run.status not in ('failed','interrupted','cancelled'): raise HTTPException(409,'Only stopped incomplete runs can resume.')
    run.status='queued';run.phase='queued';run.error=None;run.cancel_requested=False;run.finished=None;run.generation+=1;db.commit()
    try: run.job_id=enqueue(run);db.commit()
    except Exception:
        run.status='failed';run.error='Queue unavailable; resume later.';db.commit();raise HTTPException(503,run.error)
    return run_dict(run,True)


@app.post('/api/runs/{rid}/continue')
def continue_run(rid:str,body:ContinueInput,auth=Depends(authenticate),db:OrmSession=Depends(get_db)):
    from .continuation import prepare_continuation
    run=db.scalar(select(Run).where(Run.id==rid).with_for_update())
    if not run:raise HTTPException(404,'Run not found.')
    try:prepare_continuation(db,run,body)
    except ValueError as e:raise HTTPException(409,str(e))
    db.commit()
    try:run.job_id=enqueue(run);db.commit()
    except Exception:
        run.status='failed';run.error='Queue unavailable; resume saved continuation checkpoints.';db.commit();raise HTTPException(503,run.error)
    return run_dict(run,True)


@app.get('/api/companies/{cid}')
def company_detail(cid:str,run_id:str,auth=Depends(authenticate),db:OrmSession=Depends(get_db)):
    company=db.get(Company,cid)
    if not company or company.suppressed: raise HTTPException(404,'Company unavailable or suppressed.')
    snapshot=db.scalar(select(Snapshot).where(Snapshot.company_id==cid,Snapshot.run_id==run_id))
    if not snapshot: raise HTTPException(404,'Company is not in this run.')
    checks=db.scalars(select(ManualCheck).where(ManualCheck.company_id==cid).order_by(ManualCheck.created.desc())).all()
    current=company.data
    verified=[c for c in checks if c.data['state']=='manually_verified']
    changed=bool(verified and any(current.get(k)!=verified[0].data.get('checked_identity',{}).get(k) for k in ('legal_name','register_court','register_type','register_number')))
    from .assessment import presented
    return {'id':cid,'data':presented(snapshot.data,cid),'current_checks':[{'id':c.id,'actor':db.get(User,c.actor_id).username,'created':c.created,**c.data} for c in checks], 'current_evidence_conflict':changed or bool(current.get('conflicts')),'register_url':'https://www.handelsregister.de/'}


@app.post('/api/companies/{cid}/checks')
def manual_check(cid:str,body:CheckInput,auth=Depends(authenticate),db:OrmSession=Depends(get_db)):
    c=db.get(Company,cid)
    if not c or c.suppressed: raise HTTPException(404,'Company unavailable.')
    if body.reference.startswith(('http:','https:')):
        from urllib.parse import urlsplit
        p=urlsplit(body.reference)
        if p.scheme!='https' or not (p.hostname=='handelsregister.de' or (p.hostname or '').endswith('.handelsregister.de')):
            raise HTTPException(422,'Use an official Handelsregister HTTPS URL or a document reference.')
    check=ManualCheck(company_id=cid,actor_id=auth[0].id,data={**body.model_dump(),'checked_identity':{k:c.data.get(k) for k in ('legal_name','register_court','register_type','register_number')}})
    db.add(check);db.commit();return {'id':check.id,'created':check.created}


class ContactRemoval(BaseModel):
    value:str=Field(min_length=3,max_length=300)


@app.post('/api/companies/{cid}/suppress')
def remove_company(cid:str,auth=Depends(authenticate),db:OrmSession=Depends(get_db)):
    c=db.get(Company,cid)
    if not c: raise HTTPException(404,'Company not found.')
    suppress_company(db,c,auth[0].id);db.commit();return {'ok':True}


@app.post('/api/companies/{cid}/suppress-contact')
def remove_contact(cid:str,body:ContactRemoval,auth=Depends(authenticate),db:OrmSession=Depends(get_db)):
    c=db.get(Company,cid)
    if not c or c.suppressed: raise HTTPException(404,'Company not found.')
    suppress_contact(db,c,body.value,auth[0].id);db.commit();return {'ok':True}


@app.post('/api/runs/{rid}/export')
def request_export(rid:str,auth=Depends(authenticate),db:OrmSession=Depends(get_db)):
    run=get_run(db,rid)
    if run.status in ('queued','running'): raise HTTPException(409,'Wait for the run to stop.')
    existing=db.scalar(select(Export).where(Export.run_id==rid,Export.valid==True).order_by(Export.version.desc()))
    from .exporting import EXPORT_VERSION
    from .outreach import export_revision
    if existing and existing.manifest.get('export_version')==EXPORT_VERSION and existing.manifest.get('outreach_revision')==export_revision(db) and (settings.data_dir/'exports'/f'{existing.id}.xlsx').exists(): return {'status':'ready','url':f'/api/exports/{existing.id}','version':existing.version}
    q=queue()
    job_id=f'export-{rid}-{run.generation}'
    from rq.job import Job
    if Job.exists(job_id,connection=q.connection):
        job=Job.fetch(job_id,connection=q.connection,serializer=q.serializer)
        if str(job.get_status()) not in ('JobStatus.QUEUED','JobStatus.STARTED'):
            job.delete();q.enqueue('app.exporting.generate_export',rid,job_id=job_id,job_timeout=120)
    else: q.enqueue('app.exporting.generate_export',rid,job_id=job_id,job_timeout=120)
    return {'status':'queued'}


@app.get('/api/exports/{eid}')
def download(eid:str,auth=Depends(authenticate),db:OrmSession=Depends(get_db)):
    privacy_lock(db)
    export=db.get(Export,eid)
    if not export or not export.valid: raise HTTPException(404,'Export unavailable, expired or invalidated. Regenerate from run detail.')
    path=settings.data_dir/'exports'/f'{export.id}.xlsx'
    if not path.exists(): raise HTTPException(410,'Export expired; regenerate from the run.')
    content=path.read_bytes()
    return Response(content,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':f'attachment; filename="CompanyScout-{export.run_id}-v{export.version}.xlsx"'})
