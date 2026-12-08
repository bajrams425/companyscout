"""Fictional API/privacy regressions. Database cases need isolated test services."""
import copy
import json
import os
from pathlib import Path
from urllib.parse import quote
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.db import DB,Run,Company,Snapshot,Candidate,User,Export,now
from app.main import app
from app.config import settings
from app.privacy import scrub,fingerprint
from app.contact_filters import matches_contact_filter
from app.assessment import presented
from app.quality import quality_metrics
from app.decision_makers import annotate_decision_makers,decision_makers_for
from app.exporting import generate_export
from app.benchmark import read_table
from .test_integration import environment

integration=pytest.mark.skipif(os.environ.get('RUN_INTEGRATION')!='1',reason='Explicit isolated infrastructure required')


def facts(index=0,email=None,title='CEO'):
    host=f'company-{index}.example.org';source='https://'+host+'/team/'
    person={'name':'Anna Beispiel','entity_type':'person','title':title,'email':email,'phone':None,'source_url':source,
            'context':'Anna Beispiel '+title+(' '+email if email else ''),'collected':'2026-11-10T10:00:00+00:00'}
    proof={'field':'roles','value':{k:person[k] for k in ('name','entity_type','title')},'url':source,'retrieved':person['collected'],
           'method':'OFFLINE first-party named card','context':person['context']}
    result={'trading_name':f'OFFLINE Company {index}','legal_name':f'OFFLINE Company {index} GmbH','website':'https://'+host+'/',
            'legal_form':'GmbH','registered_address':'Teststraße 1, 01001 Teststadt','locations':[{'kind':'published_office','postcode':'01001','locality':'Teststadt','country':'DE'}],
            'service_areas':[],'services':['IT-Beratung'],'profiles':['OFFLINE IT consulting'],'roles':[person],
            'contacts':[{'kind':'email','value':'info@'+host,'association':'company'}],
            'register_court':'Teststadt','register_type':'HRB','register_number':str(90000+index),'registration_status':'published_on_website',
            'identity_match':True,'geographic_match':True,'collected':person['collected'],'conflicts':[],'evidence':[proof],
            'legal_notice_urls':['https://'+host+'/impressum/'],'sources':[],'crawl':{'page_count':1,'attempted':True},'outcome':'qualified','rank':100-index,'reasons':[],'candidate_ids':[]}
    if email:result['evidence'].append({'field':'roles.email','value':email,'url':source,'retrieved':person['collected'],'method':'OFFLINE explicit work email','context':'Anna Beispiel '+email})
    return result


def test_scrub_removes_nested_person_contacts_candidates_and_proofs_without_general_fallback(monkeypatch):
    monkeypatch.setattr(settings,'session_secret','offline-test-secret-at-least-32-characters')
    email='anna@company-0.example.org';d=facts(email=email)
    d['roles'][0]['email_candidates']=[email]
    d['roles'][0]['contact_evidence']=[copy.deepcopy(d['evidence'][-1])]
    d['roles'][0]['attribution_conflicts']=[{'field':'email','context':'Old publication '+email}]
    # Remove the artificial conflict before establishing the baseline, but keep
    # it in the stale denormalised DTO to exercise recursive redaction.
    d['roles'][0]['attribution_conflicts']=[];annotate_decision_makers(d,'fixture-company')
    assert matches_contact_filter(d,'attributed_email')
    d['decision_makers'][0]['context']+=' '+quote(email,safe='')
    d['decision_makers'][0]['email_candidates']=[email]
    d['decision_makers'][0]['evidence'].append({'field':'roles.email','value':email,'url':d['website'],'retrieved':d['collected'],'context':email})
    d['roles'][0]['attribution_conflicts']=[{'field':'email','context':'Historical '+email}]
    redacted=scrub(d,{fingerprint(email)})
    serialised=json.dumps(redacted).casefold()
    assert email not in serialised and quote(email,safe='').casefold() not in serialised
    assert redacted['roles'][0]['email'] is None and redacted['roles'][0]['email_candidates']==[]
    people=decision_makers_for(redacted,'fixture-company')
    assert len(people)==1 and people[0]['email'] is None and people[0]['email_candidates']==[]
    assert people[0]['email_classification']=='generic_company_email'
    assert not matches_contact_filter(redacted,'attributed_email')
    assert matches_contact_filter(redacted,'ceo_director')
    metrics=quality_metrics([{'outcome':'qualified','data':redacted}])
    assert metrics['counts']['attributed_email_companies']==0 and metrics['counts']['generic_only_companies']==1
    assert redacted['outcome']=='qualified' and redacted['contacts'][0]['value']=='info@company-0.example.org'
    assert d['roles'][0]['email']==email,'Scrubbing must not modify the caller payload.'


@pytest.mark.parametrize('email',['jörg@company-0.example.org','δοκιμή@company-0.example.org'])
def test_scrub_unicode_candidate_only_removes_context_encoded_links_and_source_proofs(monkeypatch,email):
    monkeypatch.setattr(settings,'session_secret','offline-test-secret-at-least-32-characters')
    d=facts();other='other@company-0.example.org';encoded=quote(email,safe='')
    role=d['roles'][0]
    role['email_candidates']=[email,other]
    role['context']='Ambiguous published mailboxes '+email+' and '+encoded+'; '+other
    proof={'field':'roles.email','value':{'email_candidates':[email,other]},
           'url':d['website']+'team/?contact='+encoded,'retrieved':d['collected'],
           'context':'Published candidate '+encoded,'method':'OFFLINE ambiguous named work contacts'}
    role['contact_evidence']=[copy.deepcopy(proof)]
    d['evidence'].append(copy.deepcopy(proof))
    d['conflicts']=[{'field':'email','context':'Ambiguous candidate '+encoded}]
    d['sources']=[{'url':d['website']+'team/?contact='+encoded,'context':'Source '+email}]
    annotate_decision_makers(d,'fixture-company')
    assert role['email'] is None and email in role['email_candidates']
    assert d['decision_makers'][0]['email'] is None

    redacted=scrub(d,{fingerprint(email)})
    serialised=json.dumps(redacted,ensure_ascii=False).casefold()
    assert email.casefold() not in serialised and encoded.casefold() not in serialised
    assert redacted['roles'][0]['email_candidates']==[other]
    assert redacted['roles'][0]['contact_evidence']==[] and redacted['conflicts']==[]
    assert '[suppressed contact]' in redacted['roles'][0]['context']
    assert '[suppressed contact]' in redacted['sources'][0]['url']
    assert not any(e.get('field')=='roles.email' for e in redacted['evidence'])
    assert redacted['contacts'][0]['value']=='info@company-0.example.org'
    assert decision_makers_for(redacted,'fixture-company')[0]['email'] is None
    assert role['email_candidates']==[email,other],'Scrubbing must preserve the caller payload.'


def test_contact_filters_include_explicit_secondary_senior_role_and_ignore_stale_dto():
    d=facts(title='CEO');second=copy.deepcopy(d['roles'][0]);second['title']='CTO';d['roles'].append(second)
    proof=copy.deepcopy(d['evidence'][0]);proof['value']['title']='CTO';proof['context']='Anna Beispiel CTO';d['evidence'].append(proof)
    assert matches_contact_filter(d,'ceo_director')
    assert matches_contact_filter(d,'senior_management')
    d['decision_makers']=[{'name':'Invented Person','company_id':'unrelated','email':'invented@example.org','email_classification':'publicly_attributed_work_email'}]
    view=presented(d,'actual-company')
    assert len(view['decision_makers'])==1 and view['decision_makers'][0]['company_id']=='actual-company'
    assert view['decision_makers'][0]['name']=='Anna Beispiel' and view['decision_makers'][0]['email'] is None


@pytest.mark.parametrize('previously_central',[False,True])
def test_fresh_named_phone_classification_survives_cached_company_merge(previously_central):
    from app.jobs import merge_offices
    current=facts();incoming=copy.deepcopy(current);phone='+49 30 1234567'
    current['contacts'].append({'kind':'phone','value':phone,'association':'company'})
    current['evidence'].append({'field':'contacts','value':{'kind':'phone','value':phone,'association':'company'},
                               'url':current['website']+('impressum/' if previously_central else 'team/'),
                               'retrieved':current['collected'],'method':'OFFLINE prior contact pass','context':'Telefon: '+phone})
    incoming['contacts'].append({'kind':'phone','value':phone,'association':'published_person_contact'})
    merged=merge_offices(current,incoming)
    saved=next(c for c in merged['contacts'] if c['kind']=='phone')
    assert saved['association']==('company' if previously_central else 'published_person_contact')


def seed_snapshots(rid,count=23):
    ids=[]
    with DB() as db:
        run=db.get(Run,rid);run.status='completed';run.finished=now();run.config={'include_review':True}
        for index in range(count):
            email=f'anna.{index}@company-{index}.example.org' if index>=12 else None
            title={12:'CTO',13:'CFO',14:'Head of Engineering'}.get(index,'CEO')
            d=facts(index,email,title);d['decision_makers']=[{'name':'Stale Person','company_id':'wrong-company','email':'info@company-0.example.org'}]
            company=Company(identity_key='fixture:exec-api:'+rid+':'+str(index),data=d);db.add(company);db.flush();ids.append(company.id)
            db.add(Snapshot(run_id=rid,company_id=company.id,outcome='qualified',rank=100-index,data=d))
        db.commit()
    return ids


@pytest.mark.integration
@integration
def test_api_filters_before_ten_result_pagination_and_binds_each_actual_company(environment):
    uid,rid=environment;ids=seed_snapshots(rid)
    with DB() as db:username=db.get(User,uid).username
    with TestClient(app) as client:
        assert client.get(f'/api/runs/{rid}/results?contact_filter=attributed_email').status_code==401
        csrf=client.post('/api/auth/login',json={'username':username,'password':'offline-test-password'}).json()['csrf']
        assert client.get(f'/api/runs/{rid}/results?contact_filter=unknown').status_code==422
        assert client.get(f'/api/runs/{rid}/results?offset=-1').status_code==422
        first=client.get(f'/api/runs/{rid}/results?contact_filter=attributed_email').json()
        last=client.get(f'/api/runs/{rid}/results?contact_filter=attributed_email&offset=10').json()
        assert len(first)==10 and len(last)==1
        assert [r['company_id'] for r in first]==ids[12:22] and last[0]['company_id']==ids[22]
        assert len(client.get(f'/api/runs/{rid}/results?contact_filter=senior_management').json())==3
        for row in first+last:
            p=row['data']['decision_makers'][0]
            assert p['company_id']==row['company_id'] and p['name']=='Anna Beispiel'
            assert p['email_classification']=='publicly_attributed_work_email' and p['email']!='info@company-0.example.org'
        assert first[0]['data']['decision_makers'][0]['person_id']!=first[1]['data']['decision_makers'][0]['person_id']
        ordinary=client.get(f'/api/runs/{rid}/results').json()
        assert len(ordinary)==10 and all(r['data']['decision_makers'][0]['email'] is None for r in ordinary)
        assert client.post(f'/api/companies/{ids[12]}/suppress-contact',json={'value':'anna.12@company-12.example.org'}).status_code==403
        summary=client.get(f'/api/runs/{rid}').json()
        assert summary['quality']['qualified']==23 and summary['quality']['counts']['attributed_email_companies']==11


@pytest.mark.integration
@integration
def test_suppression_updates_metrics_filters_and_actual_export_without_cross_company_leak(environment):
    uid,rid=environment;ids=seed_snapshots(rid,count=2)
    email='anna.'+rid+'@company-0.example.org'
    other='anna.'+rid+'@company-1.example.org'
    with DB() as db:
        for index,value in enumerate((email,other)):
            d=facts(index,value)
            d['roles'][0]['email_candidates']=[value]
            annotate_decision_makers(d,ids[index]);d['decision_makers'][0]['email_candidates']=[value]
            db.get(Company,ids[index]).data=copy.deepcopy(d)
            db.scalar(select(Snapshot).where(Snapshot.run_id==rid,Snapshot.company_id==ids[index])).data=copy.deepcopy(d)
        username=db.get(User,uid).username;db.commit()
    old_id=generate_export(rid)
    with TestClient(app) as client:
        csrf=client.post('/api/auth/login',json={'username':username,'password':'offline-test-password'}).json()['csrf']
        assert len(client.get(f'/api/runs/{rid}/results?contact_filter=attributed_email').json())==2
        response=client.post(f'/api/companies/{ids[0]}/suppress-contact',json={'value':email},headers={'x-csrf-token':csrf})
        assert response.status_code==200,response.text
        assert client.get('/api/exports/'+old_id).status_code==404
        filtered=client.get(f'/api/runs/{rid}/results?contact_filter=attributed_email').json()
        assert [r['company_id'] for r in filtered]==[ids[1]]
        detail=client.get(f'/api/companies/{ids[0]}?run_id={rid}').json()
        assert detail['data']['decision_makers'][0]['email'] is None
        assert detail['data']['decision_makers'][0]['email_classification']=='generic_company_email'
        assert email not in json.dumps(detail)
        stats=client.get(f'/api/runs/{rid}').json()['quality']
        assert stats['qualified']==2 and stats['counts']['attributed_email_companies']==1 and stats['counts']['generic_only_companies']==1
        assert stats['counts']['total_decision_makers']==2
    new_id=generate_export(rid)
    assert new_id!=old_id
    with DB() as db:
        for cls in (Company,Snapshot):
            rows=db.scalars(select(cls).where(cls.id.in_(ids))) if cls==Company else db.scalars(select(cls).where(cls.run_id==rid))
            for row in rows:
                if row.id==ids[0] or getattr(row,'company_id',None)==ids[0]:assert email not in json.dumps(row.data)
        assert not db.get(Export,old_id).valid
    path=settings.data_dir/'exports'/f'{new_id}.xlsx'
    rows,_=read_table(path,'Kontakte')
    first=next(r for r in rows if r['Unternehmens-ID']==ids[0]);second=next(r for r in rows if r['Unternehmens-ID']==ids[1])
    assert first['E-Mail']=='' and second['E-Mail']==other
    sources,_=read_table(path,'Quellen');assert email not in json.dumps(sources)


@pytest.mark.integration
@integration
def test_job_persistence_rebinds_poisoned_person_company_id(environment):
    from app.jobs import persist_result
    uid,rid=environment;d=facts(email='anna.persist@company-0.example.org')
    sid='fixture:persist:'+rid;d['candidate_ids']=[sid]
    d['decision_makers']=[{'name':'Stale Person','company_id':'wrong-company'}]
    with DB() as db:
        c=Candidate(run_id=rid,source_id=sid,data={'source_id':sid,'name':d['trading_name'],'websites':[d['website']]})
        db.add(c);db.commit();cid=c.id
    persist_result(rid,cid,d)
    with DB() as db:
        snap=db.scalar(select(Snapshot).where(Snapshot.run_id==rid));company=db.get(Company,snap.company_id)
        assert len(snap.data['decision_makers'])==1
        assert snap.data['decision_makers'][0]['company_id']==snap.company_id
        assert company.data['decision_makers'][0]['company_id']==company.id
        assert snap.data['decision_makers'][0]['email']=='anna.persist@company-0.example.org'
