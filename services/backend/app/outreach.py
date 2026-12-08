"""Durable, opt-in outreach. Research facts and transport state stay separate.

All budget transitions use a PostgreSQL advisory transaction lock. A shared
mailbox shares a budget, not a legal/person identity. Ambiguous submissions keep
their reservation and are never automatically retried.
"""
import copy
import hashlib
import hmac
import html
import json
import secrets
from datetime import timedelta
from urllib.parse import urlsplit
from sqlalchemy import select, func, text
from .config import settings
from .db import (DB, Company, Snapshot, Suppression, OutreachContact as Contact,
                 OutreachAddress as Address, OutreachSender as Sender,
                 OutreachCampaign as Campaign, OutreachMessage as Message,
                 OutreachEvent as Event, now, uid)
from .decision_makers import decision_makers_for, valid_email
from .privacy import fingerprint, privacy_lock

VERSION = '2026-11-20.4'
TEST_FROM = 'b.sherifi@digitaldiamonds.agency'
TEST_TO = 'bajrams415@gmail.com'
RESERVED = ('queued', 'deferred', 'submitting', 'unknown_outcome')
SENDER_ID = 'installation'


def lock(db):
    # Same order as privacy mutations. A single installation lock also prevents
    # aliases/duplicate people from racing on an address-wide budget.
    privacy_lock(db)
    db.execute(text('SELECT pg_advisory_xact_lock(74220)'))


def email_identity(value):
    if not valid_email(value):
        raise ValueError('Use one syntactically valid email address; no display name or headers.')
    local, domain = value.strip().rsplit('@', 1)
    # Do not remove plus suffixes, dots, accents or arbitrary mailbox characters.
    # Unicode casefold would turn e.g. groß into gross, collapsing distinct
    # published mailboxes. Normalise ASCII case only for comparison keys.
    return local.translate(str.maketrans('ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz')) + '@' + domain.encode('idna').decode().lower()


def email_key(value):
    return fingerprint('outreach-email:' + email_identity(value))


def event(db, kind, contact_id=None, message_id=None, data=None, key=None):
    key = key or uid()
    existing = db.scalar(select(Event).where(Event.event_key == key))
    if existing:
        return existing
    row = Event(event_key=key, kind=kind, contact_id=contact_id, message_id=message_id, data=data or {})
    db.add(row)
    return row


def export_revision(db):
    values = [db.scalar(select(func.count()).select_from(Event)),
              str(db.scalar(select(func.max(Event.created)))),
              db.scalar(select(func.count()).select_from(Contact)),
              db.scalar(select(func.count()).select_from(Address))]
    return hashlib.sha256(json.dumps(values).encode()).hexdigest()[:24]


def sender(db, create=False):
    row = db.get(Sender, SENDER_ID)
    if not row and create:
        row = Sender(id=SENDER_ID, config={'from_email': TEST_FROM, 'transport': 'graph',
                     'followup_days': 7, 'daily_limit': 20, 'unsubscribe_base_url': settings.app_origin},
                     paused=True, emergency_stop=True, data={'mailbox_disconnected':True})
        db.add(row)
        db.flush()
    return row


def mailbox_disconnected(row):
    # An absent/legacy state is not permission to reconnect a mailbox.
    return not row or not isinstance(row.data,dict) or row.data.get('mailbox_disconnected') is not False


def mailbox_block_reason(row):
    if mailbox_disconnected(row):return 'Mailbox disconnected — Sending disabled'
    if settings.outreach_mailbox_access_enabled is not True:return 'Mailbox access disabled by trusted server configuration — Sending disabled'
    return None


def delivery_block_reason(row):
    return mailbox_block_reason(row) or ('Outbound delivery disabled by trusted server configuration' if settings.outreach_outbound_delivery_enabled is not True else None) or ('Automatic delivery disabled by trusted server configuration' if settings.outreach_automatic_delivery_enabled is not True else None)


def cancel_outbound_backlog(db, reason, ids=None):
    """Cancel only unsent executable work; accepted/unknown history is retained.

    A later authorized unlock requires a new reviewed draft, never a backlog
    drain. Provider-handoff/unknown reservations are deliberately not released.
    """
    query=select(Message).where(Message.state.in_(('queued','deferred')),Message.accepted_at==None)
    if ids is not None:query=query.where(Message.id.in_(list(ids)))
    for message in db.scalars(query):
        message.state='cancelled';message.reserved=False;message.next_attempt=None;message.lease_until=None
        message.last_error={'reason_code':'outbound_disabled','diagnostic':reason+'; cancelled before provider handoff. New explicit review is required after any future authorization.'}
        event(db,'outbound_disabled',message.contact_id,message.id,message.last_error,key='outbound-disabled:'+message.id)


def transport_config(row):
    config = dict(row.config if row else {})
    directory = settings.outreach_secrets_dir
    config.update(key_file=str(directory / 'encryption.key'),
                  smtp_credential_file=str(directory / 'smtp.enc'),
                  imap_credential_file=str(directory / 'imap.enc'),
                  graph_credential_file=str(directory / 'microsoft.enc'), test_mode=not settings.outreach_enable_prospects,
                  mailbox_disconnected=mailbox_disconnected(row))
    config.setdefault('smtp_username', config.get('username'))
    config.setdefault('imap_username', config.get('username'))
    return config


def secret_status(row):
    if mailbox_block_reason(row):return False
    config = transport_config(row)
    transport = config.get('transport', 'graph')
    path = config['graph_credential_file' if transport in ('graph', 'microsoft_graph') else 'smtp_credential_file']
    from pathlib import Path
    return bool(Path(config['key_file']).is_file() and Path(path).is_file())


def public_ready(row):
    config = row.config if row else {}
    url = urlsplit(config.get('unsubscribe_base_url', ''))
    return bool(url.scheme == 'https' and url.hostname and url.hostname not in ('localhost', '127.0.0.1', '::1')
                and config.get('public_endpoint_verified'))


def one_click_ready(row):
    return bool(public_ready(row) and row.config.get('dkim_headers_verified') and row.config.get('enable_one_click'))


def addresses(db, contact):
    return list(db.scalars(select(Address).where(Address.contact_id == contact.id).order_by(Address.created, Address.id)))


def component(db, contact):
    """Transitive shared-mailbox budget only; never merges the actual people."""
    ids = {contact.id}
    keys = set()
    for _ in range(100):
        previous = (len(ids), len(keys))
        keys.update(db.scalars(select(Address.email_key).where(Address.contact_id.in_(ids))))
        if keys:
            ids.update(db.scalars(select(Address.contact_id).where(Address.email_key.in_(keys))))
        if previous == (len(ids), len(keys)):
            return ids
    raise ValueError('Large shared-mailbox identity graph requires manual review.')


def budget(db, contact, ignore_message=None):
    ids = component(db, contact)
    peers = list(db.scalars(select(Contact).where(Contact.id.in_(ids))))
    messages = list(db.scalars(select(Message).where(Message.contact_id.in_(ids))))
    accepted = [m for m in messages if m.accepted_at is not None]
    reserved = [m for m in messages if m.reserved and not m.accepted_at and m.id != ignore_message]
    prior = max((c.prior_sent_count for c in peers), default=0)
    last = max((m.accepted_at for m in accepted), default=None)
    stopped = next((p for p in peers if p.do_not_contact), None)
    return {'sent_count': prior + len(accepted), 'reserved': len(reserved), 'last_sent_at': last,
            'stopped': stopped, 'contact_ids': ids}


def preferred_address(db, contact):
    rows = [a for a in addresses(db, contact) if a.email and a.status != 'rejected']
    return min(rows, key=lambda a: ({'published': 0, 'user_provided': 1, 'unknown': 2, 'generated_pattern': 3}.get(a.origin, 4), a.created, a.id), default=None)


def suppressed_reason(db, contact, address=None):
    if contact.company_id:
        company = db.get(Company, contact.company_id)
        if not company or company.suppressed:
            return 'Company suppressed'
    if address and address.email:
        if db.scalar(select(Suppression.id).where(Suppression.fingerprint == fingerprint(address.email))):
            return 'Contact suppressed'
    return None


def eligibility(db, contact, address=None, *, test_only=False, ignore_message=None, check_sender=True):
    address = address or preferred_address(db, contact)
    state = budget(db, contact, ignore_message)
    row = sender(db)
    reasons = []
    from .email_dashboard import blacklists_for
    manual_blocks=blacklists_for(db,contact,address)
    reasons.extend('Blacklisted ('+b['scope']+'): '+str(b['reason'] or '') for b in manual_blocks)
    if delivery_block_reason(row):reasons.append(delivery_block_reason(row))
    if state['stopped']:
        reasons.append(state['stopped'].reason or 'Do not contact')
    suppression = suppressed_reason(db, contact, address)
    if suppression:
        reasons.append(suppression)
    if not address or not address.email:
        reasons.append('No address available')
    if address and address.status in ('rejected', 'suppressed'):
        reasons.append('Address review rejected or suppressed')
    if state['sent_count'] + state['reserved'] >= 3:
        reasons.append('Maximum 3 emails reached' if state['sent_count'] >= 3 else 'Remaining send budget is reserved')
    if state['reserved'] and ignore_message is None:
        reasons.append('A message is already queued, submitting, or awaiting reconciliation')
    exact_test = bool(test_only and address and email_identity(address.email) == TEST_TO and
                      contact.data.get('authorized_self_test') and row and row.config.get('from_email') == TEST_FROM)
    if test_only and not exact_test:
        reasons.append('Outside the authorized self-test pair')
    if not exact_test:
        if not settings.outreach_enable_prospects:
            reasons.append('Prospect sending is disabled')
        if not public_ready(row):
            reasons.append('A verified public HTTPS unsubscribe endpoint is required')
        if not row or not row.data.get('feedback_connected'):
            reasons.append('Incoming bounce/reply monitoring is not connected and tested')
        basis = contact.data.get('permission') or {}
        if basis.get('basis') not in ('express_consent', 'existing_customer_exception') or not basis.get('reference'):
            reasons.append('Sending permission has not been documented')
        if address and (address.origin in ('generated_pattern', 'unknown', 'user_provided') and not address.reviewed):
            reasons.append('Address attribution requires recorded review')
        if contact.data.get('role_check', {}).get('status') in ('former', 'uncertain'):
            reasons.append('Former company affiliation' if contact.data['role_check']['status'] == 'former' else 'Current company affiliation requires review')
    days = max(1, int(row.config.get('followup_days', 7))) if row else 7
    next_at = state['last_sent_at'] + timedelta(days=days) if state['last_sent_at'] else None
    if next_at and now() < next_at and not exact_test:
        reasons.append('Follow-up interval has not elapsed')
    if check_sender:
        if not row or row.paused:
            reasons.append('Sending queue paused')
        if row and row.emergency_stop:
            reasons.append('Emergency stop enabled')
        if not row or not secret_status(row) or not row.data.get('connection_verified'):
            reasons.append('Sender connection is not configured and tested')
    return {'eligible': not reasons, 'reasons': list(dict.fromkeys(reasons)), 'sent_count': state['sent_count'],
            'reserved_count': state['reserved'], 'last_sent_at': state['last_sent_at'], 'next_eligible_at': next_at,
            'do_not_contact': bool(state['stopped'] or manual_blocks), 'reason': state['stopped'].reason if state['stopped'] else '; '.join(str(b['reason'] or '') for b in manual_blocks) or None}


def address_dto(address):
    from .email_suggestions import _kind
    return {'id': address.id, 'email': address.email, 'origin': address.origin, 'kind': _kind(address.email,address.kind),
            'generate': True if address.origin == 'generated_pattern' else False if address.origin == 'published' else None,
            'email_status': address.status, 'status': address.status, 'reviewed': address.reviewed,
            'evidence': address.data, 'source_url': address.data.get('source_url'), 'collected': address.data.get('collected')}


def contact_dto(db, contact):
    selected = preferred_address(db, contact)
    test_only = bool(contact.data.get('authorized_self_test'))
    status = eligibility(db, contact, selected, test_only=test_only)
    rows = addresses(db, contact)
    history = list(db.scalars(select(Message).where(Message.contact_id.in_(component(db, contact))).order_by(Message.created.desc())))
    data = contact.data
    return {'id': contact.id, 'company_id': contact.company_id, 'person_id': contact.person_id,
            'name': data.get('name'), 'person': data.get('name'), 'display_name': data.get('name'),
            'company': data.get('company_name'), 'position': data.get('position'),
            **(address_dto(selected) if selected else {'email': None, 'generate': None, 'origin': 'unknown', 'kind': 'individual_business', 'email_status': 'not_found'}),
            # Address id must never replace the stable contact id.
            'id': contact.id, 'address_id': selected.id if selected else None,
            'addresses': [address_dto(a) for a in rows], 'eligibility': status,
            'sent_count': status['sent_count'], 'count_note': 'No sends recorded in CompanyScout' if not status['sent_count'] else 'Accepted submissions plus explicitly imported historical count',
            'do_not_contact': status['do_not_contact'], 'reason': status['reason'] or '; '.join(status['reasons']),
            'reason_code': contact.reason_code, 'stopped_at': contact.stopped_at,
            'last_sent_at': status['last_sent_at'], 'next_eligible_at': status['next_eligible_at'],
            'permission_basis': data.get('permission', {'basis': 'unknown'}), 'role_check': data.get('role_check'),
            'person_source_url': data.get('person_source_url'), 'role_source_url': data.get('role_source_url'),
            'email_source_url': selected.data.get('source_url') if selected else None,
            'delivery_status': history[0].delivery_status if history else 'unknown',
            'last_error': history[0].last_error if history else None, 'outreach_state_at': now(), 'outreach_version': VERSION}


def add_address(db, contact, email, origin='unknown', kind='individual_business', evidence=None):
    key = email_key(email)
    row = db.scalar(select(Address).where(Address.contact_id == contact.id, Address.email_key == key))
    if row:
        # Only real person-publication evidence can improve a previous guess.
        if origin == 'published' and row.origin != 'published' and evidence and evidence.get('source_url') and evidence.get('collected'):
            event(db, 'address_promoted_to_published', contact.id, data={'address_id': row.id, 'previous_origin': row.origin, 'evidence': evidence})
            row.origin = 'published'; row.status = 'published_not_delivery_verified'
            row.data = {**row.data, **evidence}; row.reviewed = True
        elif origin == 'published' and evidence and evidence.get('source_url') and evidence.get('collected'):
            row.status = 'published_not_delivery_verified'; row.reviewed = True
            row.data = {**row.data, **evidence}
            event(db, 'published_association_evidence_updated', contact.id, data={'address_id': row.id, 'evidence': evidence})
        return row
    if origin not in ('published', 'generated_pattern', 'user_provided', 'unknown'):
        raise ValueError('Unknown email origin')
    if origin == 'published' and not (evidence and evidence.get('source_url') and evidence.get('collected')):
        raise ValueError('Published association requires a source URL and collection date')
    row = Address(contact_id=contact.id, email=email, email_key=key, origin=origin, kind=kind,
                  status={'published': 'published_not_delivery_verified', 'generated_pattern': 'generated_unverified', 'user_provided': 'user_provided_unverified', 'unknown': 'legacy_provenance_unknown'}[origin],
                  data=evidence or {}, reviewed=origin == 'published')
    db.add(row); db.flush()
    event(db, 'address_recorded', contact.id, data={'address_id': row.id, 'origin': origin, 'evidence': evidence or {}})
    return row


def sync_contacts(db, run_id=None):
    lock(db)
    query = select(Company).where(Company.suppressed == False)
    if run_id:
        query = query.where(Company.id.in_(select(Snapshot.company_id).where(Snapshot.run_id == run_id)))
    count = 0
    for company in db.scalars(query):
        for person in decision_makers_for(company.data, company.id):
            identity = hashlib.sha256((company.id + '|' + person['person_id']).encode()).hexdigest()
            contact = db.scalar(select(Contact).where(Contact.identity_key == identity))
            facts = {'name': person['name'], 'company_name': company.data.get('legal_name') or company.data.get('trading_name'),
                     'position': '; '.join(person.get('titles') or [person.get('title') or '']),
                     'person_source_url': person.get('person_source_url'), 'role_source_url': person.get('position_source_url'),
                     'person': copy.deepcopy(person)}
            if not contact:
                contact = Contact(identity_key=identity, company_id=company.id, person_id=person['person_id'], data=facts)
                db.add(contact); db.flush(); count += 1
            else:
                contact.data = {**contact.data, **facts}
            email = person.get('email')
            if email and valid_email(email) and not db.scalar(select(Suppression.id).where(Suppression.fingerprint == fingerprint(email))):
                published = (person.get('email_classification') == 'publicly_attributed_work_email' and person.get('email_source_url')
                             and person.get('collected') and not any(c.get('field') != 'phone' for c in person.get('conflicts', [])))
                add_address(db, contact, email, 'published' if published else 'unknown', evidence={
                    'source_url': person.get('email_source_url'), 'collected': person.get('collected'), 'person_id': person['person_id'],
                    'association': 'published_person_contact' if published else 'unknown', 'proofs': person.get('evidence', [])})
    event(db, 'retained_contacts_synchronized', data={'created': count, 'run_id': run_id})
    return count


def generate_suggestion(db, contact):
    from .email_suggestions import suggest_email_patterns
    if not contact.company_id or contact.do_not_contact:
        raise ValueError('A current, unsuppressed company-linked decision-maker is required')
    company = db.get(Company, contact.company_id)
    from .email_dashboard import blacklists_for,pattern_people_without_shared_publications
    if blacklists_for(db,contact,preferred_address(db,contact)):raise ValueError('Manual blacklist blocks email generation; removing it does not clear opt-outs')
    if not company or company.suppressed or budget(db, contact)['stopped']:
        raise ValueError('Suppression overrides email generation')
    people = decision_makers_for(company.data, company.id)
    retained_address_rows=list(db.scalars(select(Address).join(Contact).where(Contact.company_id==company.id)))
    retained_contacts=list(db.scalars(select(Contact).where(Contact.company_id==company.id)))
    people=pattern_people_without_shared_publications(people,company.id,retained_contacts,retained_address_rows)
    target = next((p for p in people if p['person_id'] == contact.person_id), None)
    if not target:
        raise ValueError('Current company affiliation is not established')
    from .email_suggestions import effective_role_person
    target = effective_role_person(target,contact.data.get('role_check'))
    retained_addresses = [{**address_dto(a), 'person_id': db.get(Contact, a.contact_id).person_id} for a in retained_address_rows]
    result = suggest_email_patterns(target, people, company_id=company.id, profile_rules=company.data, known_people=people,
                                   existing_addresses=retained_addresses,
                                   suppressed_addresses=[a.email for a in db.scalars(select(Address).join(Contact).where(Contact.do_not_contact == True)) if a.email])
    contact.data = {**contact.data, 'pattern': result}
    preferred = result.get('preferred')
    if preferred:
        value = preferred.get('email') if isinstance(preferred, dict) else preferred
        if value and preferred.get('origin') != 'published' and not db.scalar(select(Suppression.id).where(Suppression.fingerprint == fingerprint(value))):
            add_address(db, contact, value, 'generated_pattern', evidence=preferred if isinstance(preferred, dict) else result)
    event(db, 'pattern_review', contact.id, data=result)
    return result


def unsubscribe_token(contact, address):
    # Long-lived signed opaque identifier; does not contain email/person data.
    identity = contact.id + '.' + address.id
    signature = hmac.new(settings.session_secret.encode(), ('outreach-unsubscribe-v1:' + identity).encode(), hashlib.sha256).hexdigest()
    return identity + '.' + signature


def token_contact(db, token):
    try:
        cid, aid, signature = token.split('.')
        contact = db.get(Contact, cid); address = db.get(Address, aid)
        if not contact or not address or address.contact_id != contact.id or not hmac.compare_digest(unsubscribe_token(contact, address), token):
            raise ValueError()
        return contact, address
    except (ValueError, TypeError):
        raise ValueError('This unsubscribe link is not valid') from None


def stop_contact(db, contact, code, reason, *, record_event=True):
    lock(db)
    ids = component(db, contact)
    for peer in db.scalars(select(Contact).where(Contact.id.in_(ids))):
        peer.do_not_contact = True
        # Unsubscribe objections are never silently replaced by a weaker state.
        if peer.reason_code != 'unsubscribed':
            peer.reason_code = code; peer.reason = reason; peer.stopped_at = now()
    cancelled = 0
    for message in db.scalars(select(Message).where(Message.contact_id.in_(ids), Message.state.in_(('queued', 'deferred', 'draft')))):
        message.state = 'cancelled'; message.reserved = False; cancelled += 1
    if record_event:
        event(db, code, contact.id, data={'reason': reason, 'cancelled_pending': cancelled})
    return cancelled


def unsubscribe(db, token):
    lock(db)
    contact, address = token_contact(db, token)
    if not contact.do_not_contact or contact.reason_code != 'unsubscribed':
        stop_contact(db, contact, 'unsubscribed', 'Unsubscribed: stop sending offers')
    return {'ok': True, 'message': 'You will no longer receive CompanyScout offers from this business.'}


def test_prepare(db):
    lock(db)
    row = sender(db, True)
    key = hashlib.sha256(('authorized-self-test:' + email_identity(TEST_TO)).encode()).hexdigest()
    contact = db.scalar(select(Contact).where(Contact.identity_key == key))
    if not contact:
        contact = Contact(identity_key=key, data={'name': 'Bajram (authorized self-test)', 'authorized_self_test': True,
                          'permission': {'basis': 'explicit_authorized_self_test', 'reference': 'User request 2026-11-19; exact From/To only'}})
        db.add(contact); db.flush()
    add_address(db, contact, TEST_TO, 'user_provided', evidence={'reference': 'Explicit user-provided test recipient; no public-source claim'})
    campaign = db.scalar(select(Campaign).where(Campaign.name == 'Authorized CompanyScout self-test', Campaign.test_only == True))
    if not campaign:
        campaign = Campaign(name='Authorized CompanyScout self-test', contact_ids=[contact.id], test_only=True, templates=[
            {'subject': 'CompanyScout test 1/3 — initial message', 'text': "This is Bajram's requested CompanyScout test, sequence 1 of 3. This is non-promotional."},
            {'subject': 'CompanyScout test 2/3 — follow-up', 'text': "This is Bajram's requested CompanyScout test, sequence 2 of 3. This is non-promotional."},
            {'subject': 'CompanyScout test 3/3 — final permitted message', 'text': "This is Bajram's requested CompanyScout test, sequence 3 of 3. No further test messages are permitted."}])
        db.add(campaign); db.flush()
    return {'contact': contact_dto(db, contact), 'campaign': campaign_dto(campaign)}


def campaign_dto(row):
    return {'id': row.id, 'name': row.name, 'templates': row.templates, 'contact_ids': row.contact_ids,
            'test_only': row.test_only, 'state': row.state, 'created': row.created}


def render_preview(db, campaign):
    row = sender(db)
    config = row.config if row else {}
    items = []
    for cid in campaign.contact_ids:
        contact = db.get(Contact, cid)
        if not contact:
            continue
        address = preferred_address(db, contact)
        state = eligibility(db, contact, address, test_only=campaign.test_only)
        step = state['sent_count'] + 1
        template_available = step <= len(campaign.templates)
        template = campaign.templates[step - 1] if template_available else {'subject': 'No follow-up template', 'text': ''}
        if not template_available:
            state['eligible'] = False
            state['reasons'] = [*state['reasons'], 'No explicit template exists for this follow-up step']
        base = config.get('unsubscribe_base_url') or settings.app_origin
        token = unsubscribe_token(contact, address) if address else None
        url = base.rstrip('/') + '/unsubscribe/' + token if token else None
        text_body = template['text'] + '\n\nUnsubscribe / Stop sending offers: ' + (url or 'Unavailable')
        html_body = '<p>' + html.escape(template['text']).replace('\n', '<br>') + '</p><p><a style="display:inline-block;padding:12px 18px;background:#17365d;color:#fff;text-decoration:none" href="' + html.escape(url or '', quote=True) + '">Unsubscribe / Stop sending offers</a></p>'
        items.append({'contact_id': cid, 'address_id': address.id if address else None, 'email': address.email if address else None,
                      'sender': config.get('from_email', TEST_FROM), 'subject': template['subject'], 'text': text_body, 'html': html_body,
                      'step': step, 'unsubscribe_url': url, 'local_only': not public_ready(row), **state})
    items.sort(key=lambda p: (p['sent_count'], p['contact_id']))
    digest = hashlib.sha256(json.dumps({'campaign': campaign_dto(campaign), 'items': items}, default=str, sort_keys=True).encode()).hexdigest()
    # The signed review excludes volatile timestamps; its payload is persisted
    # server-side, so later edits/settings cannot mutate a queued message.
    review_token = secrets.token_urlsafe(32)
    campaign.data = {**campaign.data, 'preview': {'token_hash': hashlib.sha256(review_token.encode()).hexdigest(),
                      'items': json.loads(json.dumps(items, default=lambda v: v.isoformat())), 'digest': digest, 'created': now().isoformat(), 'sender_config': copy.deepcopy(config)}}
    return {'items': items, 'review_token': review_token, 'outreach_version': VERSION}


def enqueue_reviewed(db, campaign, review_token):
    lock(db)
    row = sender(db)
    if delivery_block_reason(row):
        raise ValueError(delivery_block_reason(row)+'; reconnecting or sending requires a new explicit user instruction')
    preview = campaign.data.get('preview') or {}
    if not review_token or not hmac.compare_digest(preview.get('token_hash', ''), hashlib.sha256(review_token.encode()).hexdigest()):
        raise ValueError('Review the message preview before enqueueing')
    if preview.get('sender_config') != (row.config if row else {}):
        raise ValueError('Sender settings changed; review a new preview')
    if campaign.state == 'paused':
        raise ValueError('Campaign is paused')
    queued = []; blocked = []
    from .mail_transport import build_frozen_message
    for item in preview.get('items', []):
        contact = db.get(Contact, item['contact_id']); address = db.get(Address, item.get('address_id'))
        if not contact or not address or address.contact_id != contact.id:
            continue
        existing = db.scalar(select(Message).where(Message.campaign_id == campaign.id, Message.contact_id == contact.id, Message.step == item['step']))
        if existing:
            queued.append(existing.id); continue
        eligible = eligibility(db, contact, address, test_only=campaign.test_only)
        if item['step'] > len(campaign.templates):
            eligible['eligible'] = False
            eligible['reasons'].append('No explicit template exists for this follow-up step')
        if not eligible['eligible'] or eligible['sent_count'] + 1 != item['step']:
            blocked.append({'contact_id': contact.id, 'reasons': eligible['reasons'] or ['Sequence changed; review a new preview']}); continue
        mid = uid(); message_id = '<companyscout.' + mid + '@' + item['sender'].rsplit('@', 1)[-1] + '>'
        payload = {'from_email': item['sender'], 'to_email': item['email'], 'sender': item['sender'], 'recipient': item['email'],
                   'subject': item['subject'], 'text_body': item['text'], 'html_body': item['html'], 'message_id': message_id,
                   'test_mode': campaign.test_only or not settings.outreach_enable_prospects}
        if one_click_ready(row):
            one_click_url = item['unsubscribe_url'].replace('/unsubscribe/', '/api/outreach/one-click/')
            payload['headers'] = {'List-Unsubscribe': '<' + one_click_url + '>', 'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click'}
            payload['one_click_verified'] = True
        frozen = build_frozen_message(payload)
        frozen['reviewed'] = item; frozen['sender_config'] = copy.deepcopy(row.config)
        message = Message(id=mid, campaign_id=campaign.id, contact_id=contact.id, address_id=address.id, step=item['step'],
                          message_id=message_id, state='queued', frozen=frozen, reserved=True)
        db.add(message); db.flush(); queued.append(mid)
        event(db, 'queued', contact.id, mid, {'template_version': preview['digest'], 'step': item['step']})
    campaign.state = 'active'
    return {'queued': queued, 'blocked': blocked}


def dispatch(ids):
    ids=list(ids)
    if not ids:return
    with DB() as db:
        lock(db)
        reason=delivery_block_reason(sender(db))
        if reason:
            cancel_outbound_backlog(db,reason,ids);db.commit();return
        ids=list(db.scalars(select(Message.id).where(Message.id.in_(ids),Message.state.in_(('queued','deferred')))))
    from .jobs import queue
    for mid in ids:
        try:
            queue().enqueue('app.outreach.deliver_message', mid, job_id='outreach-' + mid + '-' + uid(), job_timeout=120)
        except Exception:
            # DB is authoritative; explicit resume or startup recovery requeues.
            pass


def schedule(mid, when):
    with DB() as db:
        lock(db)
        reason=delivery_block_reason(sender(db))
        if reason:
            cancel_outbound_backlog(db,reason,[mid]);db.commit();return
        message=db.get(Message,mid)
        if not message or message.state not in ('queued','deferred'):return
    from .jobs import queue
    try:
        queue().enqueue_at(when, 'app.outreach.deliver_message', mid,
                           job_id='outreach-due-' + mid + '-' + str(int(when.timestamp())), job_timeout=120)
    except Exception:
        pass  # Durable DB row is recovered on explicit resume/worker startup.


def deliver_message(mid):
    from .mail_transport import submit_message,OutboundDeliveryDisabled
    retry_at = None
    with DB() as db:
        lock(db)
        message = db.get(Message, mid)
        if not message or message.state not in ('queued', 'deferred'):
            return
        row = sender(db); contact = db.get(Contact, message.contact_id); address = db.get(Address, message.address_id)
        campaign = db.get(Campaign, message.campaign_id)
        if delivery_block_reason(row):
            cancel_outbound_backlog(db,delivery_block_reason(row),[mid]);db.commit();return
        if message.next_attempt and message.next_attempt > now():
            return
        frozen_test = message.frozen.get('test_mode', True)
        eligible = eligibility(db, contact, address, test_only=frozen_test, ignore_message=message.id)
        if message.step != eligible['sent_count'] + 1:
            eligible['eligible'] = False
            eligible['reasons'].append('Recorded sequence changed; cancel and review a new draft')
        if campaign.state == 'paused' or not eligible['eligible']:
            message.state = 'cancelled' if eligible['do_not_contact'] or address.status in ('rejected', 'suppressed') or suppressed_reason(db, contact, address) else 'deferred'
            message.reserved = message.state != 'cancelled'
            message.last_error = {'reason_code': 'eligibility_blocked', 'diagnostic': '; '.join(eligible['reasons'])}
            db.commit(); return
        if row.config != message.frozen.get('sender_config'):
            message.state = 'deferred'; message.last_error = {'reason_code': 'sender_changed', 'diagnostic': 'Frozen sender configuration changed; no sender substituted'}
            db.commit(); return
        daily = db.scalar(select(func.count()).select_from(Message).where(Message.accepted_at >= now().replace(hour=0, minute=0, second=0, microsecond=0)))
        inflight = db.scalar(select(func.count()).select_from(Message).where(Message.state.in_(('submitting', 'unknown_outcome'))))
        if daily + inflight >= min(200, int(row.config.get('daily_limit', 20))):
            message.state = 'deferred'; message.next_attempt = now() + timedelta(days=1)
            message.last_error = {'reason_code': 'daily_limit', 'diagnostic': 'Installation daily accepted/reserved budget reached'}
            due = message.next_attempt
            db.commit(); schedule(mid, due); return
        message.state = 'submitting'; message.lease_until = now() + timedelta(minutes=3); message.attempts += 1
        frozen = copy.deepcopy(message.frozen); config = transport_config(row)
        config['test_mode'] = frozen_test or not settings.outreach_enable_prospects
        db.commit()
    # Final eligibility check immediately before handing immutable content to
    # the transport. An opt-out after provider handoff cannot recall a message.
    with DB() as db:
        lock(db)
        message = db.get(Message, mid); contact = db.get(Contact, message.contact_id)
        current_sender = sender(db); current_campaign = db.get(Campaign, message.campaign_id)
        if delivery_block_reason(current_sender):
            # This execution has not reached the provider yet. It is safe to
            # release its own reservation; pre-existing unknown rows are not touched.
            message.state='cancelled';message.reserved=False;message.lease_until=None;message.next_attempt=None
            message.last_error={'reason_code':'outbound_disabled','diagnostic':delivery_block_reason(current_sender)+'; no provider handoff occurred'}
            event(db,'outbound_disabled',message.contact_id,message.id,message.last_error,key='outbound-disabled:'+message.id)
            db.commit();return
        state = eligibility(db, contact, db.get(Address, message.address_id), test_only=message.frozen.get('test_mode', True), ignore_message=mid)
        changed = not current_sender or current_sender.config != message.frozen.get('sender_config') or current_campaign.state == 'paused'
        changed = changed or message.step != state['sent_count'] + 1
        if not state['eligible'] or changed:
            final_address = db.get(Address, message.address_id)
            cancelled = state['do_not_contact'] or final_address.status in ('rejected', 'suppressed') or bool(suppressed_reason(db, contact, final_address))
            message.state = 'cancelled' if cancelled else 'deferred'; message.reserved = not cancelled
            message.last_error = {'reason_code': 'final_eligibility_check', 'diagnostic': 'Eligibility, campaign or frozen sender changed before submission'}
            db.commit(); return
        db.commit()
    try:
        result = submit_message(frozen, config)
    except OutboundDeliveryDisabled as error:
        result={'state':'cancelled','reason_code':'outbound_disabled','scope':'sender','accepted':False,
                'diagnostic':str(error),'delivery_status':'not_submitted'}
    except Exception:
        # A crash/unknown adapter exception may have happened after submission.
        # Never leak credentials/response bodies or retry an uncertain send.
        result = {'state': 'unknown_outcome', 'reason_code': 'transport_exception', 'scope': 'message', 'diagnostic': 'Submission outcome unknown; reconcile before any retry'}
    with DB() as db:
        lock(db)
        message = db.get(Message, mid)
        if message.state != 'submitting':
            return
        contact = db.get(Contact, message.contact_id); row = sender(db)
        current_address = db.get(Address, message.address_id)
        if contact.data.get('suppressed') or not current_address.email or current_address.status == 'suppressed':
            result = {k: result[k] for k in ('state', 'scope', 'smtp_code', 'enhanced_code', 'accepted') if k in result}
            result['reason_code'] = 'suppressed_submission_outcome'
            result['diagnostic'] = 'Provider outcome retained without deleted contact data; an already handed-off message cannot be recalled'
        message.state = result.get('state', 'unknown_outcome'); message.lease_until = None
        message.last_error = result
        if message.state == 'accepted':
            message.accepted_at = message.accepted_at or now(); message.reserved = False; message.delivery_status = 'unknown'
        elif message.state == 'unknown_outcome':
            message.reserved = True
        elif message.state == 'deferred':
            message.reserved = True; message.delivery_status = 'temporary_failure'
            if message.attempts >= 3:
                message.next_attempt = None
                if result.get('scope') != 'sender':
                    stop_contact(db, contact, 'retry_exhausted', 'Temporary failure retry budget exhausted; review required')
                # Authentication/policy/quota failures belong to the sender.
                # They must never turn recipients into invalid/opted-out people.
            else:
                delay = min(3600, 300 * 2 ** (message.attempts - 1))
                try:
                    delay = max(delay, min(604800, int(result.get('retry_after') or 0)))
                except (ValueError, TypeError):
                    from email.utils import parsedate_to_datetime
                    try:
                        delay = max(delay, min(604800, int((parsedate_to_datetime(result['retry_after']) - now()).total_seconds())))
                    except (KeyError, ValueError, TypeError, OverflowError):
                        pass
                message.next_attempt = now() + timedelta(seconds=delay)
                retry_at = message.next_attempt
        elif message.state=='cancelled' and result.get('reason_code')=='outbound_disabled':
            message.reserved=False;message.next_attempt=None;message.delivery_status='not_submitted'
        else:
            message.reserved = False; message.delivery_status = 'rejected'
        if result.get('reason_code') == 'invalid_email':
            stop_contact(db, contact, 'invalid_email', 'Email does not work')
        elif result.get('scope') == 'sender' and row:
            row.paused = True; row.data = {**row.data, 'sender_error': result}
        event(db, message.state, contact.id, mid, result, key='submission:' + mid + ':' + str(message.attempts))
        db.commit()
    if retry_at:
        schedule(mid, retry_at)


def recover_outreach():
    """Called only by existing worker startup; never starts research runs."""
    ids = []; future = []
    with DB() as db:
        lock(db)
        for message in db.scalars(select(Message).where(Message.state == 'submitting')):
            if not message.lease_until or message.lease_until < now():
                message.state = 'unknown_outcome'; message.reserved = True
                message.last_error = {'reason_code': 'worker_recovery', 'diagnostic': 'Worker interrupted during submission; automatic retry withheld'}
        reason=delivery_block_reason(sender(db))
        if reason:
            cancel_outbound_backlog(db,reason)
        else:
            for message in db.scalars(select(Message).where(Message.state.in_(('queued', 'deferred')))):
                if not message.next_attempt or message.next_attempt <= now():
                    ids.append(message.id)
                else:
                    future.append((message.id, message.next_attempt))
        db.commit()
    dispatch(ids)
    for mid, when in future:
        schedule(mid, when)
    schedule_feedback()


def schedule_feedback():
    from .jobs import queue
    with DB() as db:
        row = sender(db)
        if mailbox_block_reason(row) or not row.data.get('feedback_connected') or not secret_status(row):
            return
    try:
        when = now() + timedelta(minutes=5)
        queue().enqueue_at(when, 'app.outreach.poll_feedback', job_id='outreach-feedback-' + str(int(when.timestamp()) // 300), job_timeout=120)
    except Exception:
        pass


def poll_feedback():
    """Bounded explicit folder only. No unrelated message bodies are retained."""
    from .mail_transport import fetch_feedback
    with DB() as db:
        row = sender(db)
        if mailbox_block_reason(row) or not row.data.get('feedback_connected') or not secret_status(row):
            return
        config = transport_config(row); cursor = row.data.get('feedback_uid', 0); validity = row.data.get('feedback_uidvalidity')
    try:
        result = fetch_feedback(config, after_uid=cursor, limit=50, expected_uidvalidity=validity)
        with DB() as db:
            lock(db); row = sender(db)
            if mailbox_block_reason(row) or transport_config(row) != config:
                return
            for notification in result.get('events', []):
                apply_feedback(db, notification)
            row.data = {**row.data, 'feedback_uid': result.get('last_uid', cursor), 'feedback_uidvalidity': result.get('uidvalidity'),
                        'feedback_last_polled_at': now().isoformat(), 'feedback_status': 'connected_events_require_trust_review'}
            db.commit()
    except Exception:
        with DB() as db:
            row = sender(db)
            if row and not mailbox_block_reason(row):
                row.data = {**row.data, 'feedback_status': 'poll_failed_review_settings'}; db.commit()
    schedule_feedback()


def apply_feedback(db, notification, source='configured_feedback'):
    """Only provider-adapter events, never unauthenticated webhooks."""
    lock(db)
    identity = str(notification.get('event_key') or notification.get('event_id') or json.dumps(notification, sort_keys=True))
    # Manual connection checks and scheduled polling observe the same physical
    # notification. Caller path must not give it a second idempotency identity.
    # Keep accepting both historical keys without rewriting/deleting history.
    namespaces = ('configured_feedback', 'configured_mailbox') if source in ('configured_feedback', 'configured_mailbox') else (source,)
    keys = ['feedback:' + hashlib.sha256((namespace + ':' + identity).encode()).hexdigest() for namespace in namespaces]
    key = keys[0]
    if db.scalar(select(Event.id).where(Event.event_key.in_(keys))):
        return {'duplicate': True}
    identifiers = notification.get('original_message_ids') or [notification.get('message_id')]
    matches = list(db.scalars(select(Message).where(Message.message_id.in_([m for m in identifiers if m]))))
    message = matches[-1] if len(matches) == 1 else None
    recipient = notification.get('recipient')
    if not recipient and notification.get('kind') in ('human_reply', 'auto_reply') and message:
        stored_address = db.get(Address, message.address_id)
        expected = stored_address.email if stored_address else None
        if not valid_email(expected):
            event(db, 'ambiguous_feedback', message.contact_id, message.id,
                  {'reason': 'Stored recipient unavailable or suppressed; contact details were not restored'}, key=key)
            return {'review': True}
        recipient = next((a for a in notification.get('sender_addresses', []) if valid_email(a) and email_identity(a) == email_identity(expected)), None)
    if not message or not recipient:
        event(db, 'ambiguous_feedback', data={'reason': 'No exact application Message-ID and recipient match'}, key=key)
        return {'review': True}
    address = db.get(Address, message.address_id)
    if not address.email or not valid_email(recipient) or email_identity(recipient) != email_identity(address.email):
        event(db, 'ambiguous_feedback', data={'reason': 'Recipient mismatch'}, key=key)
        return {'review': True}
    contact = db.get(Contact, message.contact_id)
    kind = notification.get('kind')
    enhanced = notification.get('enhanced_code') or notification.get('status')
    if kind == 'dsn':
        kind = 'hard_bounce' if notification.get('permanent_invalid') else 'temporary_failure' if str(enhanced).startswith('4.') else 'delivered' if notification.get('classification') == 'delivered' else 'delivery_review'
    # Mailbox authentication authenticates our access, not an arbitrary message
    # inside it. Unauthenticated/forged DSNs require review, never suppression.
    if kind in ('hard_bounce', 'delivered') and not notification.get('notification_authenticated'):
        event(db, 'ambiguous_feedback', contact.id, message.id, {'reason': 'Matched notification lacks trusted provider authentication; human review required', 'status': enhanced}, key=key)
        return {'review': True}
    if kind == 'hard_bounce' and enhanced in ('5.1.1', '5.1.3', '5.1.6'):
        message.delivery_status = 'bounced'; stop_contact(db, contact, 'invalid_email', 'Email does not work')
    elif kind == 'temporary_failure':
        message.delivery_status = 'temporary_failure'
        # A delayed DSN after acceptance must never resubmit an accepted message.
    elif kind == 'delivered':
        message.delivery_status = 'delivered'
    elif kind == 'human_reply':
        cancelled_pending = stop_contact(db, contact, 'human_reply', 'Human reply received; follow-ups paused pending review', record_event=False)
    elif kind == 'auto_reply':
        event(db, 'auto_reply', contact.id, message.id, {'note': 'Automatic reply; not a bounce'}, key=key)
        return {'ok': True}
    else:
        message.delivery_status = 'needs_review'
    message.last_error = {k: notification.get(k) for k in ('kind', 'smtp_code', 'enhanced_code', 'diagnostic')}
    message.last_error['enhanced_code'] = enhanced
    event_data = dict(message.last_error)
    if kind == 'human_reply':
        event_data.update(cancelled_pending=cancelled_pending, reason='Human reply received; follow-ups paused pending review',
                          matched_application_message_id=message.message_id)
        incoming_id = notification.get('notification_message_id')
        if isinstance(incoming_id, str) and len(incoming_id) <= 512 and not any(ord(c) < 32 or ord(c) == 127 for c in incoming_id):
            event_data['notification_message_id'] = incoming_id
    event(db, kind or 'ambiguous_feedback', contact.id, message.id, event_data, key=key)
    return {'ok': True}


def export_address_state(db, company_id, person, email, *, dashboard_rows=None):
    pid = person.get('person_id')
    contact = db.scalar(select(Contact).where(Contact.company_id == company_id, Contact.person_id == pid)) if pid else None
    result = {'generate': False if email and person.get('email_classification') == 'publicly_attributed_work_email' and person.get('email_source_url') and person.get('collected') else None,
              'email_status': person.get('email_classification') or 'unknown', 'sent_count': 0, 'do_not_contact': False,
              'reason': 'No sends recorded in CompanyScout; permission unknown', 'last_sent_at': None,
              'email_source_url': person.get('email_source_url') if email else None, 'role_source_url': person.get('position_source_url'),
              'outreach_state_at': now().isoformat(), 'outreach_version': VERSION, 'email': email, 'origin': 'published' if email else 'unknown',
              'kind': 'individual_business', 'pattern_evidence': {}, 'pattern_review': {}, 'email_publication_evidence': []}
    if contact:
        from .email_dashboard import load_dashboard, present_row
        if dashboard_rows is None:
            dashboard_rows = {row['id']: row for row in load_dashboard(db)[0]}
        dto = contact_dto(db, contact)
        # The legacy DTO's origin label is not a named-publication proof. Use
        # the same immutable, privacy-filtered read model as the dashboard.
        row = dashboard_rows.get(contact.id)
        shown = present_row(row) if row else {}
        result.update({k: shown.get(k) for k in ('email', 'generate', 'email_status', 'sent_count', 'do_not_contact', 'reason', 'email_source_url', 'role_source_url', 'origin', 'kind')})
        result.update(last_sent_at=dto.get('last_sent_at'),outreach_state_at=now().isoformat(),outreach_version=VERSION,
                      email_publication_evidence=copy.deepcopy(shown.get('email_evidence') or []))
        selected = next((a for a in row['_addresses'] if a.id == shown.get('address_id')),None) if row else None
        # Explicit current identity/email conflicts must not be concealed by a
        # historical publication fallback in the workbook.
        conflicts = (contact.data.get('person') or {}).get('conflicts') or []
        conflicted = any(isinstance(c,dict) and c.get('field') in ('email','person_identity','company_relationship','legal_identity','company_identity') for c in conflicts)
        shared = (row.get('_shared_publications') or []) if row else []
        target_email = email or shown.get('email')
        relevant_shared = [] if shown.get('generate') is False else [a for a in shared if target_email and a.email.casefold() == target_email.casefold()]
        result['publication_conflicted'] = bool(conflicted or relevant_shared)
        if result['publication_conflicted']:
            result['email_candidates'] = list(dict.fromkeys(a.email for a in relevant_shared if a.email))
            result.update(email=None,generate=None,origin='unknown',email_status='needs_verification',email_source_url=None,email_publication_evidence=[])
        if not row:
            result.update(email=None,generate=None,origin='unknown',kind='individual_business',email_status='suppressed',
                          sent_count=dto.get('sent_count'),do_not_contact=dto.get('do_not_contact'),reason=dto.get('reason'))
        if selected and selected.origin == 'generated_pattern':
            # Retained observations explain a suggestion; none is a direct
            # publication of this target person's proposed address.
            result['pattern_evidence'] = copy.deepcopy(selected.data)
            result['email_source_url'] = None
        result['pattern_review'] = copy.deepcopy(contact.data.get('pattern') or {})
        result['role_check'] = copy.deepcopy(contact.data.get('role_check'))
    # Operational evidence can retain a historical example of a subsequently
    # suppressed phone/email, including in nested contexts or encoded URLs.
    # Apply the existing global redaction policy to a copy at the export
    # boundary; do not change retained facts, delivery counters or DNC state.
    from .privacy import scrub, suppressed
    fingerprints = suppressed(db)
    if fingerprints:
        # The remaining DTO includes datetime objects and opaque counters. Only
        # these retained JSON contact/provenance fields can contain a literal.
        fields = ('email', 'email_source_url', 'role_source_url', 'reason', 'pattern_evidence', 'pattern_review','email_publication_evidence','email_candidates','role_check')
        retained = {key: result.get(key) for key in fields}
        result.update(scrub({'operational_export': retained}, fingerprints)['operational_export'])
    return result


def suppress_operational(db, company_id, email=None):
    """Called within existing privacy transaction. Retain only opaque history keys."""
    lock(db)
    query = select(Contact).where(Contact.company_id == company_id)
    if email is not None:
        query = select(Contact).where(Contact.id.in_(select(Address.contact_id).where(Address.email_key == email_key(email))))
    contacts = list(db.scalars(query))
    for contact in contacts:
        if email is not None and not any(a.email_key == email_key(email) for a in addresses(db, contact) if a.email):
            continue
        stop_contact(db, contact, 'suppressed', 'Contact suppressed')
        for address in addresses(db, contact):
            if email is None or address.email_key == email_key(email):
                address.email = ''; address.data = {'suppressed': True}; address.status = 'suppressed'
        for message in db.scalars(select(Message).where(Message.contact_id == contact.id)):
            message.frozen = {'suppressed': True}; message.last_error = {'suppressed': True}
        for entry in db.scalars(select(Event).where(Event.contact_id == contact.id)):
            entry.data = {'suppressed': True}
        if email is None:
            contact.data = {'suppressed': True}
        else:
            # Canonical person, pattern examples and review notes can all carry
            # copies of an address. Remove them too; retain only noncontact role
            # labels and the opaque identity/budget keys.
            contact.data = {k: v for k, v in contact.data.items() if k in ('name', 'company_name', 'position', 'person_source_url', 'role_source_url')}
    if email is not None:
        import re
        from urllib.parse import quote, unquote
        def redact(value):
            if isinstance(value, str):
                if email.casefold() in unquote(value).casefold():
                    return re.sub(re.escape(email), '[suppressed contact]', unquote(value), flags=re.I)
                return value
            if isinstance(value, dict): return {k: redact(v) for k, v in value.items()}
            if isinstance(value, list): return [redact(v) for v in value]
            return value
        # Pattern-supporting examples and manual notes can reference somebody
        # else's address; remove those copies too, not just scalar recipients.
        for contact in db.scalars(select(Contact)):
            contact.data = redact(contact.data)
        for address in db.scalars(select(Address)):
            address.data = redact(address.data)
        for entry in db.scalars(select(Event)):
            entry.data = redact(entry.data)
