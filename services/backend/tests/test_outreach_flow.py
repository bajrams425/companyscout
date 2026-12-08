"""Outbox/API regressions requiring the explicitly isolated integration database.

The real frozen-envelope validator runs before an offline transport acknowledges
fixtures. No test connects to a sender, mailbox, company site or recipient.
"""
import copy
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import timedelta
import hashlib
import json
import os
import threading
from types import SimpleNamespace
from urllib.parse import urlsplit
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, or_, select

from app import jobs, main, mail_transport as mail, outreach as service
from app.auth import hasher
from app.config import settings
from app.db import (DB, Company, Run, Snapshot, Session, Suppression, User, now,
                    OutreachContact as Contact, OutreachAddress as Address,
                    OutreachCampaign as Campaign, OutreachMessage as Message,
                    OutreachEvent as Event, OutreachSender as Sender,OutreachBlacklist as Blacklist)
from app.privacy import suppress_contact


pytestmark = [pytest.mark.integration, pytest.mark.skipif(
    os.environ.get('RUN_INTEGRATION') != '1', reason='Explicit isolated infrastructure is required')]
PASSWORD = 'OFFLINE integration password 2026'


class OfflineQueue:
    def __init__(self):
        self.connection = self
        self.calls = []
        self.rates = {}

    def incr(self, key):
        self.rates[key] = self.rates.get(key, 0) + 1
        return self.rates[key]

    def expire(self, *args):
        return True

    def delete(self, key):
        self.rates.pop(key, None)
        return True

    def enqueue(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        return SimpleNamespace(id=str(uuid4()))

    def enqueue_at(self, when, *args, **kwargs):
        return self.enqueue(when, *args, **kwargs)


@dataclass
class Flow:
    client: TestClient
    csrf: str
    admin_id: str
    regular_username: str
    prefix: str
    sender_id: str
    queue: OfflineQueue
    contact_ids: list = field(default_factory=list)
    company_ids: list = field(default_factory=list)
    run_ids: list = field(default_factory=list)
    transport_calls: list = field(default_factory=list)
    transport_results: list = field(default_factory=list)
    transport_action: object = None

    def post(self, path, data=None):
        return self.client.post('/api/outreach' + path, json=data or {}, headers={'x-csrf-token': self.csrf})

    def contact(self, *, email=None, origin='user_provided', authorized=True, company_id=None, person=None):
        with DB() as db:
            service.lock(db)
            identity = self.prefix + '-' + str(uuid4())
            facts = {'name': 'OFFLINE Person', 'authorized_self_test': authorized,
                     'permission': {'basis': 'unknown'}, 'person': copy.deepcopy(person)}
            if person:
                facts.update(name=person['name'], position=person.get('title'))
            row = Contact(identity_key=hashlib.sha256(identity.encode()).hexdigest(), company_id=company_id,
                          person_id=(person or {}).get('person_id') or str(uuid4()), data=facts)
            db.add(row); db.flush()
            address = service.add_address(db, row, email or service.TEST_TO, origin=origin)
            db.commit()
            self.contact_ids.append(row.id)
            return row.id, address.id

    def campaign(self, contact_ids, *, test_only=True, templates=None):
        templates = templates or [{'subject': 'OFFLINE integration ' + str(n), 'text': 'Synthetic requested test step ' + str(n)} for n in (1, 2, 3)]
        response = self.post('/campaigns', {'name': self.prefix + '-' + str(uuid4()), 'contact_ids': contact_ids,
                                            'test_only': test_only, 'templates': templates})
        assert response.status_code == 200, response.text
        return response.json()['id']

    def preview(self, campaign_id):
        response = self.post('/campaigns/' + campaign_id + '/preview')
        assert response.status_code == 200, response.text
        return response.json()

    def enqueue(self, campaign_id, preview=None):
        preview = preview or self.preview(campaign_id)
        response = self.post('/campaigns/' + campaign_id + '/enqueue', {'review_token': preview['review_token']})
        assert response.status_code == 200, response.text
        return response.json()

    def send(self, campaign_id):
        result = self.enqueue(campaign_id)
        assert len(result['queued']) == 1, result
        message_id = result['queued'][0]
        service.deliver_message(message_id)
        return message_id

    def detail(self, contact_id):
        response = self.client.get('/api/outreach/contacts/' + contact_id)
        assert response.status_code == 200, response.text
        return response.json()


@pytest.fixture
def flow(monkeypatch):
    prefix = 'OFFLINE-outreach-' + uuid4().hex
    sender_id = str(uuid4())
    admin_username = prefix + '-admin'; regular_username = prefix + '-reader'
    monkeypatch.setattr(service, 'SENDER_ID', sender_id)
    monkeypatch.setattr(settings, 'outreach_admin_users', admin_username)
    monkeypatch.setattr(settings, 'outreach_enable_prospects', False)
    # The flow replaces provider submission with a controlled offline result;
    # enabling it here must not change the default in disconnect-lock tests.
    monkeypatch.setattr(settings, 'outreach_outbound_delivery_enabled', True)
    monkeypatch.setattr(settings, 'outreach_automatic_delivery_enabled', True)
    monkeypatch.setattr(settings, 'outreach_mailbox_access_enabled', True)
    monkeypatch.setattr(service, 'secret_status', lambda sender: True)
    q = OfflineQueue()
    monkeypatch.setattr(main, 'queue', lambda: q)
    monkeypatch.setattr(jobs, 'queue', lambda: q)
    with DB() as db:
        admin = User(username=admin_username, password_hash=hasher.hash(PASSWORD))
        regular = User(username=regular_username, password_hash=hasher.hash(PASSWORD))
        db.add_all([admin, regular]); db.flush()
        row = Sender(id=sender_id, paused=False, emergency_stop=False,
                     config={'from_email': service.TEST_FROM, 'transport': 'smtp', 'smtp_security': 'tls',
                             'followup_days': 7, 'daily_limit': 200, 'unsubscribe_base_url': settings.app_origin},
                     data={'connection_verified': True, 'feedback_connected': False, 'mailbox_disconnected': False})
        db.add(row); db.commit(); admin_id = admin.id; regular_id = regular.id
    with TestClient(main.app, base_url=settings.app_origin) as client:
        login = client.post('/api/auth/login', json={'username': admin_username, 'password': PASSWORD})
        assert login.status_code == 200, login.text
        state = Flow(client, login.json()['csrf'], admin_id, regular_username, prefix, sender_id, q)

        def submit(frozen, config):
            mail._validate_frozen(frozen, config)
            state.transport_calls.append(copy.deepcopy(frozen))
            if state.transport_action:
                return state.transport_action(frozen, config)
            if state.transport_results:
                result = state.transport_results.pop(0)
                if isinstance(result, Exception):
                    raise result
                return result
            return {'state': 'accepted', 'smtp_code': 250, 'reason_code': 'accepted',
                    'provider_id': 'OFFLINE-' + str(uuid4()), 'diagnostic': 'Offline full-message acceptance'}

        monkeypatch.setattr(mail, 'submit_message', submit)
        monkeypatch.setattr(mail, 'test_connection', lambda config: {'connected': True, 'submission_tested': False})
        yield state
    with DB() as db:
        owned = set(state.contact_ids)
        if state.company_ids:
            owned.update(db.scalars(select(Contact.id).where(Contact.company_id.in_(state.company_ids))))
        campaigns = list(db.scalars(select(Campaign.id).where(Campaign.name.like(prefix + '%'))))
        messages = list(db.scalars(select(Message.id).where(or_(Message.contact_id.in_(owned), Message.campaign_id.in_(campaigns)))))
        db.execute(delete(Blacklist).where(or_(Blacklist.contact_id.in_(owned),Blacklist.company_id.in_(state.company_ids),Blacklist.created_by.in_([admin_id,regular_id]),Blacklist.removed_by.in_([admin_id,regular_id]))))
        db.execute(delete(Event).where(or_(Event.contact_id.in_(owned), Event.message_id.in_(messages), Event.data['actor'].as_string().in_([admin_id, regular_id]))))
        db.execute(delete(Message).where(Message.id.in_(messages)))
        db.execute(delete(Campaign).where(Campaign.id.in_(campaigns)))
        db.execute(delete(Address).where(Address.contact_id.in_(owned)))
        db.execute(delete(Contact).where(Contact.id.in_(owned)))
        db.execute(delete(Snapshot).where(Snapshot.run_id.in_(state.run_ids)))
        db.execute(delete(Run).where(Run.id.in_(state.run_ids)))
        db.execute(delete(Company).where(Company.id.in_(state.company_ids)))
        db.execute(delete(Suppression).where(Suppression.actor_id.in_([admin_id, regular_id])))
        db.execute(delete(Session).where(Session.user_id.in_([admin_id, regular_id])))
        db.execute(delete(User).where(User.id.in_([admin_id, regular_id])))
        db.execute(delete(Sender).where(Sender.id == sender_id))
        db.commit()


def test_real_auth_admin_csrf_and_header_injection_controls(flow):
    with TestClient(main.app, base_url=settings.app_origin) as anonymous:
        assert anonymous.get('/api/outreach/contacts').status_code == 401
        assert anonymous.post('/api/outreach/campaigns', json={}).status_code == 401
    with TestClient(main.app, base_url=settings.app_origin) as reader:
        login = reader.post('/api/auth/login', json={'username': flow.regular_username, 'password': PASSWORD})
        assert login.status_code == 200
        assert reader.get('/api/outreach/contacts').status_code == 200
        assert reader.get('/api/outreach/sender').status_code == 403
        assert reader.post('/api/outreach/sender/pause', json={}, headers={'x-csrf-token': login.json()['csrf']}).status_code == 403
    assert flow.client.post('/api/outreach/sender/pause', json={}).status_code == 403
    bad = flow.post('/campaigns', {'name': flow.prefix, 'contact_ids': [], 'templates': [{'subject': 'Hello\r\nBcc: other@example.org', 'text': 'OFFLINE'}]})
    assert bad.status_code == 422
    assert not flow.transport_calls


def test_preview_queue_repeat_delivery_and_fourth_send_are_durable(flow):
    contact_id, _ = flow.contact()
    campaign_id = flow.campaign([contact_id])
    preview = flow.preview(campaign_id)
    assert preview['items'][0]['eligible'] and flow.detail(contact_id)['contact']['sent_count'] == 0
    first = flow.enqueue(campaign_id, preview)
    assert flow.enqueue(campaign_id, preview)['queued'] == first['queued']
    assert flow.detail(contact_id)['contact']['sent_count'] == 0
    for expected in (1, 2, 3):
        mid = first['queued'][0] if expected == 1 else flow.enqueue(campaign_id)['queued'][0]
        service.deliver_message(mid); service.deliver_message(mid)
        assert flow.detail(contact_id)['contact']['sent_count'] == expected
    assert len(flow.transport_calls) == 3
    assert flow.detail(contact_id)['contact']['delivery_status'] == 'unknown'
    fourth = flow.enqueue(campaign_id)
    assert fourth['queued'] == [] and 'Maximum 3 emails reached' in fourth['blocked'][0]['reasons']
    assert len(flow.transport_calls) == 3
    with DB() as db:
        assert len(list(db.scalars(select(Message).where(Message.contact_id == contact_id, Message.accepted_at != None)))) == 3


def test_concurrent_workers_submit_one_logical_message_once(flow):
    contact_id, _ = flow.contact(); campaign_id = flow.campaign([contact_id])
    mid = flow.enqueue(campaign_id)['queued'][0]
    entered = threading.Event(); release = threading.Event()

    def slow_accept(frozen, config):
        entered.set()
        assert release.wait(10)
        return {'state': 'accepted', 'smtp_code': 250, 'reason_code': 'accepted'}

    flow.transport_action = slow_accept
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(service.deliver_message, mid)
        assert entered.wait(10)
        second = pool.submit(service.deliver_message, mid)
        second.result(timeout=10); release.set(); first.result(timeout=10)
    assert len(flow.transport_calls) == 1 and flow.detail(contact_id)['contact']['sent_count'] == 1


def test_concurrent_campaign_enqueues_reserve_only_one_contact_budget(flow):
    contact_id, _ = flow.contact()
    campaigns = [flow.campaign([contact_id]) for _ in range(2)]
    previews = [flow.preview(cid) for cid in campaigns]
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda pair: flow.enqueue(*pair), zip(campaigns, previews)))
    assert sum(len(r['queued']) for r in results) == 1
    assert flow.detail(contact_id)['contact']['eligibility']['reserved_count'] == 1
    assert not flow.transport_calls


def test_unknown_submission_retains_reservation_without_automatic_retry(flow):
    contact_id, _ = flow.contact(); campaign_id = flow.campaign([contact_id])
    flow.transport_results = [ConnectionError('OFFLINE connection lost after complete submission')]
    mid = flow.send(campaign_id)
    service.deliver_message(mid); service.recover_outreach()
    detail = flow.detail(contact_id)['contact']
    assert detail['sent_count'] == 0 and detail['eligibility']['reserved_count'] == 1
    assert len(flow.transport_calls) == 1
    assert flow.enqueue(flow.campaign([contact_id]))['queued'] == []
    with DB() as db:
        message = db.get(Message, mid)
        assert message.state == 'unknown_outcome' and message.reserved is True
    reconciled = flow.post('/messages/' + mid + '/reconcile', {'outcome': 'accepted', 'reference': 'OFFLINE provider submission record', 'notes': 'OFFLINE acceptance confirmed in fixture provider record'})
    assert reconciled.status_code == 200, reconciled.text
    assert flow.detail(contact_id)['contact']['sent_count'] == 1
    assert flow.post('/messages/' + mid + '/reconcile', {'outcome': 'accepted', 'reference': 'same OFFLINE record', 'notes': 'Repeated fixture acknowledgement'}).status_code == 422
    assert len(flow.transport_calls) == 1


def test_immediate_invalid_recipient_adds_zero_and_stops_the_sequence(flow):
    contact_id, _ = flow.contact(); campaign_id = flow.campaign([contact_id])
    flow.transport_results = [{'state': 'rejected', 'reason_code': 'invalid_email', 'scope': 'recipient', 'smtp_code': 550, 'enhanced_code': '5.1.1'}]
    flow.send(campaign_id)
    contact = flow.detail(contact_id)['contact']
    assert contact['sent_count'] == 0 and contact['do_not_contact'] is True
    assert contact['reason_code'] == 'invalid_email' and contact['reason'] == 'Email does not work'
    assert flow.enqueue(flow.campaign([contact_id]))['queued'] == []


def test_temporary_failures_retry_same_message_with_backoff_then_pause_review(flow):
    contact_id, _ = flow.contact(); campaign_id = flow.campaign([contact_id])
    temporary = {'state': 'deferred', 'reason_code': 'temporary_failure', 'scope': 'recipient', 'smtp_code': 452, 'enhanced_code': '4.2.2'}
    flow.transport_results = [temporary, temporary, temporary]
    mid = flow.send(campaign_id)
    with DB() as db:
        message = db.get(Message, mid)
        assert message.next_attempt > now() and message.reserved and message.attempts == 1
    service.deliver_message(mid)
    assert len(flow.transport_calls) == 1
    for _ in range(2):
        with DB() as db:
            db.get(Message, mid).next_attempt = now() - timedelta(seconds=1); db.commit()
        service.deliver_message(mid)
    assert len(flow.transport_calls) == 3
    assert len({m['message_id'] for m in flow.transport_calls}) == 1
    contact = flow.detail(contact_id)['contact']
    assert contact['sent_count'] == 0 and contact['reason_code'] == 'retry_exhausted'


def test_sender_policy_failure_pauses_sender_without_marking_recipient_invalid(flow):
    contact_id, _ = flow.contact(); campaign_id = flow.campaign([contact_id])
    flow.transport_results = [{'state': 'rejected', 'reason_code': 'sender_policy', 'scope': 'sender', 'smtp_code': 550, 'enhanced_code': '5.7.1'}]
    flow.send(campaign_id)
    assert not flow.detail(contact_id)['contact']['do_not_contact']
    with DB() as db:
        assert db.get(Sender, flow.sender_id).paused is True


def test_matched_later_bounce_is_idempotent_and_forged_or_mismatched_events_require_review(flow):
    contact_id, _ = flow.contact(); mid = flow.send(flow.campaign([contact_id]))
    with DB() as db:
        message_id = db.get(Message, mid).message_id
    event = {'kind': 'hard_bounce', 'event_id': str(uuid4()), 'message_id': message_id,
             'recipient': service.TEST_TO, 'enhanced_code': '5.1.1', 'smtp_code': 550,
             'notification_authenticated': False}
    with DB() as db:
        assert service.apply_feedback(db, event)['review'] is True; db.commit()
    assert not flow.detail(contact_id)['contact']['do_not_contact']
    with DB() as db:
        assert service.apply_feedback(db, {**event, 'event_id': str(uuid4()), 'recipient': 'unrelated@example.org', 'notification_authenticated': True})['review'] is True
        assert service.apply_feedback(db, {**event, 'event_id': str(uuid4()), 'enhanced_code': '5.7.1', 'notification_authenticated': True})['ok'] is True
        db.commit()
    assert not flow.detail(contact_id)['contact']['do_not_contact']
    genuine = {**event, 'event_id': str(uuid4()), 'notification_authenticated': True}
    with DB() as db:
        assert service.apply_feedback(db, genuine)['ok'] is True; db.commit()
        assert service.apply_feedback(db, genuine)['duplicate'] is True; db.commit()
    contact = flow.detail(contact_id)['contact']
    assert contact['sent_count'] == 1 and contact['do_not_contact'] is True and contact['delivery_status'] == 'bounced'


def test_unsubscribe_get_post_below_cap_is_public_idempotent_and_cancels_pending(flow):
    contact_id, address_id = flow.contact(); campaign_id = flow.campaign([contact_id])
    queued = flow.enqueue(campaign_id)['queued'][0]
    with DB() as db:
        token = service.unsubscribe_token(db.get(Contact, contact_id), db.get(Address, address_id))
    assert service.TEST_TO not in token
    with TestClient(main.app, base_url=settings.app_origin) as anonymous:
        response = anonymous.get('/api/outreach/unsubscribe/' + token)
        assert response.status_code == 200 and response.json()['question'] == 'Stop receiving offers from us?'
        assert service.TEST_TO not in response.text
        assert not flow.detail(contact_id)['contact']['do_not_contact']
        for _ in range(2):
            assert anonymous.post('/api/outreach/unsubscribe/' + token, headers={'origin': 'https://mail-client.example'}).status_code == 200
        assert anonymous.get('/api/outreach/unsubscribe/' + token + 'tampered').status_code == 422
    service.deliver_message(queued)
    detail = flow.detail(contact_id)['contact']
    assert detail['sent_count'] == 0 and detail['do_not_contact'] and detail['reason_code'] == 'unsubscribed'
    assert not flow.transport_calls
    with DB() as db:
        assert db.get(Message, queued).state == 'cancelled'
        assert len(list(db.scalars(select(Event).where(Event.contact_id == contact_id, Event.kind == 'unsubscribed')))) == 1
    assert flow.enqueue(flow.campaign([contact_id]))['queued'] == []


def test_shared_address_new_campaign_sender_changes_and_alternate_addresses_preserve_cap(flow):
    contact_id, _ = flow.contact()
    flow.send(flow.campaign([contact_id])); flow.send(flow.campaign([contact_id]))
    duplicate_id, _ = flow.contact()
    assert flow.detail(duplicate_id)['contact']['sent_count'] == 2
    with DB() as db:
        service.add_address(db, db.get(Contact, duplicate_id), 'alternate@fixture.example', 'generated_pattern')
        sender = db.get(Sender, flow.sender_id); sender.config = {**sender.config, 'username': 'OFFLINE changed sender identity'}; db.commit()
    flow.send(flow.campaign([duplicate_id]))
    assert flow.detail(contact_id)['contact']['sent_count'] == 3
    assert flow.enqueue(flow.campaign([contact_id]))['queued'] == []
    assert len(flow.transport_calls) == 3


def test_prior_history_import_is_a_monotonic_floor_with_provenance(flow):
    contact_id, _ = flow.contact()
    for count in (2, 1, 2):
        response = flow.post('/contacts/' + contact_id + '/history/import', {'sent_count': count, 'reference': 'OFFLINE external history export'})
        assert response.status_code == 200 and response.json()['sent_count'] == 2
    flow.send(flow.campaign([contact_id]))
    assert flow.detail(contact_id)['contact']['sent_count'] == 3
    assert flow.enqueue(flow.campaign([contact_id]))['queued'] == []


def test_normal_followup_waits_seven_days_and_generated_review_is_separate_from_permission(flow, monkeypatch):
    monkeypatch.setattr(settings, 'outreach_enable_prospects', True)
    contact_id, address_id = flow.contact(origin='generated_pattern', authorized=False)
    with DB() as db:
        sender = db.get(Sender, flow.sender_id)
        sender.config = {**sender.config, 'unsubscribe_base_url': 'https://unsubscribe.example', 'public_endpoint_verified': True}
        sender.data = {**sender.data, 'feedback_connected': True}; db.commit()
    campaign_id = flow.campaign([contact_id], test_only=False)
    assert not flow.preview(campaign_id)['items'][0]['eligible']
    reviewed = flow.post('/contacts/' + contact_id + '/review', {'address_id': address_id, 'status': 'reviewed', 'reference': 'OFFLINE attribution review'})
    assert reviewed.status_code == 200
    assert not flow.preview(campaign_id)['items'][0]['eligible']
    assert flow.post('/contacts/' + contact_id + '/permission', {'basis': 'express_consent', 'reference': 'OFFLINE permission record'}).status_code == 200
    mid = flow.send(campaign_id)
    item = flow.preview(campaign_id)['items'][0]
    assert not item['eligible'] and 'Follow-up interval has not elapsed' in item['reasons']
    with DB() as db:
        db.get(Message, mid).accepted_at = now() - timedelta(days=8); db.commit()
    assert flow.preview(campaign_id)['items'][0]['eligible']


def test_frozen_content_and_sender_do_not_change_after_draft_edits(flow):
    contact_id, _ = flow.contact(); campaign_id = flow.campaign([contact_id])
    mid = flow.enqueue(campaign_id)['queued'][0]
    with DB() as db:
        before = copy.deepcopy(db.get(Message, mid).frozen)
    response = flow.client.patch('/api/outreach/campaigns/' + campaign_id,
        json={'name': flow.prefix + '-edited', 'contact_ids': [contact_id], 'test_only': True,
              'templates': [{'subject': 'Edited OFFLINE draft', 'text': 'This later change must not replace queued content.'}]},
        headers={'x-csrf-token': flow.csrf})
    assert response.status_code == 200
    service.deliver_message(mid)
    assert flow.transport_calls[0] == before
    with DB() as db:
        assert db.get(Message, mid).frozen == before


def test_ordinary_campaign_does_not_reuse_initial_template_for_unwritten_followups(flow):
    contact_id, _ = flow.contact()
    campaign_id = flow.campaign([contact_id], templates=[{'subject': 'OFFLINE one message', 'text': 'Only one reviewed template exists.'}])
    flow.send(campaign_id)
    item = flow.preview(campaign_id)['items'][0]
    assert item['eligible'] is False and any('template' in reason.lower() for reason in item['reasons'])


def test_review_rejects_cross_person_address_and_unknown_provenance_stays_null(flow):
    first_id, first_address = flow.contact(origin='unknown'); second_id, _ = flow.contact()
    assert flow.detail(first_id)['addresses'][0]['generate'] is None
    response = flow.post('/contacts/' + second_id + '/review', {'address_id': first_address, 'status': 'published',
                         'reference': 'https://fixture.example/team', 'collected': now().isoformat()})
    assert response.status_code == 422
    assert flow.detail(first_id)['addresses'][0]['origin'] == 'unknown'


def test_contact_specific_suppression_redacts_operational_proofs_across_companies(flow):
    email = 'anna.' + uuid4().hex + '@fixture.example'
    companies = []
    for _ in range(2):
        with DB() as db:
            source = 'https://fixture.example/team?contact=' + email
            data = {'legal_name': 'OFFLINE Company GmbH', 'contacts': [{'kind': 'email', 'value': email, 'association': 'company'}],
                    'roles': [{'name': 'Anna Beispiel', 'entity_type': 'person', 'title': 'CEO', 'email': email}],
                    'evidence': [{'field': 'roles.email', 'value': email, 'url': source, 'retrieved': now().isoformat(), 'context': 'Anna Beispiel ' + email}]}
            company = Company(identity_key=uuid4().hex, data=data); db.add(company); db.commit()
            companies.append(company.id); flow.company_ids.append(company.id)
        cid, _ = flow.contact(email=email, company_id=company.id)
        with DB() as db:
            contact = db.get(Contact, cid)
            contact.data = {**contact.data, 'person': {'email': email}, 'pattern': {'preferred': {'email': email}},
                            'person_source_url': source, 'role_source_url': source}; db.commit()
    with DB() as db:
        suppress_contact(db, db.get(Company, companies[0]), email, flow.admin_id); db.commit()
    for contact_id in flow.contact_ids:
        body = flow.detail(contact_id)
        assert email not in json.dumps(body, ensure_ascii=False)
        assert body['contact']['do_not_contact'] is True
    with DB() as db:
        for contact_id in flow.contact_ids:
            contact = db.get(Contact, contact_id)
            assert email not in json.dumps(contact.data, ensure_ascii=False)
            assert all(not a.email for a in service.addresses(db, contact))


def test_api_generation_and_later_published_promotion_preserve_history_and_frozen_research(flow):
    date = now().isoformat(); source = 'https://fixture.example/team'
    roles = [{'name': 'Anna Beispiel', 'entity_type': 'person', 'title': 'CEO', 'email': 'anna.beispiel@fixture.example'},
             {'name': 'Bert Muster', 'entity_type': 'person', 'title': 'CTO', 'email': None}]
    evidence = [{'field': 'roles', 'value': {k: role[k] for k in ('name', 'entity_type', 'title')},
                 'url': source, 'retrieved': date, 'context': role['name'] + ' ' + role['title']} for role in roles]
    evidence.append({'field': 'roles.email', 'value': roles[0]['email'], 'url': source, 'retrieved': date,
                     'context': 'Anna Beispiel CEO anna.beispiel@fixture.example'})
    facts = {'legal_name': 'OFFLINE Fixture GmbH', 'trading_name': 'OFFLINE Fixture', 'website': 'https://fixture.example/',
             'roles': roles, 'evidence': evidence, 'collected': date, 'identity_match': True, 'conflicts': [],
             'contacts': [{'kind': 'email', 'value': 'info@fixture.example', 'association': 'company'}]}
    with DB() as db:
        company = Company(identity_key=uuid4().hex, data=copy.deepcopy(facts)); db.add(company); db.flush()
        run = Run(user_id=flow.admin_id, title=flow.prefix, config={}, status='completed'); db.add(run); db.flush()
        snapshot = Snapshot(run_id=run.id, company_id=company.id, outcome='qualified', rank=100, data=copy.deepcopy(facts))
        db.add(snapshot); db.commit()
        company_id = company.id; run_id = run.id; snapshot_id = snapshot.id
        flow.company_ids.append(company_id); flow.run_ids.append(run_id)
    assert flow.post('/contacts/sync', {'run_id': run_id}).status_code == 200
    with DB() as db:
        contacts = list(db.scalars(select(Contact).where(Contact.company_id == company_id)))
        contact = next(c for c in contacts if c.data['name'] == 'Bert Muster')
        contact_id = contact.id
    initial = flow.detail(contact_id)['contact']
    assert initial['email'] is None and initial['generate'] is None
    generated = flow.post('/contacts/' + contact_id + '/generate')
    assert generated.status_code == 200, generated.text
    assert generated.json()['preferred']['email'] == 'bert.muster@fixture.example'
    detail = flow.detail(contact_id)
    assert detail['contact']['generate'] is True and detail['contact']['origin'] == 'generated_pattern'
    address_id = detail['addresses'][0]['id']
    assert detail['addresses'][0]['reviewed'] is False and detail['contact']['eligibility']['eligible'] is False
    with DB() as db:
        assert db.get(Snapshot, snapshot_id).data == facts
        current = copy.deepcopy(db.get(Company, company_id).data)
        current['roles'][1]['email'] = 'bert.muster@fixture.example'
        current['evidence'].append({'field': 'roles.email', 'value': 'bert.muster@fixture.example',
                                    'url': source, 'retrieved': now().isoformat(),
                                    'context': 'Bert Muster CTO bert.muster@fixture.example'})
        db.get(Company, company_id).data = current; db.commit()
    assert flow.post('/contacts/sync', {'run_id': run_id}).status_code == 200
    detail = flow.detail(contact_id)
    assert len(detail['addresses']) == 1 and detail['addresses'][0]['id'] == address_id
    assert detail['contact']['generate'] is False and detail['contact']['origin'] == 'published'
    assert detail['contact']['sent_count'] == 0 and not detail['contact']['eligibility']['eligible']
    assert any(e['kind'] == 'address_promoted_to_published' for e in detail['history'])
    assert any(e['kind'] == 'address_recorded' and e['data']['origin'] == 'generated_pattern' for e in detail['history'])
    with DB() as db:
        assert db.get(Snapshot, snapshot_id).data == facts
    assert not flow.transport_calls


def test_sender_boolean_settings_reject_string_false(flow):
    with DB() as db:
        before = copy.deepcopy(db.get(Sender, flow.sender_id).config)
    response = flow.post('/sender/save', {'config': {'public_endpoint_verified': 'false'}})
    assert response.status_code == 422, response.text
    with DB() as db:
        assert db.get(Sender, flow.sender_id).config == before


def test_sender_nested_alias_settings_reject_secret_fields(flow):
    for field in ('password', 'access_token'):
        response = flow.post('/sender/save', {'config': {'authorized_from': [
            {'email': service.TEST_FROM, field: 'OFFLINE forbidden setting fixture'}]}})
        assert response.status_code == 422, response.text
    with DB() as db:
        assert 'OFFLINE forbidden setting fixture' not in json.dumps(db.get(Sender, flow.sender_id).config)


def test_rejecting_a_published_address_after_queueing_prevents_provider_submission(flow):
    from .test_email_suggestions import person as published_person
    contact_id, address_id = flow.contact(person=published_person('Ada Beispiel','CEO',service.TEST_TO,company_id=None))
    reviewed = flow.post('/contacts/' + contact_id + '/review', {'address_id': address_id, 'status': 'published',
                         'reference': 'https://fixture.example/person', 'collected': now().isoformat()})
    assert reviewed.status_code == 200, reviewed.text
    assert flow.detail(contact_id)['contact']['generate'] is False
    message_id = flow.enqueue(flow.campaign([contact_id]))['queued'][0]
    rejected = flow.post('/contacts/' + contact_id + '/review', {'address_id': address_id, 'status': 'rejected',
                          'reference': 'OFFLINE contradictory source review'})
    assert rejected.status_code == 200, rejected.text
    service.deliver_message(message_id)
    assert not flow.transport_calls and flow.detail(contact_id)['contact']['sent_count'] == 0
    with DB() as db:
        assert db.get(Message, message_id).accepted_at is None


def test_imported_prior_history_change_after_queueing_invalidates_the_reviewed_sequence(flow):
    contact_id, _ = flow.contact()
    message_id = flow.enqueue(flow.campaign([contact_id]))['queued'][0]
    imported = flow.post('/contacts/' + contact_id + '/history/import',
                         {'sent_count': 2, 'reference': 'OFFLINE newly supplied historical sends'})
    assert imported.status_code == 200, imported.text
    service.deliver_message(message_id)
    assert not flow.transport_calls and flow.detail(contact_id)['contact']['sent_count'] == 2
    with DB() as db:
        assert db.get(Message, message_id).accepted_at is None
