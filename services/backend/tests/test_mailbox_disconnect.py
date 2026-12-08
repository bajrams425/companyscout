"""Default-off provider boundary and isolated durable-disconnect regressions."""
from datetime import timedelta
import os
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import select

from app import mail_transport as mail, outreach as service
from app.config import Settings, settings
from app.db import DB, OutreachAddress as Address, OutreachCampaign as Campaign, OutreachContact as Contact, OutreachMessage as Message, OutreachSender as Sender, now
from .test_outreach_flow import flow


REAL_SUBMIT=mail.submit_message


@pytest.mark.parametrize('entry',[
    'submit_message','_smtp_submit','_graph_submit','_smtp_connect','_imap_connect',
    '_graph_client','_graph_identity','access_token','test_connection','fetch_feedback','_graph_feedback',
])
def test_trusted_default_off_blocks_every_provider_entry_before_network_or_credentials(monkeypatch,entry):
    monkeypatch.setattr(settings,'outreach_outbound_delivery_enabled',False)
    monkeypatch.setattr(settings,'outreach_automatic_delivery_enabled',False)
    monkeypatch.setattr(settings,'outreach_mailbox_access_enabled',False)
    def forbidden(*args,**kwargs):pytest.fail('Disconnected transport must not access network or credentials')
    for target,key in [(mail,'_secure_read'),(mail.httpx,'Client'),(mail.smtplib,'SMTP'),(mail.smtplib,'SMTP_SSL'),(mail.imaplib,'IMAP4_SSL'),(mail.imaplib,'IMAP4')]:
        monkeypatch.setattr(target,key,forbidden)
    config={'mailbox_disconnected':False,'outbound_delivery_enabled':True,'test_mode':False,'transport':'graph'}
    calls={
        'submit_message':lambda:mail.submit_message({},config),
        '_smtp_submit':lambda:mail._smtp_submit({},b'',config),
        '_graph_submit':lambda:mail._graph_submit({},b'',config),
        '_smtp_connect':lambda:mail._smtp_connect(config),
        '_imap_connect':lambda:mail._imap_connect(config),
        '_graph_client':lambda:mail._graph_client('OFFLINE discarded token'),
        '_graph_identity':lambda:mail._graph_identity(SimpleNamespace(get=forbidden),config),
        'access_token':lambda:mail.access_token(config),
        'test_connection':lambda:mail.test_connection(config),
        'fetch_feedback':lambda:mail.fetch_feedback(config),
        '_graph_feedback':lambda:mail._graph_feedback(config,0,1),
    }
    with pytest.raises(mail.OutboundDeliveryDisabled,match='Sending disabled'):
        calls[entry]()


def test_server_defaults_and_persisted_unknown_are_fail_closed_and_drafts_remain_available(monkeypatch):
    assert Settings.model_fields['outreach_outbound_delivery_enabled'].default is False
    assert Settings.model_fields['outreach_automatic_delivery_enabled'].default is False
    assert Settings.model_fields['outreach_mailbox_access_enabled'].default is False
    monkeypatch.setattr(settings,'outreach_outbound_delivery_enabled',True)
    monkeypatch.setattr(settings,'outreach_automatic_delivery_enabled',True)
    monkeypatch.setattr(settings,'outreach_mailbox_access_enabled',True)
    assert service.mailbox_disconnected(None)
    assert service.mailbox_disconnected(SimpleNamespace(data={}))
    assert service.mailbox_disconnected(SimpleNamespace(data={'mailbox_disconnected':'false'}))
    assert not service.mailbox_disconnected(SimpleNamespace(data={'mailbox_disconnected':False}))
    with pytest.raises(mail.OutboundDeliveryDisabled):mail.require_mailbox_access({'mailbox_disconnected':True})
    with pytest.raises(mail.OutboundDeliveryDisabled):mail.require_mailbox_access({'mailbox_disconnected':'false'})
    monkeypatch.setattr(settings,'outreach_outbound_delivery_enabled',False)
    frozen=mail.build_frozen_message({'from_email':mail.TEST_FROM,'to_email':mail.TEST_TO,'subject':'OFFLINE draft only',
                                     'text_body':'This draft must not connect or submit.','message_id':'<offline.draft@example.org>'})
    assert frozen['message_id']=='<offline.draft@example.org>'


def test_automatic_delivery_lock_is_independent_of_prospect_mode_pause_and_server_send_gate(monkeypatch):
    monkeypatch.setattr(settings,'outreach_mailbox_access_enabled',True)
    monkeypatch.setattr(settings,'outreach_outbound_delivery_enabled',True)
    monkeypatch.setattr(settings,'outreach_automatic_delivery_enabled',False)
    monkeypatch.setattr(settings,'outreach_enable_prospects',True)
    row=SimpleNamespace(data={'mailbox_disconnected':False},paused=False,emergency_stop=False)
    assert 'Automatic delivery disabled' in service.delivery_block_reason(row)
    monkeypatch.setattr(settings,'outreach_outbound_delivery_enabled',False)
    monkeypatch.setattr(settings,'outreach_automatic_delivery_enabled',True)
    assert 'Outbound delivery disabled' in service.delivery_block_reason(row)


@pytest.mark.parametrize('entry',['submit_message','_smtp_submit','_graph_submit'])
def test_a_future_explicit_read_only_mailbox_gate_does_not_unlock_any_send_path(monkeypatch,entry):
    monkeypatch.setattr(settings,'outreach_mailbox_access_enabled',True)
    monkeypatch.setattr(settings,'outreach_outbound_delivery_enabled',False)
    config={'mailbox_disconnected':False,'outbound_delivery_enabled':True}
    mail.require_mailbox_access(config)
    def forbidden(*args,**kwargs):pytest.fail('Read-only mailbox access must not allow provider submission')
    monkeypatch.setattr(mail,'_smtp_connect',forbidden);monkeypatch.setattr(mail,'access_token',forbidden)
    with pytest.raises(mail.OutboundDeliveryDisabled,match='Sending disabled'):
        if entry=='submit_message':mail.submit_message({},config)
        else:getattr(mail,entry)({},b'',config)


@pytest.mark.parametrize('disable_at',['rcpt','data_ready'])
def test_smtp_rechecks_trusted_lock_immediately_before_data_body(monkeypatch,disable_at):
    monkeypatch.setattr(settings,'outreach_mailbox_access_enabled',True)
    monkeypatch.setattr(settings,'outreach_outbound_delivery_enabled',True)
    observed=[]
    class Connection:
        def mail(self,sender):return 250,b'OK'
        def rcpt(self,recipient):
            if disable_at=='rcpt':monkeypatch.setattr(settings,'outreach_outbound_delivery_enabled',False)
            return 250,b'OK'
        def putcmd(self,command):observed.append(command)
        def getreply(self):
            if disable_at=='data_ready':monkeypatch.setattr(settings,'outreach_outbound_delivery_enabled',False)
            return 354,b'Send data'
        def send(self,wire):pytest.fail('Revoked transport must never hand off message bytes')
        def close(self):observed.append('closed')
    monkeypatch.setattr(mail,'_smtp_connect',lambda config:Connection())
    with pytest.raises(mail.OutboundDeliveryDisabled):
        mail._smtp_submit({'envelope_from':mail.TEST_FROM,'envelope_to':[mail.TEST_TO]},b'OFFLINE message',{'mailbox_disconnected':False})
    assert observed==(['closed'] if disable_at=='rcpt' else ['data','closed'])


def test_graph_rechecks_trusted_lock_after_identity_before_sendmail_post(monkeypatch):
    monkeypatch.setattr(settings,'outreach_mailbox_access_enabled',True)
    monkeypatch.setattr(settings,'outreach_outbound_delivery_enabled',True)
    class Client:
        def __enter__(self):return self
        def __exit__(self,*args):return None
        def post(self,*args,**kwargs):pytest.fail('Revoked Graph adapter must never POST sendMail')
    monkeypatch.setattr(mail,'access_token',lambda config,prefix:'OFFLINE discarded token')
    monkeypatch.setattr(mail,'_graph_client',lambda token:Client())
    monkeypatch.setattr(mail,'_graph_identity',lambda client,config:monkeypatch.setattr(settings,'outreach_outbound_delivery_enabled',False))
    with pytest.raises(mail.OutboundDeliveryDisabled):mail._graph_submit({},b'OFFLINE message',{'mailbox_disconnected':False})


@pytest.mark.integration
@pytest.mark.skipif(os.environ.get('RUN_INTEGRATION')!='1',reason='Explicit isolated infrastructure is required')
class TestDisconnectedFlow:
    def test_read_only_mailbox_access_can_recover_feedback_without_enabling_delivery(self,flow,monkeypatch):
        monkeypatch.setattr(settings,'outreach_mailbox_access_enabled',True)
        monkeypatch.setattr(settings,'outreach_outbound_delivery_enabled',False)
        monkeypatch.setattr(settings,'outreach_automatic_delivery_enabled',False)
        with DB() as db:
            row=db.get(Sender,flow.sender_id)
            row.data={**row.data,'mailbox_disconnected':False,'feedback_connected':True};db.commit()
        calls=[]
        def read_feedback(*args,**kwargs):
            calls.append(kwargs);return {'connected':True,'events':[],'last_uid':1}
        monkeypatch.setattr(mail,'fetch_feedback',read_feedback)
        service.recover_outreach()
        assert flow.queue.calls and all('app.outreach.poll_feedback' in args for args,kwargs in flow.queue.calls)
        service.poll_feedback()
        assert len(calls)==1 and not flow.transport_calls
        status=flow.client.get('/api/outreach/status').json()
        assert status['mailbox_access_enabled'] is True and status['outbound_delivery_enabled'] is False

    def test_api_status_blocks_enqueue_resume_and_provider_checks_but_allows_drafts_and_optout(self,flow,monkeypatch):
        cid,aid=flow.contact();campaign=flow.campaign([cid])
        with DB() as db:
            row=db.get(Sender,flow.sender_id)
            row.data={**row.data,'mailbox_disconnected':True,'feedback_connected':True};row.paused=False;row.emergency_stop=False
            contact=db.get(Contact,cid);token=service.unsubscribe_token(contact,db.get(Address,aid));db.commit()
        monkeypatch.setattr(settings,'outreach_outbound_delivery_enabled',False)
        def forbidden(*args,**kwargs):pytest.fail('Locked API must never call a provider')
        monkeypatch.setattr(mail,'test_connection',forbidden);monkeypatch.setattr(mail,'fetch_feedback',forbidden)
        for path in ('/api/outreach/status','/api/outreach/sender'):
            response=flow.client.get(path);assert response.status_code==200
            assert response.json()['mailbox_disconnected'] is True and response.json()['outbound_delivery_enabled'] is False
        assert flow.client.get('/api/outreach/sender').json()['config']['from_email']==service.TEST_FROM
        preview=flow.preview(campaign)
        assert preview['items'][0]['eligible'] is False
        assert flow.post('/campaigns/'+campaign+'/enqueue',{'review_token':preview['review_token']}).status_code==422
        for path in ('/sender/resume','/campaigns/'+campaign+'/resume','/emergency-stop'):
            assert flow.post(path,{'enabled':False} if path=='/emergency-stop' else {}).status_code==422
        for path in ('/sender/test','/sender/feedback-test'):
            result=flow.post(path);assert result.status_code==200 and result.json()['ok'] is False and result.json()['status']=='disconnected'
        # A request cannot change a trusted gate or the persisted disconnect flag.
        assert flow.post('/sender/save',{'mailbox_disconnected':False}).status_code==422
        service.schedule_feedback();service.poll_feedback()
        assert not flow.queue.calls and not flow.transport_calls
        assert flow.client.get('/api/outreach/unsubscribe/'+token).status_code==200
        assert flow.detail(cid)['contact']['do_not_contact'] is False
        result=flow.client.post('/api/outreach/unsubscribe/'+token,json={})
        assert result.status_code==200 and flow.detail(cid)['contact']['do_not_contact'] is True

    def test_locked_recovery_cancels_unsent_backlog_and_preserves_three_acceptances_and_unknown_reservations(self,flow,monkeypatch):
        cid,aid=flow.contact();campaign=flow.campaign([cid]);ids={}
        with DB() as db:
            for step,state in enumerate(('accepted','accepted','accepted','unknown_outcome','submitting','queued','deferred'),1):
                mid=str(uuid4());ids[state]=mid
                db.add(Message(id=mid,campaign_id=campaign,contact_id=cid,address_id=aid,step=step,
                               message_id='<offline.'+mid+'@fixture.example>',state=state,
                               frozen={'offline_fixture':True},accepted_at=now() if state=='accepted' else None,
                               reserved=state!='accepted',attempts=1 if state in ('accepted','unknown_outcome','submitting') else 0,
                               lease_until=now()-timedelta(minutes=5) if state=='submitting' else None,
                               next_attempt=now()+timedelta(hours=2) if state=='deferred' else None))
            db.commit()
        monkeypatch.setattr(settings,'outreach_outbound_delivery_enabled',False)
        service.dispatch([ids['queued']]);service.schedule(ids['deferred'],now()+timedelta(hours=2));service.recover_outreach()
        with DB() as db:
            rows=list(db.scalars(select(Message).where(Message.campaign_id==campaign)))
            assert sum(m.accepted_at is not None for m in rows)==3
            assert db.get(Message,ids['unknown_outcome']).state=='unknown_outcome' and db.get(Message,ids['unknown_outcome']).reserved
            assert db.get(Message,ids['submitting']).state=='unknown_outcome' and db.get(Message,ids['submitting']).reserved
            assert all(db.get(Message,ids[k]).state=='cancelled' and not db.get(Message,ids[k]).reserved for k in ('queued','deferred'))
            assert all(db.get(Message,ids[k]).frozen=={'offline_fixture':True} for k in ('queued','deferred'))
        # A later test-only unlock cannot automatically drain cancelled records.
        monkeypatch.setattr(settings,'outreach_outbound_delivery_enabled',True)
        service.recover_outreach();service.dispatch([ids['queued'],ids['deferred']]);service.deliver_message(ids['queued'])
        assert not flow.queue.calls and not flow.transport_calls
        assert flow.detail(cid)['contact']['sent_count']==3

    def test_worker_rechecks_disconnect_before_provider_handoff(self,flow,monkeypatch):
        cid,_=flow.contact();campaign=flow.campaign([cid]);mid=flow.enqueue(campaign)['queued'][0]
        initial=service.eligibility
        def disable_after_first_check(*args,**kwargs):
            result=initial(*args,**kwargs);monkeypatch.setattr(settings,'outreach_outbound_delivery_enabled',False);return result
        monkeypatch.setattr(service,'eligibility',disable_after_first_check)
        service.deliver_message(mid)
        assert not flow.transport_calls
        with DB() as db:
            message=db.get(Message,mid)
            assert message.state=='cancelled' and not message.reserved and message.accepted_at is None

    def test_final_transport_lock_cancels_known_unsubmitted_message_without_unknown_or_acceptance(self,flow,monkeypatch):
        cid,_=flow.contact();campaign=flow.campaign([cid]);mid=flow.enqueue(campaign)['queued'][0]
        def disabled_at_boundary(frozen,config):
            monkeypatch.setattr(settings,'outreach_outbound_delivery_enabled',False)
            return REAL_SUBMIT(frozen,config)
        monkeypatch.setattr(mail,'submit_message',disabled_at_boundary)
        service.deliver_message(mid)
        with DB() as db:
            message=db.get(Message,mid)
            assert message.state=='cancelled' and not message.reserved and message.accepted_at is None
            assert message.last_error['reason_code']=='outbound_disabled' and message.delivery_status=='not_submitted'
        assert not flow.transport_calls
