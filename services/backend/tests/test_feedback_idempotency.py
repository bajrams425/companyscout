"""Synthetic reply attribution/history tests in explicitly isolated services."""
import copy
import hashlib
import json
import os
from uuid import uuid4

import pytest
from sqlalchemy import delete, select

from app import mail_transport as mail, outreach as service
from app.db import (DB, Company, OutreachAddress as Address, OutreachContact as Contact,
                    OutreachEvent as Event, OutreachMessage as Message,
                    OutreachSender as Sender)
from .test_outreach_flow import flow


pytestmark = [pytest.mark.integration, pytest.mark.skipif(
    os.environ.get('RUN_INTEGRATION') != '1', reason='Explicit isolated infrastructure is required')]


def historical_key(notification, source):
    # This is the persisted pre-fix format, used to test backwards compatibility.
    return 'feedback:' + hashlib.sha256((source + ':' + notification['event_key']).encode()).hexdigest()


@pytest.fixture
def replies(flow):
    made = []
    def create(mid, sender=service.TEST_TO, original_id=None):
        with DB() as db:
            original_id = original_id or db.get(Message, mid).message_id
        notification_id = '<offline-reply-' + uuid4().hex + '@example.invalid>'
        raw = ('Message-ID: ' + notification_id + '\r\nFrom: ' + sender + '\r\nTo: ' + service.TEST_FROM +
               '\r\nIn-Reply-To: ' + original_id + '\r\nReferences: ' + original_id +
               '\r\n\r\nOFFLINE private fixture body must not be retained').encode()
        notification = mail.parse_feedback(raw, uid='fixture-' + uuid4().hex, uidvalidity='OFFLINE-folder')[0]
        made.append(notification)
        return notification
    yield create
    # Unmatched notifications intentionally have no contact FK. Remove only
    # this fixture's exact notification keys; never sweep unrelated event rows.
    with DB() as db:
        keys = [historical_key(item, source) for item in made for source in ('configured_feedback', 'configured_mailbox')]
        if keys:
            db.execute(delete(Event).where(Event.event_key.in_(keys)))
            db.commit()


@pytest.mark.parametrize('first_source', ['configured_feedback', 'configured_mailbox'])
def test_reply_processed_once_across_manual_and_worker_paths_with_single_correlated_event(flow, replies, first_source):
    cid, _ = flow.contact(); campaign = flow.campaign([cid]); accepted = flow.send(campaign)
    pending = flow.enqueue(campaign)['queued'][0]
    notification = replies(accepted)
    with DB() as db:
        assert service.apply_feedback(db, notification, source=first_source) == {'ok': True}; db.commit()
        first_rows = list(db.scalars(select(Event).where(Event.contact_id == cid)))
        reply_rows = [row for row in first_rows if row.kind == 'human_reply']
        assert len(reply_rows) == 1 and reply_rows[0].message_id == accepted
        assert reply_rows[0].data['cancelled_pending'] == 1
        assert reply_rows[0].data['matched_application_message_id'] == db.get(Message, accepted).message_id
        assert reply_rows[0].data['notification_message_id'] == notification['notification_message_id']
        assert reply_rows[0].event_key == historical_key(notification, 'configured_feedback')
        assert 'OFFLINE private fixture body' not in str(reply_rows[0].data)
        assert db.get(Message, pending).state == 'cancelled' and not db.get(Message, pending).reserved
        original_ids = {row.id for row in first_rows}
        for source in ('configured_feedback', 'configured_mailbox', first_source):
            assert service.apply_feedback(db, notification, source=source) == {'duplicate': True}; db.commit()
        assert {row.id for row in db.scalars(select(Event).where(Event.contact_id == cid))} == original_ids
        state = service.budget(db, db.get(Contact, cid))
        assert state['sent_count'] == 1 and state['reserved'] == 0
        assert db.get(Contact, cid).reason_code == 'human_reply'


@pytest.mark.parametrize('legacy_source', ['configured_feedback', 'configured_mailbox'])
def test_already_processed_historical_key_prevents_reemitting_or_rewriting_old_history(flow, replies, legacy_source):
    cid, _ = flow.contact(); mid = flow.send(flow.campaign([cid])); notification = replies(mid)
    with DB() as db:
        # Preserve the two-row history produced by the old implementation.
        service.stop_contact(db, db.get(Contact, cid), 'human_reply', 'OFFLINE historical reply stop')
        service.event(db, 'human_reply', cid, mid, {'legacy_correlated_reply': True}, key=historical_key(notification, legacy_source))
        db.commit()
        before = {row.id: copy.deepcopy(row.data) for row in db.scalars(select(Event).where(Event.contact_id == cid))}
        for source in ('configured_mailbox', 'configured_feedback'):
            assert service.apply_feedback(db, notification, source=source) == {'duplicate': True}; db.commit()
        after = {row.id: row.data for row in db.scalars(select(Event).where(Event.contact_id == cid))}
        assert after == before
        assert sum(row.kind == 'human_reply' for row in db.scalars(select(Event).where(Event.contact_id == cid))) == 2
        assert service.budget(db, db.get(Contact, cid))['sent_count'] == 1


def test_reply_at_count_three_preserves_unsubscribe_timestamp_acceptance_and_paused_sender(flow, replies):
    cid, aid = flow.contact(); campaign = flow.campaign([cid])
    mids = [flow.send(campaign) for _ in range(3)]
    notification = replies(mids[1])
    with DB() as db:
        token = service.unsubscribe_token(db.get(Contact, cid), db.get(Address, aid))
        service.unsubscribe(db, token)
        db.get(Sender, flow.sender_id).paused = True; db.commit()
        stopped_at = db.get(Contact, cid).stopped_at
        accepted_before = {mid: db.get(Message, mid).accepted_at for mid in mids}
        frozen_before = {mid: copy.deepcopy(db.get(Message, mid).frozen) for mid in mids}
        proof_before = {row.id: copy.deepcopy(row.data) for row in db.scalars(select(Event).where(Event.contact_id == cid, Event.kind == 'accepted'))}
        assert service.apply_feedback(db, notification, source='configured_feedback') == {'ok': True}; db.commit()
        assert service.apply_feedback(db, notification, source='configured_mailbox') == {'duplicate': True}; db.commit()
        contact = db.get(Contact, cid); state = service.budget(db, contact)
        assert state['sent_count'] == 3 and state['reserved'] == 0
        assert contact.do_not_contact and contact.reason_code == 'unsubscribed' and contact.stopped_at == stopped_at
        assert db.get(Sender, flow.sender_id).paused
        assert {mid: db.get(Message, mid).accepted_at for mid in mids} == accepted_before
        assert {mid: db.get(Message, mid).frozen for mid in mids} == frozen_before
        assert {row.id: row.data for row in db.scalars(select(Event).where(Event.contact_id == cid, Event.kind == 'accepted'))} == proof_before
        rows = list(db.scalars(select(Event).where(Event.contact_id == cid, Event.kind == 'human_reply')))
        assert len(rows) == 1 and rows[0].message_id == mids[1] and rows[0].data['cancelled_pending'] == 0


@pytest.mark.parametrize('mismatch', ['sender', 'message_id'])
def test_reply_requires_exact_message_and_recipient_and_does_not_stop_another_person(flow, replies, mismatch):
    cid, _ = flow.contact(); mid = flow.send(flow.campaign([cid]))
    other_cid, _ = flow.contact(email='unrelated@example.invalid', authorized=False)
    notification = replies(mid, sender='unrelated@example.invalid' if mismatch == 'sender' else service.TEST_TO,
                           original_id='<unrelated-message@example.invalid>' if mismatch == 'message_id' else None)
    with DB() as db:
        assert service.apply_feedback(db, notification) == {'review': True}; db.commit()
        assert not db.get(Contact, cid).do_not_contact and not db.get(Contact, other_cid).do_not_contact
        assert service.budget(db, db.get(Contact, cid))['sent_count'] == 1
        assert not list(db.scalars(select(Event).where(Event.contact_id.in_([cid, other_cid]), Event.kind == 'human_reply')))


def test_late_reply_to_removed_address_requires_review_without_aborting_or_restoring_private_data(flow, replies):
    with DB() as db:
        company=Company(identity_key=hashlib.sha256(('OFFLINE privacy '+uuid4().hex).encode()).hexdigest(),data={'legal_name':'OFFLINE Privacy GmbH'})
        db.add(company);db.commit();company_id=company.id
    flow.company_ids.append(company_id)
    cid,aid=flow.contact(company_id=company_id);mid=flow.send(flow.campaign([cid]))
    notification=replies(mid)
    unrelated=replies(mid,original_id='<unmatched-offline@example.invalid>')
    with DB() as db:
        service.suppress_operational(db,company_id)
        db.get(Company,company_id).suppressed=True;db.commit()
        accepted_at=db.get(Message,mid).accepted_at
        assert db.get(Address,aid).email=='' and db.get(Contact,cid).data=={'suppressed':True}
        frozen=copy.deepcopy(db.get(Message,mid).frozen)
        # The real poller applies a batch in one transaction. A removed first
        # recipient must not raise and prevent the following item being handled.
        results=[service.apply_feedback(db,item) for item in (notification,unrelated)]
        assert results==[{'review':True},{'review':True}];db.commit()
        assert service.apply_feedback(db,notification,source='configured_mailbox')=={'duplicate':True};db.commit()
        assert db.get(Message,mid).accepted_at==accepted_at and db.get(Message,mid).frozen==frozen
        assert service.budget(db,db.get(Contact,cid))['sent_count']==1
        assert db.get(Contact,cid).reason_code=='suppressed' and db.get(Address,aid).email==''
        assert db.get(Contact,cid).data=={'suppressed':True}
        rows=list(db.scalars(select(Event).where(Event.contact_id==cid)))
        assert any(row.kind=='ambiguous_feedback' and 'not restored' in row.data.get('reason','') for row in rows)
        assert not any(row.kind=='human_reply' for row in rows)
        assert service.TEST_TO not in json.dumps([row.data for row in rows])
