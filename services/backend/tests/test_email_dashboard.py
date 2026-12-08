"""Dashboard acceptance uses fictional reserved-domain facts and offline ledgers."""
import copy
from datetime import datetime, timezone
import hashlib
import os
from types import SimpleNamespace as NS
from uuid import uuid4

import pytest
from sqlalchemy import select

from app import email_dashboard as dashboard, outreach as service
from app.config import settings
from app.db import (DB, Company, Run, Snapshot, Export, now,
                    OutreachContact as Contact, OutreachAddress as Address,
                    OutreachMessage as Message, OutreachSender as Sender,
                    OutreachBlacklist as Blacklist)
from .test_email_suggestions import person as published_person
from .test_outreach_flow import flow

DATE = datetime(2026, 11, 20, 10, tzinfo=timezone.utc)


def contact(name='Ada Beispiel', company='company-a', *, email='ada@company.example', prior=0, test=False):
    person = published_person(name, 'CEO', email, company_id=company)
    return NS(id=person['person_id'], identity_key=hashlib.sha256((str(company)+name).encode()).hexdigest(),
              person_id=person['person_id'], company_id=company, prior_sent_count=prior,
              data={'name': name, 'company_name': company, 'position': 'CEO', 'person': person,
                    'authorized_self_test': test}, created=DATE, do_not_contact=False,
              reason=None, reason_code=None, stopped_at=None)


def address(who, email='ada@company.example', origin='published', kind='individual_business'):
    return NS(id=str(uuid4()), contact_id=who.id, email=email, email_key=hashlib.sha256(email.encode()).hexdigest(),
              origin=origin, kind=kind, status='generated_unverified' if origin=='generated_pattern' else 'published_not_delivery_verified',
              reviewed=origin=='published', created=DATE,
              data={'source_url':'https://company.example/team','collected':DATE.isoformat(),
                    'proofs':copy.deepcopy(who.data['person']['evidence'])})


def message(who, addr, campaign='production', *, mode=False):
    return NS(id=str(uuid4()), contact_id=who.id, address_id=addr.id, campaign_id=campaign,
              frozen={'test_mode':mode}, accepted_at=DATE, state='accepted', reserved=False,
              created=DATE, delivery_status='unknown', last_error={})


def rows(people, emails=(), messages=(), events=(), blacklists=()):
    campaigns=[NS(id='production',test_only=False),NS(id='test',test_only=True)]
    companies=[NS(id=cid,data={'legal_name':cid,'website':'https://shared.example/'})
               for cid in dict.fromkeys(p.company_id for p in people if p.company_id)]
    return dashboard.build_rows(people,list(emails),list(messages),campaigns,list(events),list(blacklists),companies,
                                global_reason='Mailbox disconnected — Sending disabled')


@pytest.mark.parametrize('defect', ['origin_only','generic','department','declared_general','wrong_person',
                                  'undated','unsafe_source','identity_conflict','wrong_entity'])
def test_published_view_requires_individual_named_publication_evidence(defect):
    who=contact(); addr=address(who)
    if defect=='origin_only':who.data['person']['evidence']=[];addr.data['proofs']=[]
    elif defect=='generic':addr.email='info@company.example'
    elif defect=='department':addr.email='hr@company.example'
    elif defect=='declared_general':addr.kind='general_company'
    elif defect=='wrong_person':
        who.data['person']['evidence'][-1]['context']='Grace Muster ada@company.example'
        addr.data['proofs']=[]
    elif defect=='undated':
        for proof in who.data['person']['evidence']:proof.pop('retrieved',None)
        addr.data['proofs']=[]
    elif defect=='unsafe_source':
        for proof in who.data['person']['evidence']:proof['url']='javascript:invalid'
        addr.data['proofs']=[]
    elif defect=='identity_conflict':who.data['person']['conflicts']=[{'field':'company_identity'}]
    elif defect=='wrong_entity':who.data['person']['company_id']='different-legal-company'
    result,_=rows([who],[addr])
    assert not dashboard.in_view(result[0],'published')
    assert dashboard.present_row(result[0],'missing')['email'] is None
    assert dashboard.present_row(result[0],'missing')['generate'] is None


def test_published_generated_secondary_addresses_stay_separate_and_generic_never_fills_missing():
    who=contact(); pub=address(who); generated=address(who,'ada.beispiel@company.example','generated_pattern')
    generic=address(who,'info@company.example','published','general_company')
    result,_=rows([who],[generic,generated,pub]); row=result[0]
    assert dashboard.in_view(row,'published') and dashboard.in_view(row,'generated')
    assert dashboard.present_row(row,'published')['email']==pub.email
    assert dashboard.present_row(row,'published')['generate'] is False
    assert dashboard.present_row(row,'generated')['email']==generated.email
    assert dashboard.present_row(row,'generated')['generate'] is True
    assert dashboard.present_row(row,'generated')['eligibility']['eligible'] is False
    missing,_=rows([who],[generic])
    assert dashboard.in_view(missing[0],'missing')
    assert dashboard.present_row(missing[0],'missing')['email'] is None


def test_company_three_total_is_not_individual_three_and_shared_website_is_not_identity():
    ada=contact(); grace=contact('Grace Muster',email='grace@company.example')
    other=contact('Bert Muster','company-b',email='bert@company.example')
    aa,ga,ba=address(ada),address(grace,'grace@company.example'),address(other,'bert@company.example')
    result,groups=rows([ada,grace,other],[aa,ga,ba],
                       [message(ada,aa),message(ada,aa),message(grace,ga)])
    by_id={r['id']:r for r in result}
    assert by_id[ada.id]['production_sent_count']==2
    assert by_id[grace.id]['production_sent_count']==1
    assert all(by_id[p.id]['company_production_sent_count']==3 for p in (ada,grace))
    assert all(dashboard.in_view(by_id[p.id],'company_limit') for p in (ada,grace))
    assert by_id[other.id]['company_production_sent_count']==0
    assert len(groups)==2 and not by_id[ada.id]['budget_limited']


def test_test_history_unknown_floors_and_matched_replies_are_not_prospect_activity():
    who=contact(test=True,prior=2); addr=address(who)
    messages=[message(who,addr,'test',mode=True) for _ in range(3)]
    events=[NS(contact_id=who.id,message_id=messages[0].id,kind='human_reply')]
    result,_=rows([who],[addr],messages,events); row=result[0]
    assert row['production_sent_count']==0 and row['test_sent_count']==3
    assert row['unknown_history_count']==2 and row['shared_budget_sent_count']==5
    assert row['test_replied'] and not row['production_replied']
    assert not dashboard.in_view(row,'new') and not dashboard.in_view(row,'replied')
    assert not dashboard.in_view(row,'company_limit')


def test_reply_requires_own_matched_outgoing_id_and_legacy_stop_rows_do_not_count():
    who=contact(); addr=address(who); sent=message(who,addr)
    unmatched=[NS(contact_id=who.id,message_id=None,kind='human_reply'),
               NS(contact_id=who.id,message_id='unrelated',kind='human_reply')]
    result,_=rows([who],[addr],[sent],unmatched)
    assert dashboard.in_view(result[0],'contacted') and not dashboard.in_view(result[0],'replied')
    result,_=rows([who],[addr],[sent],[*unmatched,NS(contact_id=who.id,message_id=sent.id,kind='human_reply')])
    assert dashboard.in_view(result[0],'replied') and not dashboard.in_view(result[0],'contacted')


def test_conflicting_test_metadata_is_never_counted_as_production():
    who=contact(); addr=address(who)
    assert dashboard.message_mode(message(who,addr,'test',mode=False),NS(test_only=True),who)=='test'
    assert dashboard.message_mode(message(who,addr,'production',mode=True),NS(test_only=False),who)=='test'


def test_published_source_is_the_actual_named_proof_not_stale_address_metadata():
    who=contact();addr=address(who);addr.data['source_url']='https://stale.example/unrelated'
    result,_=rows([who],[addr])
    assert dashboard.present_row(result[0],'published')['email_source_url']=='https://company.example/team'


def test_secondary_email_blacklist_does_not_silently_block_a_different_published_address():
    who=contact();pub=address(who);generated=address(who,'ada.beispiel@company.example','generated_pattern')
    blocked=NS(id='block-secondary',scope='email',target_key=generated.email_key,active=True,
               company_id=who.company_id,contact_id=who.id,address_id=generated.id,reason='OFFLINE exact email block',
               created=DATE,updated=DATE,removed_at=None,removal_reason=None)
    result,_=rows([who],[pub,generated],blacklists=[blocked])
    assert dashboard.in_view(result[0],'blacklisted')
    assert dashboard.present_row(result[0],'generated')['blacklisted'] is True
    assert dashboard.present_row(result[0],'published')['blacklisted'] is False
    assert dashboard.present_row(result[0],'blacklisted')['email']==generated.email


def test_shared_email_reimport_inherits_optout_but_not_legal_identity_or_own_history():
    ada=contact();grace=contact('Grace Muster','company-b',email='ada@company.example')
    ada.do_not_contact=True;ada.reason_code='unsubscribed';ada.reason='OFFLINE persistent opt-out';ada.stopped_at=DATE
    aa=address(ada);ga=address(grace)
    result,groups=rows([ada,grace],[aa,ga],[message(ada,aa) for _ in range(3)])
    by_id={r['id']:r for r in result}
    assert by_id[grace.id]['unsubscribed'] and by_id[grace.id]['do_not_contact']
    assert dashboard.in_view(by_id[grace.id],'unsubscribed')
    assert by_id[grace.id]['production_sent_count']==0 and by_id[grace.id]['shared_budget_sent_count']==3
    assert by_id[grace.id]['company_production_sent_count']==0
    assert len(groups)==2 and not grace.do_not_contact


def test_same_company_mailbox_claimed_for_distinct_people_is_reviewed_not_published():
    ada=contact();grace=contact('Grace Muster',email='ada@company.example')
    aa=address(ada);ga=address(grace)
    result,_=rows([ada,grace],[aa,ga])
    assert all(not dashboard.in_view(row,'published') for row in result)
    assert all(dashboard.in_view(row,'review') for row in result)
    assert {row['id'] for row in result}=={ada.id,grace.id}


def test_duplicate_alias_records_for_one_stable_person_do_not_create_a_false_conflict():
    ada=contact();alias=copy.deepcopy(ada);alias.id='separate-operational-alias'
    alias.identity_key=hashlib.sha256(alias.id.encode()).hexdigest()
    result,_=rows([ada,alias],[address(ada),address(alias)])
    assert len(result)==2 and all(dashboard.in_view(row,'published') for row in result)


@pytest.mark.integration
@pytest.mark.skipif(os.environ.get('RUN_INTEGRATION')!='1',reason='Explicit isolated infrastructure is required')
class TestDashboardDatabase:
    def company(self,flow,name='OFFLINE dashboard GmbH'):
        with DB() as db:
            row=Company(identity_key=uuid4().hex,data={'legal_name':flow.prefix+' '+name,'website':'https://company.example/'})
            db.add(row);db.commit();flow.company_ids.append(row.id);return row.id

    def contact(self,flow,company_id,name,email=None,origin='published'):
        person=published_person(name,'CEO',email,company_id=company_id)
        cid,aid=flow.contact(email=email or 'temporary@company.example',authorized=False,company_id=company_id,person=person)
        with DB() as db:
            who=db.get(Contact,cid);who.data={**who.data,'company_name':flow.prefix+' company'}
            addr=db.get(Address,aid)
            if email is None:db.delete(addr);aid=None
            elif origin=='published':
                service.add_address(db,who,email,'published',evidence={'source_url':'https://company.example/team',
                    'collected':DATE.isoformat(),'proofs':copy.deepcopy(person['evidence'])})
            else:addr.origin=origin;addr.reviewed=False
            db.commit()
        return cid,aid

    def test_query_default_search_sort_null_dates_and_pagination_are_read_only(self,flow):
        company_id=self.company(flow)
        ada,aa=self.contact(flow,company_id,'Ada Beispiel','ada@company.example')
        grace,ga=self.contact(flow,company_id,'Grace Muster','grace@company.example')
        missing,_=self.contact(flow,company_id,'Bert Muster',None)
        gen,_=self.contact(flow,company_id,'Carla Muster','carla@company.example','generated_pattern')
        campaign=flow.campaign([ada])
        with DB() as db:
            db.add(Message(campaign_id=campaign,contact_id=ada,address_id=aa,step=1,
                message_id='<offline.'+uuid4().hex+'@company.example>',state='accepted',
                frozen={'test_mode':True},accepted_at=DATE,reserved=False));db.commit()
            total=db.query(Contact).count()
            result=dashboard.query_contacts(db,q=flow.prefix)
            assert {r['id'] for r in result['items']}=={ada,grace}
            assert result['view']=='published' and result['total']==2
            for sort in dashboard.SORTS:
                for direction in ('asc','desc'):
                    all_rows=dashboard.query_contacts(db,q=flow.prefix,view='all',sort=sort,direction=direction)
                    assert len(all_rows['items'])==4
            first=dashboard.query_contacts(db,q=flow.prefix,limit=1)
            second=dashboard.query_contacts(db,q=flow.prefix,limit=1,offset=1)
            assert first['items'][0]['id']!=second['items'][0]['id']
            assert dashboard.query_contacts(db,q='Grace Muster')['items'][0]['id']==grace
            assert dashboard.query_contacts(db,q=flow.prefix,view='generated')['items'][0]['id']==gen
            assert dashboard.query_contacts(db,q=flow.prefix,view='missing')['items'][0]['id']==missing
            assert db.query(Contact).count()==total
        assert not flow.transport_calls

    def test_company_email_and_contact_blocks_are_distinct_and_optout_survives_removal(self,flow):
        company_id=self.company(flow)
        ada,aa=self.contact(flow,company_id,'Ada Beispiel','ada@company.example')
        grace,ga=self.contact(flow,company_id,'Grace Muster','grace@company.example')
        with DB() as db:
            who=db.get(Contact,ada);service.stop_contact(db,who,'unsubscribed','OFFLINE persistent opt-out')
            stopped=who.stopped_at;db.commit()
            for scope,ids in [('company',{'company_ids':[company_id]}),('contact',{'contact_ids':[ada]}),('email',{'address_ids':[aa]})]:
                dashboard.set_blacklists(db,**ids,reason='OFFLINE manual '+scope,actor=flow.admin_id);db.commit()
            assert service.contact_dto(db,db.get(Contact,grace))['do_not_contact'] is True
            for ids in ({'company_ids':[company_id]},{'contact_ids':[ada]},{'address_ids':[aa]}):
                dashboard.set_blacklists(db,**ids,reason='OFFLINE remove manual only',actor=flow.admin_id,remove=True);db.commit()
            db.expire_all();who=db.get(Contact,ada)
            assert who.do_not_contact and who.reason_code=='unsubscribed' and who.stopped_at==stopped
            assert service.contact_dto(db,db.get(Contact,grace))['do_not_contact'] is False
            assert len(list(db.scalars(select(Blacklist).where(Blacklist.company_id==company_id))))==3
            assert all(not b.active and b.removed_at for b in db.scalars(select(Blacklist).where(Blacklist.company_id==company_id)))
        company_history=[e for e in flow.detail(grace)['history'] if e['data'].get('scope')=='company']
        assert {e['kind'] for e in company_history}=={'manual_blacklist_added','manual_blacklist_removed'}
        assert not flow.transport_calls

    def test_bulk_blacklist_validation_is_atomic_and_generic_addresses_are_not_promoted(self,flow):
        company_id=self.company(flow);cid,aid=self.contact(flow,company_id,'Ada Beispiel','info@company.example')
        with DB() as db:
            with pytest.raises(ValueError):
                dashboard.set_blacklists(db,contact_ids=[cid,str(uuid4())],reason='OFFLINE invalid bulk',actor=flow.admin_id)
            db.rollback()
            assert not list(db.scalars(select(Blacklist).where(Blacklist.contact_id==cid)))
            result=dashboard.query_contacts(db,q=flow.prefix)
            assert result['items']==[]
            all_rows=dashboard.query_contacts(db,q=flow.prefix,view='all')
            assert all_rows['items'][0]['email'] is None
        assert flow.detail(cid)['addresses'][0]['kind']=='general_company'
        assert not flow.transport_calls

    def test_blacklist_resync_preserves_research_exports_and_original_contact_identity(self,flow,monkeypatch,tmp_path):
        import xlsxwriter
        monkeypatch.setattr(settings,'data_dir',tmp_path)
        person=published_person('Ada Beispiel','CEO','ada@company.example')
        facts={'legal_name':flow.prefix+' GmbH','roles':[{'name':'Ada Beispiel','title':'CEO','entity_type':'person','email':person['email']}],
               'contacts':[],'evidence':person['evidence'],'collected':DATE.isoformat(),'conflicts':[]}
        with DB() as db:
            company=Company(identity_key=uuid4().hex,data=copy.deepcopy(facts));db.add(company);db.flush()
            run=Run(user_id=flow.admin_id,title=flow.prefix,config={},status='completed');db.add(run);db.flush()
            snap=Snapshot(run_id=run.id,company_id=company.id,outcome='qualified',rank=100,data=copy.deepcopy(facts));db.add(snap)
            export=Export(run_id=run.id,version=1,manifest={'offline_fixture':True});db.add(export);db.commit()
            flow.company_ids.append(company.id);flow.run_ids.append(run.id)
            export_id=export.id;run_id=run.id;snapshot_id=snap.id;company_id=company.id
        path=tmp_path/'exports'/(export_id+'.xlsx');path.parent.mkdir()
        with xlsxwriter.Workbook(path) as workbook:workbook.add_worksheet('Companies').write(0,0,'OFFLINE fictional preservation fixture')
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        try:
            with DB() as db:
                service.sync_contacts(db,run_id);db.commit()
                cid=db.scalar(select(Contact.id).where(Contact.company_id==company_id))
                assert cid is not None
                dashboard.set_blacklists(db,company_ids=[company_id],reason='OFFLINE persistent company block',actor=flow.admin_id);db.commit()
                assert service.sync_contacts(db,run_id)==0;db.commit()
                assert db.scalar(select(Contact.id).where(Contact.company_id==company_id))==cid
                assert service.contact_dto(db,db.get(Contact,cid))['do_not_contact'] is True
                assert db.get(Company,company_id).data==facts and db.get(Snapshot,snapshot_id).data==facts
                assert db.get(Export,export_id).valid and hashlib.sha256(path.read_bytes()).hexdigest()==digest
        finally:
            with DB() as db:db.delete(db.get(Export,export_id));db.commit()
        assert not flow.transport_calls

    def test_office_hours_save_is_future_only_and_cannot_change_any_delivery_guard_or_counter(self,flow,monkeypatch):
        for setting in ('outreach_mailbox_access_enabled','outreach_outbound_delivery_enabled',
                        'outreach_automatic_delivery_enabled','outreach_enable_prospects'):
            monkeypatch.setattr(settings,setting,False)
        cid,_=flow.contact()
        with DB() as db:
            who=db.get(Contact,cid);who.prior_sent_count=3;who.do_not_contact=True
            who.reason_code='unsubscribed';who.stopped_at=DATE
            sender=db.get(Sender,flow.sender_id);sender.paused=True;sender.emergency_stop=True
            sender.data={**sender.data,'mailbox_disconnected':True};config=copy.deepcopy(sender.config);db.commit()
        original=flow.detail(cid)['contact']
        expected={'weekdays':[1,2,3,4,5],'start':'09:30','end':'16:00','timezone':'Europe/Berlin'}
        response=flow.post('/office-hours',expected)
        assert response.status_code==200,response.text
        assert response.json()=={**expected,'active':False,'future_only':True}
        assert flow.client.get('/api/outreach/office-hours').json()==response.json()
        with DB() as db:
            sender=db.get(Sender,flow.sender_id)
            assert sender.config==config and sender.paused and sender.emergency_stop
            assert sender.data['mailbox_disconnected'] is True and sender.data['office_hours']==expected
        after=flow.detail(cid)['contact']
        assert after['sent_count']==original['sent_count']==3
        assert after['do_not_contact'] is True and after['stopped_at']==original['stopped_at']
        for setting in ('outreach_mailbox_access_enabled','outreach_outbound_delivery_enabled',
                        'outreach_automatic_delivery_enabled','outreach_enable_prospects'):
            assert getattr(settings,setting) is False
        assert not flow.transport_calls

    @pytest.mark.parametrize('override', [
        {'weekdays':[]},{'weekdays':[1,1]},{'weekdays':[0]}, {'weekdays':[True]},
        {'start':'9:00'},{'start':'17:00','end':'09:00'},{'end':'24:00'},
        {'timezone':'UTC'},{'outbound_delivery_enabled':True},{'mailbox_disconnected':False},
    ])
    def test_invalid_or_unlocking_office_hours_payload_is_rejected_without_saving(self,flow,override):
        with DB() as db:before=copy.deepcopy(db.get(Sender,flow.sender_id).data)
        payload={**dashboard.OFFICE_HOURS,**override}
        result=flow.post('/office-hours',payload)
        assert result.status_code==422,result.text
        with DB() as db:assert db.get(Sender,flow.sender_id).data==before
        assert not flow.transport_calls

    def test_new_dashboard_mutations_require_admin_and_csrf(self,flow):
        from fastapi.testclient import TestClient
        from app import main
        from .test_outreach_flow import PASSWORD
        company_id=self.company(flow);cid,_=self.contact(flow,company_id,'Ada Beispiel','ada@company.example')
        paths=[('/blacklist',{'contact_ids':[cid],'reason':'OFFLINE authorization test'}),
               ('/blacklist/remove',{'contact_ids':[cid]}),('/office-hours',dashboard.OFFICE_HOURS)]
        for path,payload in paths:
            assert flow.client.post('/api/outreach'+path,json=payload).status_code==403
        with TestClient(main.app,base_url=settings.app_origin) as reader:
            login=reader.post('/api/auth/login',json={'username':flow.regular_username,'password':PASSWORD})
            assert login.status_code==200
            for path,payload in paths:
                assert reader.post('/api/outreach'+path,json=payload,
                                   headers={'x-csrf-token':login.json()['csrf']}).status_code==403
            assert reader.get('/api/outreach/dashboard').status_code==200
        with DB() as db:assert not list(db.scalars(select(Blacklist).where(Blacklist.company_id==company_id)))
        assert not flow.transport_calls

    def test_read_models_do_not_reexpose_suppressed_phone_in_old_named_email_proofs(self,flow):
        import json
        from app.db import Suppression
        from app.privacy import fingerprint
        from app.quality import phone_key
        company_id=self.company(flow);cid,_=self.contact(flow,company_id,'Ada Beispiel','ada@company.example')
        phone='+49 30 55555123'
        with DB() as db:
            who=db.get(Contact,cid);facts=copy.deepcopy(who.data)
            facts['person']['evidence'][-1]['context']+=' Telephone '+phone
            who.data=facts
            db.add(Suppression(kind='contact',fingerprint=fingerprint(phone_key(phone)),actor_id=flow.admin_id));db.commit()
        for path in ('/api/outreach/contacts?view=published&q='+flow.prefix,'/api/outreach/contacts/'+cid):
            response=flow.client.get(path)
            assert response.status_code==200,response.text
            text=json.dumps(response.json(),ensure_ascii=False)
            assert phone not in text and phone_key(phone) not in text
        with DB() as db:assert db.get(Contact,cid).data==facts
        assert not flow.transport_calls

    def test_origin_label_alone_does_not_claim_verified_person_publication_in_details(self,flow):
        cid,aid=flow.contact(email='ada@company.example',authorized=False)
        with DB() as db:
            addr=db.get(Address,aid);addr.origin='published';addr.reviewed=True
            addr.data={'source_url':'https://company.example/contact','collected':DATE.isoformat()};db.commit()
        details=flow.detail(cid)
        assert details['contact']['generate'] is None
        assert details['contact']['origin']=='unknown' and details['contact']['stored_origin']=='published'
        assert details['addresses'][0]['generate'] is None
        assert details['addresses'][0]['email_status']!='published_not_delivery_verified'
        assert not flow.transport_calls

    def test_selected_generated_secondary_cannot_inherit_the_published_address_source(self,flow):
        company_id=self.company(flow);cid,_=self.contact(flow,company_id,'Ada Beispiel','ada@company.example')
        with DB() as db:
            generated=service.add_address(db,db.get(Contact,cid),'ada.beispiel@company.example','generated_pattern',
                evidence={'source_url':'https://company.example/pattern-examples','pattern':'first.last'})
            db.commit();aid=generated.id
        result=flow.client.get('/api/outreach/contacts/'+cid+'?address_id='+aid)
        assert result.status_code==200,result.text
        person=result.json()['contact']
        assert person['email']=='ada.beispiel@company.example' and person['generate'] is True
        assert person['email_source_url'] is None and person.get('source_url') is None
        assert person['reviewed'] is False and person['status']=='generated_unverified'
        assert person['evidence']['pattern']=='first.last'
        assert 'proofs' not in person['evidence']
        assert not flow.transport_calls
