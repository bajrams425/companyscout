"""Measure real retained pattern capability in the isolated national benchmark.

Only authenticated retained-contact sync, source-bound pattern generation and
actual RQ export/download are allowed. No research/send/mailbox/connection route.
Refuses active stages; never seeds companies, people, email examples or results.
"""
import argparse
from datetime import datetime,timedelta,timezone
import hashlib
import json
import os
from pathlib import Path
import re
import time
from urllib.parse import urlsplit
import zipfile

FLAGS=('outreach_enable_prospects','outreach_outbound_delivery_enabled','outreach_automatic_delivery_enabled','outreach_mailbox_access_enabled')
API_FALSE=('outbound_delivery_enabled','automatic_delivery_enabled','mailbox_access_enabled','prospect_sending_enabled','mailbox_configured')
UUID=r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'
MAX_DOWNLOAD_BYTES=20*1024**2
MAX_CHECKPOINT_BYTES=32*1024**2
MAX_RESPONSE_TOTAL_BYTES=2*1024**3


def dump(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,default=str,separators=(',',':'))
def hash_json(value):return hashlib.sha256(dump(value).encode()).hexdigest()


def save(path,value):
    path=Path(path);temporary=path.with_suffix(path.suffix+'.tmp')
    payload=json.dumps(value,ensure_ascii=False,indent=2,default=str)
    if len(payload.encode('utf-8'))>MAX_CHECKPOINT_BYTES:raise RuntimeError('Compact workflow checkpoint exceeds32MiB; preserve progress before further expansion.')
    temporary.write_text(payload,encoding='utf-8');temporary.replace(path)


def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(1024**2),b''):h.update(block)
    return h.hexdigest()


def validate_status(status):
    if not all(status.get(k) is True for k in ('paused','emergency_stop','mailbox_disconnected')):raise RuntimeError('Sender must remain paused, emergency-stopped and disconnected.')
    if any(status.get(k) is not False for k in API_FALSE):raise RuntimeError('Delivery/access/prospect/configuration flags must all remain false.')
    if status.get('counts',{}).get('accepted')!=3:raise RuntimeError('The restored three-message accepted history changed.')


def validate_isolation(context,restore):
    if not all((context.get('project')=='companyscout-national-20261120',context.get('port')==3105,
                context.get('all_mail_flags') is False,context.get('mailbox_secrets_mounted') is False,
                context.get('original_volume_read_only') is True,context.get('provider_traps') is True,
                restore.get('status')=='PASS',restore.get('clone_target_container')=='companyscout-national-20261120-db-1',
                restore.get('table_parity') is True,restore.get('same_exported_snapshot') is True,
                restore.get('baseline_manifest_matches_preservation_before') is True,restore.get('clone_empty_before_restore') is True)):
        raise RuntimeError('A parity-verified dedicated benchmark clone with provider traps and no mailbox secrets is required.')


def route_allowed(path,body,run_ids,contact_ids):
    if body is None:return path in ('/auth/me','/outreach/status')
    if path=='/auth/logout':return body=={}
    if path=='/outreach/contacts/sync':return isinstance(body,dict) and set(body)=={'run_id'} and body['run_id'] in run_ids
    match=re.fullmatch('/outreach/contacts/('+UUID+')/generate',path)
    if match:return match.group(1) in contact_ids and body=={}
    match=re.fullmatch('/runs/('+UUID+')/export',path)
    return bool(match and match.group(1) in run_ids and body=={})


def export_id(url):
    parsed=urlsplit(url)
    match=re.fullmatch('/api/exports/('+UUID+')',parsed.path)
    if parsed.scheme or parsed.netloc or parsed.query or parsed.fragment or not match:raise RuntimeError('Only the relative authenticated application XLSX download route is allowed.')
    return match.group(1)


def terminal_run_ids(checkpoint,terminal_stop_proof=None):
    stopped=bool(isinstance(terminal_stop_proof,dict) and terminal_stop_proof.get('explicit_terminal_stop') is True
                 and terminal_stop_proof.get('controller_lock_acquired_exclusive') is True and terminal_stop_proof.get('stop_file_reason'))
    if (checkpoint.get('active_run') or checkpoint.get('round_active')) and not stopped:
        raise RuntimeError('The research controller still has an active batch; contact enrichment/export must wait for a terminal stage.')
    runs=checkpoint.get('runs')
    if not isinstance(runs,dict) or not runs:raise RuntimeError('A nonempty explicit national run map is required.')
    result=[v.get('id') for v in runs.values() if isinstance(v,dict)]
    if len(result)!=len(runs) or any(not isinstance(v,str) or not re.fullmatch(UUID,v) for v in result) or len(result)!=len(set(result)):
        raise RuntimeError('Invalid or repeated national run IDs.')
    return result


def target_signature(company_data,person,role_check):
    return hash_json({'company':company_data,'person':person,'existing_role_check':role_check})


def workflow_paths(root,label=None):
    root=Path(root)
    if label is not None and (not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,47}',label) or label in ('benchmark','original','original-live')):raise ValueError('Workflow label must be a distinct safe lowercase audit label.')
    prefix=label+'-' if label else ''
    return {'state':root/(prefix+'contact-workflow-checkpoint.json'),'responses':root/(prefix+'contact-pattern-responses.jsonl'),
            'control':root/(prefix+'contact-workflow-control-proof.json'),'index':root/(prefix+'current-workbook-index.json'),'protection_prefix':prefix+'contact-workflow-protection-'}


def same_actual_pattern_result(stored,current,event_data):
    return isinstance(stored,dict) and isinstance(current,dict) and isinstance(event_data,dict) and hash_json(stored)==hash_json(current)==hash_json(event_data)


def preview_existing_production_pattern(db,contact,company):
    """Exact existing generate_suggestion inputs, pure engine only, no writes.

    Used solely to avoid repeating a persisted real API result that is byte-
    equivalent under current source facts. Changed results still use the API.
    """
    from sqlalchemy import select
    from app import outreach
    from app.decision_makers import decision_makers_for
    from app.email_dashboard import pattern_people_without_shared_publications
    from app.email_suggestions import effective_role_person,suggest_email_patterns
    people=decision_makers_for(company.data,company.id)
    address_rows=list(db.scalars(select(outreach.Address).join(outreach.Contact).where(outreach.Contact.company_id==company.id)))
    contacts=list(db.scalars(select(outreach.Contact).where(outreach.Contact.company_id==company.id)))
    people=pattern_people_without_shared_publications(people,company.id,contacts,address_rows)
    target=next((p for p in people if p['person_id']==contact.person_id),None)
    if target is None:return None
    target=effective_role_person(target,contact.data.get('role_check'))
    retained=[{**outreach.address_dto(a),'person_id':db.get(outreach.Contact,a.contact_id).person_id} for a in address_rows]
    return suggest_email_patterns(target,people,company_id=company.id,profile_rules=company.data,known_people=people,existing_addresses=retained,
        suppressed_addresses=[a.email for a in db.scalars(select(outreach.Address).join(outreach.Contact).where(outreach.Contact.do_not_contact==True)) if a.email])


def record_response(root,key,attempt,result,*,filename='contact-pattern-responses.jsonl'):
    path=Path(root)/filename
    payload=(dump({'checkpoint_key':key,**attempt,'response':result})+'\n').encode('utf-8')
    if len(payload)>16*1024**2:raise RuntimeError('A pattern response exceeds16MiB; preserve progress for manual diagnosis.')
    if (path.stat().st_size if path.exists() else 0)+len(payload)>MAX_RESPONSE_TOTAL_BYTES:raise RuntimeError('Actual pattern-response archive reached2GiB; stop and preserve completed work.')
    with path.open('ab') as stream:
        offset=stream.tell();stream.write(payload)
    return {**attempt,'status':'complete','response_file':path.name,'response_byte_offset':offset,
            'response_bytes':len(payload),'response_sha256':hashlib.sha256(payload).hexdigest(),
            'pattern_status':result.get('status','unknown'),
            'has_preferred_suggestion':bool(isinstance(result.get('preferred'),dict) and result['preferred'].get('email') and result['preferred'].get('origin')!='published')}


def execute(args,lock_proof):
    root=Path(args.audit)
    if os.environ.get('SCOUT_NATIONAL_CONTACTS_ISOLATED')!='1':raise RuntimeError('Explicit SCOUT_NATIONAL_CONTACTS_ISOLATED=1 is required; never run on production.')
    context=json.loads((root/'context.json').read_text(encoding='utf-8-sig'))
    restore=json.loads((root/'backup/restore-verification.json').read_text(encoding='utf-8-sig'))
    validate_isolation(context,restore)
    checkpoint_path=Path(args.checkpoint) if args.checkpoint else root/'benchmark-checkpoint.json'
    national=json.loads(checkpoint_path.read_text(encoding='utf-8-sig'))
    stop_reason=(root/'STOP').read_text(encoding='utf-8-sig').strip() if args.terminal_stop and (root/'STOP').is_file() else None
    if args.terminal_stop and not stop_reason:raise RuntimeError('Explicit terminal-stop processing requires the retained STOP reason file.')
    stop_proof={**lock_proof,'explicit_terminal_stop':args.terminal_stop,'stop_file_reason':stop_reason,
                'checkpoint_stop_reason':(national.get('stopped') or {}).get('reason'),
                'benchmark_checkpoint_sha256':digest(checkpoint_path),'retained_active_run_cursor':national.get('active_run'),
                'retained_round_active_cursor':national.get('round_active'),'input_checkpoint_path':str(checkpoint_path)}
    run_ids=terminal_run_ids(national,stop_proof)
    from sqlalchemy import select,func
    import httpx
    from app.auth import new_session
    from app.config import settings
    from app.db import DB,User,Run,Snapshot,Company,Session,now,OutreachBlacklist,Suppression
    from app import outreach
    from app.decision_makers import decision_makers_for
    from app.decision_roles import decision_maker_eligible
    from app.email_suggestions import effective_role_person
    from app.email_dashboard import published_address,blacklists_for
    if any(getattr(settings,k) is not False for k in FLAGS):raise RuntimeError('Trusted server flags are not all false.')
    paths=workflow_paths(root,args.workflow_label);state_path=paths['state']
    state=json.loads(state_path.read_text(encoding='utf-8-sig')) if state_path.exists() else {
      'status':'pending','created_at':now().isoformat(),'syncs':{},'attempts':{},'companies':{},'api_calls':0,
      'real_emails_sent':0,'scope':'Isolated actual API sync+generation and RQ exports; no manual facts/results or external provider calls.'}
    if state.get('run_ids') is not None and state['run_ids']!=run_ids:raise RuntimeError('Workflow artifact label already belongs to a different run cohort; use a fresh label.')
    state['status']='running';state['run_ids']=run_ids
    session_id=None;client=None

    def policy_guard():
        with DB() as db:
            row=outreach.sender(db)
            if not row or not row.paused or not row.emergency_stop or not outreach.mailbox_disconnected(row):raise RuntimeError('Database sender safeguard changed.')
            accepted=db.scalar(select(func.count()).select_from(outreach.Message).where(outreach.Message.accepted_at!=None))
            if accepted!=3:raise RuntimeError('Accepted history is no longer the original three messages.')
            messages=[{c.name:getattr(m,c.name) for c in outreach.Message.__table__.columns} for m in db.scalars(select(outreach.Message).order_by(outreach.Message.id))]
            if len(messages)!=3 or any(m.get('reserved') or m.get('state') in ('queued','deferred','draft') for m in messages):raise RuntimeError('Unexpected executable/changed message history.')
            policy_fields=('prior_sent_count','do_not_contact','reason','reason_code','stopped_at')
            contacts={r.id:{k:getattr(r,k) for k in policy_fields} for r in db.execute(select(outreach.Contact.id,*[getattr(outreach.Contact,k) for k in policy_fields]).order_by(outreach.Contact.id)).yield_per(50)}
            protected={}
            for model in (OutreachBlacklist,Suppression):
                protected[model.__tablename__]=hash_json([{col.name:getattr(r,col.name) for col in model.__table__.columns} for r in db.scalars(select(model).order_by(model.id))])
            snapshot_digest=hashlib.sha256()
            for s in db.scalars(select(Snapshot).where(Snapshot.run_id.in_(run_ids)).order_by(Snapshot.id)).yield_per(20):
                snapshot_digest.update((dump({'id':s.id,'run_id':s.run_id,'company_id':s.company_id,'data':s.data,'outcome':s.outcome,'rank':s.rank})+'\n').encode())
            snapshots=snapshot_digest.hexdigest()
            return json.loads(dump({'accepted':accepted,'message_count':len(messages),'message_sha256':hash_json(messages),'protected_contacts':contacts,
                    'protected_tables':protected,'sender_sha256':hash_json({c.name:getattr(row,c.name) for c in outreach.Sender.__table__.columns}),
                    'snapshot_sha256':snapshots}))

    def assert_preserved(before,after):
        for key in ('accepted','message_count','message_sha256','protected_tables','sender_sha256','snapshot_sha256'):
            if before[key]!=after[key]:raise RuntimeError('Protected history/settings/research changed: '+key)
        for cid,value in before['protected_contacts'].items():
            if after['protected_contacts'].get(cid)!=value:raise RuntimeError('Existing contact counter/stop state changed: '+cid)

    def api(path,body=None):
        if not route_allowed(path,body,set(run_ids),allowed_contacts):raise RuntimeError('API route/body is outside the research-only whitelist.')
        state['api_calls']+=1
        response=client.get('/api'+path) if body is None else client.post('/api'+path,json=body)
        if response.status_code>=300:raise RuntimeError('Allowed API '+path+' returned HTTP'+str(response.status_code)+': '+response.text[:300])
        return response.json()

    def resource_guard():
        path=root/'resource-current.json'
        if not path.is_file() or time.time()-path.stat().st_mtime>120:raise RuntimeError('Resource monitor absent/stale; no blind processing.')
        observed=json.loads(path.read_text(encoding='utf-8-sig'))
        if not observed.get('safe') or observed.get('critical') or observed.get('host_available_mib',0)<512:raise RuntimeError('Resource floor prevents contact generation/export.')

    def gate():
        resource_guard();status=api('/outreach/status');validate_status(status);return status

    allowed_contacts=set();baseline=None
    try:
        resource_guard()
        with DB() as db:
            generations={};run_statuses={}
            for rid in run_ids:
                run=db.get(Run,rid)
                if not run or not run.title.startswith('National2026:'+national['selection_sha256'][:10]+':'):
                    raise RuntimeError('Checkpoint run is absent from this clone or does not match the frozen national selection.')
                if run.status not in ('completed','completed_with_warnings','cancelled','failed','interrupted'):raise RuntimeError('Every selected database run must actually be terminal; a stale checkpoint cursor is not sufficient.')
                if run.status not in ('completed','completed_with_warnings') and not args.terminal_stop:raise RuntimeError('A partial terminal run requires explicit --terminal-stop with STOP reason and held controller lock.')
                generations[rid]=run.generation
                run_statuses[rid]=run.status
            stop_proof.update(all_db_runs_terminal=True,run_statuses=run_statuses,run_generations=generations,
                              checkpoint_cursor_rewritten=False,held_until_postprocessing_finishes=True)
            save(paths['control'],stop_proof)
            names=[n.strip() for n in settings.outreach_admin_users.split(',')]
            actor=db.scalar(select(User).where(User.username.in_(names)).order_by(User.username))
            if actor is None:raise RuntimeError('An existing restored outreach administrator is required; no user is seeded.')
            # All immutable scope checks precede the sole temporary auth-session
            # write. Company/person facts are changed only by existing API routes.
            token,session=new_session(db,actor);session_id=session.id;csrf=session.csrf
            session.expires=now()+timedelta(hours=3);db.commit()
        client=httpx.Client(base_url='http://127.0.0.1:8000',trust_env=False,follow_redirects=False,timeout=90,
             cookies={'scout_session':token},headers={'x-csrf-token':csrf,'Origin':settings.app_origin})
        api('/auth/me');state['controls_before']=gate();baseline=policy_guard()
        scope=hash_json(generations)[:16];state['protection_scope']=scope
        before_path=root/(paths['protection_prefix']+'before-'+scope+'.json')
        if before_path.exists():assert_preserved(json.loads(before_path.read_text(encoding='utf-8-sig')),baseline)
        else:save(before_path,baseline)
        state['generations']=generations;save(state_path,state)
        for rid in run_ids:
            key=rid+':'+str(generations[rid])
            if key in state['syncs']:continue
            gate();result=api('/outreach/contacts/sync',{'run_id':rid});state['syncs'][key]={'at':now().isoformat(),'result':result}
            save(state_path,state);print(dump({'event':'actual_contact_sync','run_id':rid,'created':result.get('created')}),flush=True)
        with DB() as db:
            company_ids=list(db.scalars(select(Snapshot.company_id).join(Company).where(Snapshot.run_id.in_(run_ids),Snapshot.outcome=='qualified',Company.suppressed==False).distinct().order_by(Snapshot.company_id)))
        for company_id in company_ids:
            gate();record={'company_id':company_id,'targets':[],'skips':[]}
            with DB() as db:
                company=db.get(Company,company_id)
                if not company or company.suppressed or company.data.get('outcome')!='qualified':
                    record['skips'].append({'reason':'current_company_not_qualified_or_suppressed'});state['companies'][company_id]=record;save(state_path,state);continue
                people={p['person_id']:p for p in decision_makers_for(company.data,company.id)}
                for contact in db.scalars(select(outreach.Contact).where(outreach.Contact.company_id==company_id).order_by(outreach.Contact.id)):
                    allowed_contacts.add(contact.id)
                    person=people.get(contact.person_id)
                    if person:person=effective_role_person(person,contact.data.get('role_check'))
                    reason=None;budget=outreach.budget(db,contact)
                    if not person or not decision_maker_eligible(person,company.data):reason='current_role_or_profile_not_eligible'
                    elif contact.do_not_contact or budget['stopped']:reason='existing_stop_or_shared_suppression'
                    elif budget['sent_count']>=3 or budget['reserved']:reason='existing_message_limit_or_reservation'
                    elif blacklists_for(db,contact,outreach.preferred_address(db,contact)):reason='existing_manual_blacklist'
                    elif any(published_address(address,contact) for address in outreach.addresses(db,contact)):reason='published_individual_email_already_available'
                    if reason:record['skips'].append({'contact_id':contact.id,'person_id':contact.person_id,'reason':reason});continue
                    signature=target_signature(company.data,person,contact.data.get('role_check'));key=contact.id+':'+signature
                    if key in state['attempts']:
                        existing=state['attempts'][key]
                        if existing.get('status')!='complete':
                            started=datetime.fromisoformat(existing['started_at'])
                            event=db.scalar(select(outreach.Event).where(outreach.Event.contact_id==contact.id,outreach.Event.kind=='pattern_review',outreach.Event.created>=started).order_by(outreach.Event.created.desc()).limit(1))
                            retained=contact.data.get('pattern')
                            if not event or not isinstance(retained,dict) or hash_json(event.data)!=hash_json(retained):
                                raise RuntimeError('An interrupted pattern request needs exact persisted-event reconciliation; no blind repeat is allowed: '+contact.id)
                            state['attempts'][key]=record_response(root,key,{**existing,'recovered_existing_pattern_event_id':event.id},retained,filename=paths['responses'].name)
                            save(state_path,state)
                        record['targets'].append({'contact_id':contact.id,'person_id':contact.person_id,'checkpoint_key':key,'reused_completed_attempt':True});continue
                    stored=contact.data.get('pattern')
                    if isinstance(stored,dict):
                        preview=preview_existing_production_pattern(db,contact,company)
                        actual_event=db.scalar(select(outreach.Event).where(outreach.Event.contact_id==contact.id,outreach.Event.kind=='pattern_review').order_by(outreach.Event.created.desc()).limit(1))
                        if actual_event and same_actual_pattern_result(stored,preview,actual_event.data):
                            attempt={'started_at':now().isoformat(),'company_id':company_id,'person_id':contact.person_id,'contact_id':contact.id,
                                'performed_new_api_request':False,'reused_actual_pattern_event_id':actual_event.id,
                                'source':'Existing actual API pattern_review result exactly equals current pure production inference; no new API/event/address injected.'}
                            state['attempts'][key]=record_response(root,key,attempt,actual_event.data,filename=paths['responses'].name);save(state_path,state)
                            record['targets'].append({'contact_id':contact.id,'person_id':contact.person_id,'checkpoint_key':key,'reused_completed_attempt':True});continue
                    record['targets'].append({'contact_id':contact.id,'person_id':contact.person_id,'checkpoint_key':key,'reused_completed_attempt':False})
            # Scope is bounded to this one company. No global dashboard/contact
            # detail projection is requested merely to choose a target.
            for target in record['targets']:
                if target['reused_completed_attempt']:continue
                gate();attempt={'status':'inflight','started_at':now().isoformat(),'company_id':company_id,'person_id':target['person_id'],'performed_new_api_request':True,
                   'contact_id':target['contact_id'],'source':'Actual authenticated existing production generate endpoint; no manual result injection'}
                state['attempts'][target['checkpoint_key']]=attempt;save(state_path,state)
                result=api('/outreach/contacts/'+target['contact_id']+'/generate',{})
                state['attempts'][target['checkpoint_key']]=record_response(root,target['checkpoint_key'],attempt,result,filename=paths['responses'].name)
                save(state_path,state)
            state['companies'][company_id]=record;save(state_path,state)
            print(dump({'event':'company_pattern_evaluated','company_id':company_id,'targets':len(record['targets']),'skips':len(record['skips'])}),flush=True)
        state['controls_after_generation']=gate();assert_preserved(baseline,policy_guard())
        output=root/'workbooks';output.mkdir(exist_ok=True);workbooks=[]
        # Capture every current run only AFTER all sync/generation mutations, so
        # every retained workbook has the same operational revision semantics.
        for rid in run_ids:
            gate()
            with DB() as db:
                run=db.get(Run,rid)
                if run.generation!=generations[rid] or run.status!=run_statuses[rid]:raise RuntimeError('Research generation/status changed during contact workflow.')
            result=api('/runs/'+rid+'/export',{})
            for _ in range(180):
                if result.get('status')=='ready':break
                gate();time.sleep(1);result=api('/runs/'+rid+'/export',{})
            if result.get('status')!='ready' or not result.get('url'):raise RuntimeError('Actual RQ export did not complete within180seconds.')
            eid=export_id(result['url']);path=output/f'{rid}-generation-{generations[rid]}-export-{eid}.xlsx'
            metadata=path.with_suffix('.json')
            if path.exists():
                if not metadata.exists():raise RuntimeError('Existing immutable XLSX lacks download metadata; refuse overwrite.')
                item=json.loads(metadata.read_text(encoding='utf-8-sig'))
                if item['sha256']!=digest(path) or item['bytes']!=path.stat().st_size:raise RuntimeError('Existing immutable export hash/size changed.')
            else:
                temporary=path.with_suffix('.xlsx.partial');received=0
                with client.stream('GET',result['url']) as response:
                    if response.status_code!=200:raise RuntimeError('Authenticated XLSX download was not HTTP200.')
                    with temporary.open('xb') as stream:
                        for block in response.iter_bytes(1024**2):
                            received+=len(block)
                            if received>MAX_DOWNLOAD_BYTES:raise RuntimeError('Actual XLSX exceeds20MiB; preserve partial output and stop.')
                            stream.write(block)
                with zipfile.ZipFile(temporary) as z:
                    if not {'[Content_Types].xml','xl/workbook.xml'}.issubset(z.namelist()) or z.testzip() is not None:raise RuntimeError('Actual XLSX download failed integrity validation.')
                temporary.replace(path)
                item={'run_id':rid,'generation':generations[rid],'export_id':eid,'path':str(path),'bytes':path.stat().st_size,'sha256':digest(path),
                      'download_http_status':200,'captured_after_actual_pattern_workflow':True,'created_at':now().isoformat()}
                save(metadata,item)
            workbooks.append(item);save(paths['index'],{'status':'partial' if len(workbooks)<len(run_ids) else 'complete','workbooks':workbooks})
            print(dump({'event':'actual_post_pattern_export','run_id':rid,'export_id':eid,'bytes':item['bytes']}),flush=True)
        state['controls_after']=gate();after=policy_guard();assert_preserved(baseline,after)
        if digest(checkpoint_path)!=stop_proof['benchmark_checkpoint_sha256']:raise RuntimeError('The original research checkpoint/cursor changed during postprocessing.')
        state['benchmark_checkpoint_bytes_unchanged']=True
        save(root/(paths['protection_prefix']+'after-'+scope+'.json'),after)
        responses=[v for v in state['attempts'].values() if v.get('status')=='complete']
        state.update(status='complete',finished_at=now().isoformat(),current_workbook_index=paths['index'].name,
            summary={'qualified_company_ids_evaluated':len(company_ids),'actual_pattern_endpoint_results':sum(r.get('performed_new_api_request') is not False for r in responses),
                     'exact_existing_actual_pattern_results_reused':sum(r.get('performed_new_api_request') is False for r in responses),
                     'request_count_scope':'Cumulative distinct contact/evidence-signature requests, not unique people or published-email coverage.',
                     'pattern_statuses':dict(__import__('collections').Counter(r.get('pattern_status','unknown') for r in responses)),
                     'results_with_preferred_suggestion':sum(r.get('has_preferred_suggestion') is True for r in responses),
                     'real_emails_sent':0,'accepted_history_preserved':3,'current_workbooks':len(workbooks)})
        save(state_path,state);print(dump({'status':'complete','summary':state['summary']}),flush=True)
    except BaseException as exc:
        state.update(status='incomplete',error=type(exc).__name__+': '+str(exc),stopped_at=datetime.now(timezone.utc).isoformat())
        if baseline:
            try:assert_preserved(baseline,policy_guard());state['protected_history_preserved_on_error']=True
            except Exception as secondary:state['protection_error']=type(secondary).__name__+': '+str(secondary)
        save(state_path,state);raise
    finally:
        if client:
            try:api('/auth/logout',{})
            except Exception as exc:state['temporary_session_logout_warning']=type(exc).__name__
            finally:client.close()
        if session_id:
            with DB() as db:
                session=db.get(Session,session_id)
                if session:db.delete(session);db.commit()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--audit',default='/audit')
    parser.add_argument('--checkpoint',help='Explicit linked correction checkpoint, otherwise the original national benchmark checkpoint')
    parser.add_argument('--workflow-label',help='Fresh artifact prefix, for example precision-v8, preserving earlier workflow state/results/index')
    parser.add_argument('--terminal-stop',action='store_true',help='Explicit postprocessing after retained STOP reason; requires held controller lock and every DB run terminal, without erasing resume cursors')
    args=parser.parse_args()
    if os.name!='posix':raise RuntimeError('Run only inside the dedicated Linux benchmark API container.')
    import fcntl
    with (Path(args.audit)/'controller.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError as exc:raise RuntimeError('The research controller still holds its lock; no concurrent contact processing allowed.') from exc
        proof={'controller_lock_acquired_exclusive':True,'controller_lock_path':str(Path(args.audit)/'controller.lock'),
               'postprocessing_process_id':os.getpid(),'acquired_at':datetime.now(timezone.utc).isoformat()}
        execute(args,proof)


if __name__=='__main__':main()
