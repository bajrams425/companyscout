"""Untrusted notifications need an exact ledger match and explicit review."""
import os
import pytest
from sqlalchemy import select
from app.db import DB, OutreachEvent
from app import outreach as service
from .test_outreach_flow import flow

pytestmark = [pytest.mark.integration, pytest.mark.skipif(os.environ.get('RUN_INTEGRATION') != '1', reason='Isolated infrastructure only')]


def test_matched_untrusted_dsn_requires_review_before_invalid_suppression(flow):
    cid, aid = flow.contact()
    mid = flow.send(flow.campaign([cid]))
    with DB() as db:
        message = db.get(service.Message, mid)
        report = {'event_key': 'OFFLINE-dsn-' + mid, 'kind': 'dsn', 'original_message_ids': [message.message_id],
                  'recipient': service.TEST_TO, 'status': '5.1.1', 'permanent_invalid': True, 'notification_authenticated': False}
        assert service.apply_feedback(db, report) == {'review': True}
        db.commit()
        entry = db.scalar(select(OutreachEvent).where(OutreachEvent.message_id == mid, OutreachEvent.kind == 'ambiguous_feedback'))
        eid = entry.id
    assert not flow.detail(cid)['contact']['do_not_contact']
    assert flow.post('/feedback/' + eid + '/confirm-invalid', {}).status_code == 422
    evidence = {'reference': 'OFFLINE provider notification inspected', 'notes': 'Synthetic exact message and final recipient match reviewed'}
    assert flow.post('/feedback/' + eid + '/confirm-invalid', evidence).json()['sent_count'] == 1
    assert flow.post('/feedback/' + eid + '/confirm-invalid', evidence).status_code == 200
    state = flow.detail(cid)['contact']
    assert state['do_not_contact'] and state['reason_code'] == 'invalid_email' and state['sent_count'] == 1


def test_sender_authentication_failures_pause_sender_without_stopping_recipient(flow):
    from datetime import timedelta
    from app.db import now
    cid, aid = flow.contact()
    response = {'state': 'deferred', 'reason_code': 'sender_failure', 'scope': 'sender', 'smtp_code': 535}
    flow.transport_results = [response, response, response]
    mid = flow.send(flow.campaign([cid]))
    for _ in range(2):
        with DB() as db:
            row = service.sender(db); row.paused = False
            db.get(service.Message, mid).next_attempt = now() - timedelta(seconds=1)
            db.commit()
        service.deliver_message(mid)
    state = flow.detail(cid)['contact']
    assert state['sent_count'] == 0 and not state['do_not_contact'] and state['reason_code'] != 'invalid_email'
    with DB() as db:
        assert service.sender(db).paused and db.get(service.Message, mid).reserved


def test_retry_after_backoff_is_respected_for_same_unaccepted_logical_message(flow):
    from app.db import now
    cid, aid = flow.contact()
    flow.transport_results = [{'state': 'deferred', 'reason_code': 'temporary_failure', 'scope': 'recipient', 'retry_after': '3600'}]
    before = now()
    mid = flow.send(flow.campaign([cid]))
    with DB() as db:
        message = db.get(service.Message, mid)
        assert (message.next_attempt - before).total_seconds() >= 3600
        assert message.accepted_at is None and message.reserved
