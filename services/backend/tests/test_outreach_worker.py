"""Real RQ subprocess -> durable outbox -> authenticated loopback TLS SMTP.

Requires isolated PostgreSQL/Valkey. The only SMTP endpoint is the test's
127.0.0.1 sink with a generated certificate and encrypted synthetic password.
"""
import hashlib
import os
from pathlib import Path
import subprocess
from uuid import uuid4

import pytest
from rq import Queue
from rq.serializers import JSONSerializer
from sqlalchemy import delete, select

from app import mail_transport as mail, outreach as service
from app.config import settings
from app.db import (DB, OutreachContact as Contact, OutreachAddress as Address,
                    OutreachCampaign as Campaign, OutreachMessage as Message,
                    OutreachEvent as Event, OutreachSender as Sender)
from app.jobs import queue as research_queue
from .test_mail_transport import encrypted, tls_certificate, smtp_sink


pytestmark = [pytest.mark.integration, pytest.mark.skipif(
    os.environ.get('RUN_INTEGRATION') != '1', reason='Explicit isolated infrastructure is required')]


def deliver_from_isolated_worker(message_id, sender_id, secret_directory):
    """RQ-importable fixture wrapper; the production delivery function is real."""
    if os.environ.get('RUN_INTEGRATION') != '1' or sender_id == 'installation':
        raise RuntimeError('This wrapper is restricted to isolated test fixtures.')
    service.SENDER_ID = sender_id
    settings.outreach_secrets_dir = Path(secret_directory)
    settings.outreach_enable_prospects = False
    settings.outreach_outbound_delivery_enabled = True
    settings.outreach_automatic_delivery_enabled = True
    settings.outreach_mailbox_access_enabled = True
    service.deliver_message(message_id)
    with DB() as db:
        message = db.get(Message, message_id)
        return {'state': message.state, 'reserved': message.reserved,
                'accepted': message.accepted_at is not None, 'attempts': message.attempts}


@pytest.fixture
def real_worker_case(monkeypatch, tmp_path, smtp_sink):
    # Only the authenticated local TLS sink is reachable in this fixture. The
    # test-only RQ wrapper above opts in independently inside its subprocess.
    monkeypatch.setattr(settings, 'outreach_outbound_delivery_enabled', True)
    monkeypatch.setattr(settings, 'outreach_automatic_delivery_enabled', True)
    monkeypatch.setattr(settings, 'outreach_mailbox_access_enabled', True)
    cases = []
    def prepare(*, disconnect=False):
        smtp_config, captured = smtp_sink(disconnect=disconnect)
        directory = tmp_path / ('worker-secrets-' + uuid4().hex)
        directory.mkdir(mode=0o700)
        key = directory / 'encryption.key'
        key.write_bytes(Path(smtp_config['key_file']).read_bytes()); key.chmod(0o600)
        mail.store_secret({'password': 'OFFLINE secret password'}, directory / 'smtp.enc', key)
        sender_id = str(uuid4())
        monkeypatch.setattr(service, 'SENDER_ID', sender_id)
        monkeypatch.setattr(settings, 'outreach_secrets_dir', directory)
        monkeypatch.setattr(settings, 'outreach_enable_prospects', False)
        config = {k: value for k, value in smtp_config.items()
                  if k != 'key_file' and not k.endswith('_credential_file')}
        config.update(from_email=mail.TEST_FROM, followup_days=7, daily_limit=200,
                      unsubscribe_base_url=settings.app_origin)
        with DB() as db:
            sender = Sender(id=sender_id, config=config, paused=True, emergency_stop=False, data={'mailbox_disconnected': False})
            db.add(sender); db.flush()
            # A genuine TLS/authentication test, without MAIL/RCPT/DATA.
            connected = mail.test_connection(service.transport_config(sender))
            assert connected['connected'] and not connected['submission_tested']
            sender.data = {'connection_verified': True, 'feedback_connected': False, 'mailbox_disconnected': False}; sender.paused = False
            contact = Contact(identity_key=hashlib.sha256(('OFFLINE-real-worker:' + sender_id).encode()).hexdigest(),
                              data={'name': 'OFFLINE authorised self-test', 'authorized_self_test': True})
            db.add(contact); db.flush()
            service.add_address(db, contact, mail.TEST_TO, 'user_provided',
                                evidence={'reference': 'OFFLINE explicit test input; no published-source claim'})
            campaign = Campaign(name='OFFLINE-real-worker-' + sender_id, test_only=True,
                                contact_ids=[contact.id], templates=[{'subject': 'OFFLINE requested worker test',
                                'text': 'Synthetic application queue test; sink delivery only.'}], data={})
            db.add(campaign); db.flush()
            preview = service.render_preview(db, campaign)
            assert preview['items'][0]['eligible'], preview['items'][0]['reasons']
            queued = service.enqueue_reviewed(db, campaign, preview['review_token'])
            assert len(queued['queued']) == 1 and not queued['blocked']
            db.commit()
            row = {'sender_id': sender_id, 'contact_id': contact.id, 'campaign_id': campaign.id,
                   'message_id': queued['queued'][0], 'secret_directory': str(directory), 'captured': captured}
        q = Queue('offline-outreach-worker-' + uuid4().hex,
                  connection=research_queue().connection, serializer=JSONSerializer)
        row.update(queue=q, jobs=[]); cases.append(row)
        return row
    yield prepare
    for case in cases:
        for job in case['jobs']:
            job.delete()
        case['queue'].delete(delete_jobs=True)
        with DB() as db:
            db.execute(delete(Event).where(Event.contact_id == case['contact_id']))
            db.execute(delete(Message).where(Message.contact_id == case['contact_id']))
            db.execute(delete(Campaign).where(Campaign.id == case['campaign_id']))
            db.execute(delete(Address).where(Address.contact_id == case['contact_id']))
            db.execute(delete(Contact).where(Contact.id == case['contact_id']))
            db.execute(delete(Sender).where(Sender.id == case['sender_id']))
            db.commit()


def run_real_worker(case):
    job = case['queue'].enqueue('tests.test_outreach_worker.deliver_from_isolated_worker',
                               case['message_id'], case['sender_id'], case['secret_directory'],
                               job_timeout=60, result_ttl=300)
    case['jobs'].append(job)
    process = subprocess.run(['rq', 'worker', case['queue'].name, '--burst',
                              '--url', settings.valkey_url, '--serializer', 'json', '--logging_level', 'WARNING'],
                             capture_output=True, timeout=90)
    job.refresh()
    assert process.returncode == 0 and job.is_finished, (process.stderr.decode(errors='replace')[-2000:], job.exc_info)
    return job.return_value()


def test_real_rq_worker_submits_tls_once_and_duplicate_job_does_not_resend(real_worker_case):
    case = real_worker_case()
    first = run_real_worker(case)
    assert first == {'state': 'accepted', 'reserved': False, 'accepted': True, 'attempts': 1}
    assert len(case['captured']['messages']) == 1 and case['captured']['commands'].count('RCPT') == 1
    duplicate = run_real_worker(case)
    assert duplicate == first and len(case['captured']['messages']) == 1
    with DB() as db:
        contact = db.get(Contact, case['contact_id'])
        state = service.budget(db, contact)
        message = db.get(Message, case['message_id'])
        assert state['sent_count'] == 1 and state['reserved'] == 0 and message.delivery_status == 'unknown'
        assert message.last_error['submission_evidence']['stage'] == 'final_DATA_response'
        assert len(list(db.scalars(select(Event).where(Event.contact_id == contact.id, Event.kind == 'accepted')))) == 1


def test_real_rq_worker_holds_unknown_data_outcome_and_duplicate_job_does_not_retry(real_worker_case):
    case = real_worker_case(disconnect=True)
    first = run_real_worker(case)
    assert first == {'state': 'unknown_outcome', 'reserved': True, 'accepted': False, 'attempts': 1}
    assert len(case['captured']['messages']) == 1
    assert run_real_worker(case) == first and len(case['captured']['messages']) == 1
    with DB() as db:
        contact = db.get(Contact, case['contact_id']); state = service.budget(db, contact)
        assert state['sent_count'] == 0 and state['reserved'] == 1
        blocked = service.eligibility(db, contact, test_only=True)
        assert not blocked['eligible'] and any('reserved' in reason or 'reconciliation' in reason for reason in blocked['reasons'])
