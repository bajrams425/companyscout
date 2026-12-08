"""Isolated real application/API/export acceptance using frozen company facts.

Refuses an existing database. This is an audit projection, not a discovery run,
and never imports manual annotations, sends mail or contacts a remote service.
"""
import copy
import hashlib
import json
import os
import time
from datetime import timedelta
from pathlib import Path
import httpx
from sqlalchemy import select,func
from app.auth import new_session,hasher
from app.db import DB,User,Run,Company,Snapshot,now,uid
from app.config import settings
from app import outreach
from app.decision_makers import decision_makers_for
from app.decision_roles import decision_maker_eligible
from app.quality import quality_metrics

ROOT=Path('/audit')
FLAGS=('outreach_enable_prospects','outreach_outbound_delivery_enabled','outreach_automatic_delivery_enabled','outreach_mailbox_access_enabled')


def main():
    assert os.environ.get('SCOUT_DECISION_MAKER_ISOLATED')=='1'
    assert settings.outreach_admin_users=='decision-maker-isolated'
    assert all(getattr(settings,k) is False for k in FLAGS)
    assert 'db:5432/' in settings.database_url
    cohort=json.loads((ROOT/'cohort-current-data.json').read_text())
    original_identities=json.loads((ROOT/'original-company-identities.json').read_text())
    rows=cohort['companies'];assert len(rows)==60
    selected={r['company_id'] for r in rows};assert len(selected)==60
    stamp=now();rid=uid()
    with DB() as db:
        assert db.scalar(select(func.count()).select_from(User))==0,'Never seed an existing database'
        assert db.scalar(select(func.count()).select_from(Company))==0
        assert db.scalar(select(func.count()).select_from(outreach.Message))==0
        user=User(username=settings.outreach_admin_users,password_hash=hasher.hash(os.urandom(32).hex()))
        db.add(user);db.flush()
        run=Run(id=rid,user_id=user.id,title='Decision-maker discovery: exact60 retained-source projection',status='completed',phase='completed',
            config={'source':'both','include_review':True,'evidence_replay_of':'frozen 60-company cohort; original per-company qualification filters retained in audit files',
                    'audit_projection':True,'max_candidates':60,'max_websites':0},
            dataset={'selection_sha256':cohort['selection_sha256'],'source_runs':sorted({r['source_run_id'] for r in rows}),
                     'source_modes':{mode:sum(r['source_mode']==mode for r in rows) for mode in {r['source_mode'] for r in rows}},
                     'limitations':'Retained structured facts plus23 original captures replayedoffline. No new public requests, discovery, registry query or mailbox verification.'},
            counters={'companies':len(rows),'qualified':sum(r['outcome']=='qualified' for r in rows)},warnings=['Isolated60-record acceptance projection, not independently verified legal entities or marketing permission.', 'Three source-identity links require human review; new people were not assigned to those historical entities.', 'Published individual work email is not mailbox deliverability; generated suggestions remain unverified.'],created=stamp,started=stamp,finished=stamp)
        db.add(run)
        for rank,row in enumerate(rows):
            data=copy.deepcopy(row['data'])
            # Audit metadata preserves continuity uncertainty without changing extracted facts.
            data['decision_maker_audit']={'source_run_id':row['source_run_id'],'source_snapshot_id':row['snapshot_id'],
                                            'source_mode':row['source_mode'],'identity_link':row.get('identity_link')}
            db.add(Company(id=row['company_id'],identity_key=original_identities[row['company_id']],data=data,suppressed=False))
            db.add(Snapshot(run_id=rid,company_id=row['company_id'],outcome=row['outcome'],rank=60-rank,data=data))
        sender=outreach.sender(db,True)
        assert sender.paused and sender.emergency_stop and outreach.mailbox_disconnected(sender)
        token,session=new_session(db,user);session.expires=stamp+timedelta(minutes=20)
        csrf=session.csrf;session_id=session.id;db.commit()
    client=httpx.Client(base_url='http://web:3000',cookies={'scout_session':token},headers={'x-csrf-token':csrf,'Origin':settings.app_origin},timeout=90,trust_env=False,follow_redirects=False)
    def api(path,body=None):
        response=client.get('/api'+path) if body is None else client.post('/api'+path,json=body)
        if response.status_code>=400:raise RuntimeError(f'API {path}: HTTP {response.status_code} '+response.text[:200])
        return response.json()
    def all_contacts(view):
        items=[];offset=0
        while True:
            page=api(f'/outreach/contacts?view={view}&limit=100&offset={offset}')
            items.extend(page['items']);offset+=len(page['items'])
            if offset>=page['total']:return {'items':items,'total':page['total']}
            assert page['items']
    try:
        assert api('/auth/me')['username']==settings.outreach_admin_users
        before=api('/outreach/status');assert before['counts']['accepted']==0
        sync=api('/outreach/contacts/sync',{'run_id':rid})
        contacts=all_contacts('all')['items']
        expected={(r['company_id'],p['person_id']):p for r in rows for p in decision_makers_for(r['data'],r['company_id'])}
        assert {(c['company_id'],c['person_id']) for c in contacts}==set(expected)
        patterns=[]
        for contact in contacts:
            person=expected[(contact['company_id'],contact['person_id'])]
            if contact.get('published_individual') or not decision_maker_eligible(person,next(r['data'] for r in rows if r['company_id']==contact['company_id'])):continue
            result=api('/outreach/contacts/'+contact['id']+'/generate',{})
            patterns.append({'contact_id':contact['id'],'result':result})
        export=api('/runs/'+rid+'/export',{})
        for _ in range(120):
            if export.get('status')=='ready':break
            time.sleep(1);export=api('/runs/'+rid+'/export',{})
        assert export.get('status')=='ready','Export worker did not finish'
        response=client.get(export['url']);assert response.status_code==200 and response.content.startswith(b'PK')
        (ROOT/'contacts.xlsx').write_bytes(response.content)
        contacts=all_contacts('all')['items']
        details=[api('/outreach/contacts/'+c['id']) for c in contacts]
        dashboard=api('/outreach/dashboard');after=api('/outreach/status')
        assert before['paused'] and after['paused'] and before['emergency_stop'] and after['emergency_stop']
        assert before['counts']['accepted']==after['counts']['accepted']==0
        assert all(c['sent_count']==0 for c in contacts)
        observed={'run_id':rid,'contact_scope':'all_selected_companies','include_review':True,'sync':sync,'contacts':contacts,
                  'contact_details':details,'patterns':patterns,'dashboard':dashboard,'contact_views':{v:all_contacts(v) for v in ('published','generated','missing','all')},
                  'controls_before':before,'controls_after':after,'export':export,
                  'workbookmetadata':{'bytes':len(response.content),'sha256':hashlib.sha256(response.content).hexdigest(),'download_http_status':response.status_code,'download_content_type':response.headers.get('content-type')},
                  'method':'Fresh isolated DB; unchanged production extract facts, actual CSRF-authenticated API, RQ export and real XLSX download. No production data writes. No transport calls.'}
        (ROOT/'application-observed.json').write_text(json.dumps(observed,ensure_ascii=False,indent=2,default=str))
        print(json.dumps({'run_id':rid,'dashboard':dashboard['metrics'],'workbook':observed['workbookmetadata'],'accepted_messages':after['counts']['accepted']},ensure_ascii=False),flush=True)
    finally:
        try:client.post('/api/auth/logout',json={})
        finally:
            client.close()
            from app.db import Session
            with DB() as db:
                session=db.get(Session,session_id)
                if session:db.delete(session);db.commit()


if __name__=='__main__':main()
