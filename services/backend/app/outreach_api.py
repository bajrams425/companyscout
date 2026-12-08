"""Authenticated outreach administration and isolated public opt-out routes."""
import hashlib
from datetime import datetime
from urllib.parse import urlsplit
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, ConfigDict,StrictInt
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session
from .auth import authenticate
from .config import settings
from .db import get_db, Company, Export, now
from . import outreach as service

router = APIRouter(prefix='/api/outreach')


def admin(auth=Depends(authenticate)):
    if auth[0].username not in [x.strip() for x in settings.outreach_admin_users.split(',')]:
        raise HTTPException(403, 'Sender/outreach administration is restricted to configured administrators')
    return auth


class Body(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Sync(Body):
    run_id: str | None = None


class Review(Body):
    address_id: str
    status: str
    reference: str = Field(min_length=3, max_length=1500)
    notes: str = Field(default='', max_length=2500)
    collected: str | None = None


class Permission(Body):
    basis: str
    reference: str = Field(default='', max_length=1500)
    notes: str = Field(default='', max_length=2500)


class RoleCheck(Body):
    reference: str = Field(min_length=3, max_length=1500)
    notes: str = Field(default='', max_length=2500)
    role_checked_at: str
    status: str


class Block(Body):
    reason: str = Field(min_length=3, max_length=1000)


class PriorHistory(Body):
    sent_count: int = Field(ge=0, le=100000)
    reference: str = Field(min_length=3, max_length=1500)
    notes: str = Field(default='', max_length=2500)


class Toggle(Body):
    enabled: bool


class CampaignInput(Body):
    name: str = Field(min_length=1, max_length=160)
    templates: list[dict] = Field(min_length=1, max_length=3)
    contact_ids: list[str] = Field(default_factory=list, max_length=500)
    test_only: bool = True


class Enqueue(Body):
    review_token: str = Field(min_length=20, max_length=200)


class AddressInput(Body):
    email: str = Field(min_length=3, max_length=254)
    origin: str = 'user_provided'
    kind: str = 'individual_business'
    reference: str = Field(min_length=3, max_length=1500)


class Reconcile(Body):
    outcome: str
    reference: str = Field(min_length=3, max_length=1500)
    notes: str = Field(min_length=3, max_length=2500)


class FeedbackReview(Body):
    reference: str = Field(min_length=3, max_length=1500)
    notes: str = Field(min_length=3, max_length=2500)


class BlacklistInput(Body):
    contact_ids: list[str] = Field(default_factory=list,max_length=500)
    company_ids: list[str] = Field(default_factory=list,max_length=500)
    address_ids: list[str] = Field(default_factory=list,max_length=500)
    reason: str = Field(default='',max_length=1000)


class OfficeHours(Body):
    weekdays: list[StrictInt] = Field(min_length=1,max_length=7)
    start: str = Field(min_length=5,max_length=5)
    end: str = Field(min_length=5,max_length=5)
    timezone: str = Field(default='Europe/Berlin',max_length=100)


def get_contact(db, cid):
    contact = db.get(service.Contact, cid)
    if not contact or contact.data.get('suppressed'):
        raise HTTPException(404, 'Contact unavailable')
    return contact


def get_campaign(db, cid):
    campaign = db.get(service.Campaign, cid)
    if not campaign:
        raise HTTPException(404, 'Campaign unavailable')
    return campaign


@router.get('/status')
def status(auth=Depends(authenticate), db: Session = Depends(get_db)):
    row = service.sender(db)
    return {'paused': row.paused if row else True, 'emergency_stop': row.emergency_stop if row else True,
            'outbound_delivery_enabled':not bool(service.delivery_block_reason(row)),
            'automatic_delivery_enabled':settings.outreach_automatic_delivery_enabled is True,
            'mailbox_access_enabled':not bool(service.mailbox_block_reason(row)),
            'mailbox_disconnected':service.mailbox_disconnected(row),'delivery_disabled_reason':service.delivery_block_reason(row),
            'mode': 'controlled_prospects' if settings.outreach_enable_prospects else 'test_only',
            'prospect_sending_enabled': settings.outreach_enable_prospects, 'mailbox_configured': service.secret_status(row),
            'feedback_connected': bool(not service.mailbox_block_reason(row) and row.data.get('feedback_connected')), 'public_unsubscribe_ready': service.public_ready(row),
            'outreach_version': service.VERSION, 'counts': {'contacts': db.scalar(select(func.count()).select_from(service.Contact)),
            'accepted': db.scalar(select(func.count()).select_from(service.Message).where(service.Message.accepted_at != None))},
            'authorized_test': {'from': service.TEST_FROM, 'to': service.TEST_TO},
            'limitations': [*([service.delivery_block_reason(row)] if service.delivery_block_reason(row) else []),'Provider acceptance is not inbox delivery', 'No LinkedIn scraping or mailbox probing',
                            'Local unsubscribe links work only on this laptop' if not service.public_ready(row) else 'Public endpoint reachability is administrator-reviewed']}


@router.post('/contacts/sync')
def sync(body: Sync, auth=Depends(admin), db: Session = Depends(get_db)):
    count = service.sync_contacts(db, body.run_id)
    db.commit()
    return {'created': count, 'message': 'Only current retained person evidence copied; research snapshots unchanged'}


@router.get('/contacts')
def contacts(q: str = '', origin: str = '', kind: str = '', sent_count: int | None = None,
             eligibility: str = 'all', reason: str = '', offset: int = 0, limit: int = 50,
             view: str='published',sort: str='company',direction: str='asc',company_id: str='',
             role_scope: str='all',relevance: str='all',
             auth=Depends(authenticate), db: Session = Depends(get_db)):
    from .email_dashboard import query_contacts
    return query_contacts(db,view=view,q=q,sort=sort,direction=direction,offset=offset,limit=limit,company_id=company_id,
                          origin=origin,kind=kind,sent_count=sent_count,eligibility=eligibility,reason=reason,
                          role_scope=role_scope,relevance=relevance)


@router.get('/contacts/{cid}')
def contact_detail(cid: str, address_id: str|None=None, auth=Depends(authenticate), db: Session = Depends(get_db)):
    contact = get_contact(db, cid)
    history_scope=service.Event.contact_id.in_(service.component(db,contact))
    if contact.company_id:
        history_scope=or_(history_scope,service.Event.data['company_id'].as_string()==contact.company_id)
    history = [dict(id=e.id, kind=e.kind, created=e.created, data=e.data, message_id=e.message_id) for e in
               db.scalars(select(service.Event).where(history_scope).order_by(service.Event.created.desc()).limit(200))]
    from .email_dashboard import load_dashboard,present_row,redact_payload,detail_address
    rows,groups,metrics=load_dashboard(db)
    row=next((r for r in rows if r['id']==cid),None)
    dto=service.contact_dto(db,contact)
    if row:
        shown=present_row(row,address_id=address_id)
        selected=db.get(service.Address,shown['address_id']) if shown.get('address_id') else None
        shown['eligibility']=service.eligibility(db,contact,selected,test_only=bool(contact.data.get('authorized_self_test')))
        shown['do_not_contact']=shown['eligibility']['do_not_contact'];dto.update(shown)
    published_ids={a.id for a in row['_published']} if row else set()
    return redact_payload(db,{'contact': dto, 'addresses': [detail_address(a,contact,published_ids=published_ids,general_ids=row.get('_company_general_ids') if row else None) for a in service.addresses(db, contact)],
            'history': history, 'pattern': contact.data.get('pattern'),'company':groups.get(row['company_key']) if row else None})


@router.get('/dashboard')
def dashboard(auth=Depends(authenticate),db: Session=Depends(get_db)):
    from .email_dashboard import load_dashboard,in_view,VIEWS,OFFICE_HOURS,redact_payload
    rows,groups,metrics=load_dashboard(db);row=service.sender(db)
    return redact_payload(db,{'metrics':metrics,'view_counts':{view:sum(in_view(r,view) for r in rows) for view in VIEWS},
            'companies':list(groups.values()),'office_hours':copy_office_hours(row),'safety':sender_dto(row),
            'outreach_state_at':now(),'outreach_version':service.VERSION})


def copy_office_hours(row):
    from .email_dashboard import OFFICE_HOURS
    value=(row.data.get('office_hours') if row else None) or OFFICE_HOURS
    return {**value,'active':False,'future_only':True}


@router.get('/office-hours')
def office_hours(auth=Depends(authenticate),db: Session=Depends(get_db)):
    return copy_office_hours(service.sender(db))


@router.post('/office-hours')
def save_office_hours(body: OfficeHours,auth=Depends(admin),db: Session=Depends(get_db)):
    import re
    if len(set(body.weekdays))!=len(body.weekdays) or any(day<1 or day>7 for day in body.weekdays) or body.timezone!='Europe/Berlin':raise ValueError('Use distinct weekdays 1–7 and Europe/Berlin')
    if not all(re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',value) for value in (body.start,body.end)) or body.start>=body.end:raise ValueError('Use valid same-day start/end times with end after start')
    service.lock(db);row=service.sender(db,True)
    row.data={**row.data,'office_hours':body.model_dump()}
    service.event(db,'future_office_hours_updated',data={'actor':auth[0].id,'office_hours':body.model_dump(),'sending_activated':False})
    db.commit();return copy_office_hours(row)


@router.post('/blacklist')
def blacklist(body: BlacklistInput,auth=Depends(admin),db: Session=Depends(get_db)):
    from .email_dashboard import set_blacklists
    result=set_blacklists(db,**body.model_dump(),actor=auth[0].id);db.commit();return result


@router.post('/blacklist/remove')
def remove_blacklist(body: BlacklistInput,auth=Depends(admin),db: Session=Depends(get_db)):
    from .email_dashboard import set_blacklists
    result=set_blacklists(db,**body.model_dump(),actor=auth[0].id,remove=True);db.commit();return result


@router.post('/contacts/{cid}/generate')
def generate(cid: str, auth=Depends(admin), db: Session = Depends(get_db)):
    result = service.generate_suggestion(db, get_contact(db, cid)); db.commit()
    return result


@router.post('/contacts/{cid}/addresses')
def add_contact_address(cid: str, body: AddressInput, auth=Depends(admin), db: Session = Depends(get_db)):
    service.lock(db); contact = get_contact(db, cid)
    if body.origin not in ('user_provided', 'unknown') or body.kind not in ('individual_business', 'general_company', 'department'):
        raise ValueError('Imported addresses retain user-provided/unknown provenance; publication requires a separate source review')
    if contact.do_not_contact or db.scalar(select(service.Suppression.id).where(service.Suppression.fingerprint == service.fingerprint(body.email))):
        raise ValueError('Suppression overrides imports')
    row = service.add_address(db, contact, body.email, body.origin, body.kind, {'reference': body.reference, 'actor': auth[0].id})
    db.commit(); return service.address_dto(row)


@router.post('/contacts/{cid}/review')
def review(cid: str, body: Review, auth=Depends(admin), db: Session = Depends(get_db)):
    service.lock(db)
    contact = get_contact(db, cid); address = db.get(service.Address, body.address_id)
    if not address or address.contact_id != cid or contact.do_not_contact or service.suppressed_reason(db, contact, address):
        raise ValueError('Select an unsuppressed address belonging to this person')
    if body.status not in ('reviewed', 'rejected', 'published'):
        raise ValueError('Invalid review status')
    record = {**body.model_dump(), 'actor': auth[0].id, 'reviewed_at': now().isoformat()}
    if body.status == 'published':
        url = urlsplit(body.reference)
        if url.scheme not in ('http', 'https') or not url.hostname or not body.collected:
            raise ValueError('Published person-email association requires a public reference URL and actual collection date')
        datetime.fromisoformat(body.collected.replace('Z', '+00:00'))
        service.add_address(db, contact, address.email, 'published', evidence={'source_url': body.reference, 'collected': body.collected, 'review': record})
    elif body.status == 'reviewed':
        address.reviewed = True; address.status = 'attribution_reviewed_not_delivery_verified'
    else:
        address.status = 'rejected'; address.reviewed = False
        for message in db.scalars(select(service.Message).where(service.Message.address_id == address.id, service.Message.state.in_(('queued', 'deferred')))):
            message.state = 'cancelled'; message.reserved = False
    address.data = {**address.data, 'review': record}
    service.event(db, 'address_review', cid, data=record)
    db.commit(); return {'ok': True}


@router.post('/contacts/{cid}/permission')
def permission(cid: str, body: Permission, auth=Depends(admin), db: Session = Depends(get_db)):
    service.lock(db); contact = get_contact(db, cid)
    if body.basis not in ('unknown', 'express_consent', 'existing_customer_exception') or (body.basis != 'unknown' and not body.reference):
        raise ValueError('Record a reference for express consent or an applicable existing-customer exception')
    data = {**body.model_dump(), 'recorded_at': now().isoformat(), 'actor': auth[0].id}
    contact.data = {**contact.data, 'permission': data}; service.event(db, 'permission_recorded', cid, data=data)
    db.commit(); return {'ok': True, 'suppression_unchanged': contact.do_not_contact}


@router.post('/contacts/{cid}/role-check')
def role_check(cid: str, body: RoleCheck, auth=Depends(admin), db: Session = Depends(get_db)):
    service.lock(db); contact = get_contact(db, cid)
    if body.status not in ('current', 'former', 'uncertain'):
        raise ValueError('Unknown role-check state')
    datetime.fromisoformat(body.role_checked_at.replace('Z', '+00:00'))
    person=contact.data.get('person') or {}
    person=person if isinstance(person,dict) else {}
    # Bind the recorded check to the published position actually shown. A
    # later snapshot/title must not inherit a fresh review of another office.
    data = {**body.model_dump(), 'recorded_at': now().isoformat(), 'actor': auth[0].id, 'method': 'manual_user_review',
            'checked_title':person.get('title') or contact.data.get('position'),
            'checked_person_id':contact.person_id,'checked_company_id':contact.company_id}
    contact.data = {**contact.data, 'role_check': data}; service.event(db, 'manual_role_check', cid, data=data)
    db.commit(); return {'ok': True, 'note': 'Human source review; no automated LinkedIn or registry verification'}


@router.post('/contacts/{cid}/block')
def block(cid: str, body: Block, auth=Depends(admin), db: Session = Depends(get_db)):
    from .email_dashboard import set_blacklists
    result=set_blacklists(db,contact_ids=[cid],reason=body.reason,actor=auth[0].id);db.commit();return result


@router.post('/contacts/{cid}/history/import')
def import_history(cid: str, body: PriorHistory, auth=Depends(admin), db: Session = Depends(get_db)):
    service.lock(db); contact = get_contact(db, cid)
    # An explicit external prior count is a floor. Reimports cannot lower it or
    # double-add the same historical baseline.
    contact.prior_sent_count = max(contact.prior_sent_count, body.sent_count)
    service.event(db, 'prior_history_import', cid, data={**body.model_dump(), 'actor': auth[0].id})
    db.commit(); return service.contact_dto(db, contact)


def sender_dto(row):
    return {'config': row.config if row else {'from_email': service.TEST_FROM, 'transport': 'graph', 'followup_days': 7, 'daily_limit': 20, 'unsubscribe_base_url': settings.app_origin},
            'connection_status': 'disconnected' if service.mailbox_block_reason(row) else (row.data.get('connection_status') if row else None) or 'not_configured',
            'feedback_status': 'disconnected' if service.mailbox_block_reason(row) else (row.data.get('feedback_status') if row else None) or 'not_connected',
            'outbound_delivery_enabled':not bool(service.delivery_block_reason(row)),
            'automatic_delivery_enabled':settings.outreach_automatic_delivery_enabled is True,
            'mailbox_access_enabled':not bool(service.mailbox_block_reason(row)),
            'mailbox_disconnected':service.mailbox_disconnected(row),'delivery_disabled_reason':service.delivery_block_reason(row),
            'secrets_configured': service.secret_status(row), 'paused': row.paused if row else True,
            'emergency_stop':row.emergency_stop if row else True,'manual_sending_enabled':not bool(service.delivery_block_reason(row)),
            'test_recipient_override':service.TEST_TO,'office_hours':copy_office_hours(row),
            'one_click_enabled': service.one_click_ready(row), 'setup_required': not service.secret_status(row),
            'secret_directory': str(settings.outreach_secrets_dir), 'documentation': 'docs/EMAIL_GENERATION_AND_OUTREACH.md'}


@router.get('/sender')
def get_sender(auth=Depends(admin), db: Session = Depends(get_db)):
    return sender_dto(service.sender(db))


SENDER_FIELDS = {'transport', 'from_email', 'username', 'smtp_host', 'smtp_port', 'smtp_security', 'smtp_auth_mode',
                 'imap_host', 'imap_port', 'imap_security', 'imap_auth_mode', 'imap_folder', 'folder',
                 'oauth_tenant', 'oauth_client_id', 'tenant_id', 'client_id', 'feedback_folder_id', 'graph_feedback_folder_id',
                 'unsubscribe_base_url', 'followup_days', 'daily_limit', 'authorized_from', 'alias_authorization',
                 'public_endpoint_verified', 'dkim_headers_verified', 'enable_one_click', 'imap_username', 'graph_folder_id'}


@router.post('/sender/save')
async def save_sender(request: Request, auth=Depends(admin), db: Session = Depends(get_db)):
    body = await request.json()
    if isinstance(body, dict) and set(body) == {'config'}: body = body['config']
    if not isinstance(body, dict) or set(body) - SENDER_FIELDS:
        raise ValueError('Only non-secret sender settings are accepted; use encrypted local secret files for credentials')
    for key in ('public_endpoint_verified', 'dkim_headers_verified', 'enable_one_click'):
        if key in body and type(body[key]) is not bool:
            raise ValueError('Endpoint/signing confirmations must be actual booleans')
    for key in ('smtp_port', 'imap_port', 'followup_days', 'daily_limit'):
        if key in body and type(body[key]) is not int:
            raise ValueError('Ports, limits and follow-up intervals must be integers')
    for key, value in body.items():
        if key not in ('authorized_from', 'public_endpoint_verified', 'dkim_headers_verified', 'enable_one_click', 'smtp_port', 'imap_port', 'followup_days', 'daily_limit'):
            if not isinstance(value, str) or len(value) > 1500 or any(ord(c) < 32 for c in value):
                raise ValueError('Use bounded non-secret text settings')
    if 'authorized_from' in body:
        aliases = body['authorized_from']
        allowed = {'address', 'authorization_reference', 'reviewed_at', 'reviewed_by'}
        if not isinstance(aliases, list) or len(aliases) > 10 or any(not isinstance(a, dict) or set(a) != allowed or any(not isinstance(v, str) or len(v) > 1500 for v in a.values()) for a in aliases):
            raise ValueError('Send-as authorization accepts only address, authorization_reference, reviewed_at and reviewed_by')
        for alias in aliases: service.email_identity(alias['address'])
    service.lock(db); row = service.sender(db, True); config = {**row.config, **body}
    config['transport'] = 'graph' if config.get('transport') in ('graph', 'microsoft_graph') else config.get('transport')
    if config['transport'] not in ('graph', 'smtp'): raise ValueError('Unsupported transport; no mocked connections')
    service.email_identity(config.get('from_email', ''))
    if not settings.outreach_enable_prospects and config['from_email'] != service.TEST_FROM:
        raise ValueError('Only the authorized self-test sender is enabled')
    if not 1 <= int(config.get('followup_days', 7)) <= 90 or not 1 <= int(config.get('daily_limit', 20)) <= 200:
        raise ValueError('Follow-up interval must be 1–90 days and daily limit 1–200')
    if config['transport'] == 'smtp' and config.get('smtp_security') not in ('tls', 'starttls'):
        raise ValueError('Authenticated SMTP requires TLS or STARTTLS')
    if config['transport'] == 'smtp' and int(config.get('smtp_port', 587)) not in (465, 587):
        raise ValueError('Use the mailbox provider authenticated submission port (465 or 587)')
    for original, canonical in [('tenant_id', 'oauth_tenant'), ('client_id', 'oauth_client_id'), ('feedback_folder_id', 'graph_folder_id'), ('graph_feedback_folder_id', 'graph_folder_id'), ('folder', 'imap_folder')]:
        if original in config: config[canonical] = config.pop(original)
    if config.get('smtp_auth_mode') == 'oauth2': config['smtp_auth_mode'] = 'xoauth2'
    if config.get('imap_auth_mode') == 'oauth2': config['imap_auth_mode'] = 'xoauth2'
    url = urlsplit(config.get('unsubscribe_base_url', settings.app_origin))
    if url.scheme not in ('http', 'https') or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ValueError('Use a trusted unsubscribe origin without credentials, query or fragment')
    if url.scheme != 'https' and url.hostname not in ('localhost', '127.0.0.1', '::1'):
        raise ValueError('Only the exact local self-test may use HTTP')
    config['unsubscribe_base_url'] = config.get('unsubscribe_base_url', settings.app_origin).rstrip('/')
    if config.get('alias_authorization'):
        config['authorized_from'] = [{'address': config['from_email'], 'authorization_reference': config['alias_authorization'],
                                      'reviewed_at': now().isoformat(), 'reviewed_by': auth[0].id}]
    row.config = config; row.paused = True
    row.data = {**row.data,'mailbox_disconnected':service.mailbox_disconnected(row), 'connection_verified': False, 'feedback_connected': False, 'connection_status': 'settings_changed_retest_required', 'feedback_status': 'not_connected'}
    service.event(db, 'sender_settings_changed', data={'actor': auth[0].id, 'credential_values_stored': False})
    db.commit(); return sender_dto(row)


@router.post('/sender/test')
def test_sender(auth=Depends(admin), db: Session = Depends(get_db)):
    from .mail_transport import test_connection
    row = service.sender(db, True)
    if service.mailbox_block_reason(row):
        return {'ok':False,'status':'disconnected','detail':service.mailbox_block_reason(row)+'; a new explicit user instruction is required before reconnecting'}
    if not service.secret_status(row):
        return {'ok': False, 'status': 'not_configured', 'detail': 'Connect Microsoft 365 using the local encrypted OAuth flow; never paste credentials into chat'}
    try:
        result = test_connection(service.transport_config(row))
    except Exception:
        result = {'ok': False, 'status': 'connection_failed', 'diagnostic': 'Connection/authentication failed; check local provider settings without logging secrets'}
    success = bool(result.get('ok') or result.get('connected') or result.get('status') in ('connected', 'authenticated'))
    row.data = {**row.data, 'connection_verified': success, 'connection_status': 'connected' if success else 'connection_failed',
                'connection_tested_at': now().isoformat(), 'connection_result': result}
    db.commit(); return {'ok': success, **result}


@router.post('/sender/feedback-test')
def feedback_test(auth=Depends(admin), db: Session = Depends(get_db)):
    from .mail_transport import fetch_feedback
    row = service.sender(db, True)
    if service.mailbox_block_reason(row):
        return {'ok':False,'status':'disconnected','detail':service.mailbox_block_reason(row)+'; mailbox reads and token refresh are disabled'}
    if not service.secret_status(row): return {'ok': False, 'status': 'not_configured'}
    try:
        result = fetch_feedback(service.transport_config(row), after_uid=row.data.get('feedback_uid', 0), limit=50,
                                expected_uidvalidity=row.data.get('feedback_uidvalidity'))
    except Exception:
        row.data = {**row.data, 'feedback_connected': False, 'feedback_status': 'connection_failed'}
        db.commit(); return {'ok': False, 'status': 'connection_failed', 'detail': 'Dedicated feedback folder/authentication is not configured'}
    processed = [service.apply_feedback(db, item, source='configured_mailbox') for item in result.get('events', [])]
    connected = bool(result.get('connected') or result.get('ok'))
    row.data = {**row.data, 'feedback_connected': connected, 'feedback_status': 'connected_no_live_event_verified' if not processed else 'connected_events_processed',
                'feedback_uid': result.get('last_uid', 0), 'feedback_tested_at': now().isoformat(), 'feedback_uidvalidity': result.get('uidvalidity')}
    db.commit()
    if connected: service.schedule_feedback()
    return {'ok': connected, 'events_processed': len(processed), 'results': processed, 'note': 'Mailbox connectivity is distinct from observing a real matched delivery event'}


@router.post('/sender/pause')
def pause_sender(auth=Depends(admin), db: Session = Depends(get_db)):
    service.lock(db); row = service.sender(db, True); row.paused = True; db.commit(); return {'ok': True}


@router.post('/sender/resume')
def resume_sender(auth=Depends(admin), db: Session = Depends(get_db)):
    service.lock(db); row = service.sender(db, True)
    if service.delivery_block_reason(row):raise ValueError(service.delivery_block_reason(row)+'; resuming requires new explicit user authorization')
    if row.emergency_stop or not row.data.get('connection_verified') or not service.secret_status(row):
        raise ValueError('Clear emergency stop and configure/test the sender before resuming')
    row.paused = False; db.commit(); service.recover_outreach(); return {'ok': True}


@router.post('/emergency-stop')
def emergency_stop(body: Toggle, auth=Depends(admin), db: Session = Depends(get_db)):
    service.lock(db); row = service.sender(db, True)
    if not body.enabled and service.delivery_block_reason(row):raise ValueError(service.delivery_block_reason(row)+'; emergency stop cannot be cleared while delivery is locked')
    row.emergency_stop = body.enabled; row.paused = True
    service.event(db, 'emergency_stop', data={'enabled': body.enabled, 'actor': auth[0].id}); db.commit()
    return {'ok': True, 'paused': True}


@router.get('/campaigns')
def campaigns(auth=Depends(authenticate), db: Session = Depends(get_db)):
    return [service.campaign_dto(c) for c in db.scalars(select(service.Campaign).order_by(service.Campaign.created.desc()))]


def validate_campaign(body):
    for template in body.templates:
        if set(template) - {'subject', 'text'} or not isinstance(template.get('subject'), str) or not isinstance(template.get('text'), str):
            raise ValueError('Each template needs a subject and plain text body')
        if not template['subject'].strip() or len(template['subject']) > 240 or any(c in template['subject'] for c in '\r\n') or len(template['text']) > 20000:
            raise ValueError('Invalid message template')
    if len(set(body.contact_ids)) != len(body.contact_ids): raise ValueError('Duplicate contact identifiers')


@router.post('/campaigns')
def create_campaign(body: CampaignInput, auth=Depends(admin), db: Session = Depends(get_db)):
    validate_campaign(body)
    row = service.Campaign(**body.model_dump()); db.add(row); db.commit(); return service.campaign_dto(row)


@router.get('/campaigns/{cid}')
def campaign(cid: str, auth=Depends(authenticate), db: Session = Depends(get_db)):
    row = get_campaign(db, cid)
    history = [{'id': m.id, 'contact_id': m.contact_id, 'step': m.step, 'state': m.state, 'message_id': m.message_id,
                'accepted_at': m.accepted_at, 'delivery_status': m.delivery_status, 'last_error': m.last_error, 'created': m.created} for m in
               db.scalars(select(service.Message).where(service.Message.campaign_id == cid).order_by(service.Message.created.desc()))]
    return {**service.campaign_dto(row), 'history': history}


@router.patch('/campaigns/{cid}')
def update_campaign(cid: str, body: CampaignInput, auth=Depends(admin), db: Session = Depends(get_db)):
    service.lock(db); row = get_campaign(db, cid); validate_campaign(body)
    row.name = body.name; row.templates = body.templates; row.contact_ids = body.contact_ids; row.test_only = body.test_only
    row.data = {**row.data, 'preview': {}}
    db.commit(); return service.campaign_dto(row)


@router.post('/campaigns/{cid}/preview')
def preview(cid: str, auth=Depends(admin), db: Session = Depends(get_db)):
    result = service.render_preview(db, get_campaign(db, cid)); db.commit(); return result


@router.post('/campaigns/{cid}/enqueue')
def enqueue(cid: str, body: Enqueue, auth=Depends(admin), db: Session = Depends(get_db)):
    result = service.enqueue_reviewed(db, get_campaign(db, cid), body.review_token); db.commit()
    service.dispatch(result['queued']); return result


@router.post('/campaigns/{cid}/pause')
def pause_campaign(cid: str, auth=Depends(admin), db: Session = Depends(get_db)):
    service.lock(db); get_campaign(db, cid).state = 'paused'; db.commit(); return {'ok': True}


@router.post('/campaigns/{cid}/resume')
def resume_campaign(cid: str, auth=Depends(admin), db: Session = Depends(get_db)):
    service.lock(db)
    if service.delivery_block_reason(service.sender(db)):raise ValueError(service.delivery_block_reason(service.sender(db))+'; campaign delivery remains disabled')
    get_campaign(db, cid).state = 'active'; db.commit(); service.recover_outreach(); return {'ok': True}


@router.post('/test/prepare')
def prepare_test(auth=Depends(admin), db: Session = Depends(get_db)):
    result = service.test_prepare(db); db.commit(); return result


@router.post('/messages/{mid}/reconcile')
def reconcile(mid: str, body: Reconcile, auth=Depends(admin), db: Session = Depends(get_db)):
    service.lock(db); message = db.get(service.Message, mid)
    if not message or message.state != 'unknown_outcome' or body.outcome not in ('accepted', 'not_accepted'):
        raise ValueError('Only an unknown submission can be reconciled using provider evidence')
    message.state = 'accepted' if body.outcome == 'accepted' else 'rejected'
    message.reserved = False
    if body.outcome == 'accepted': message.accepted_at = message.accepted_at or now()
    service.event(db, 'manual_submission_reconciliation', message.contact_id, mid,
                  {**body.model_dump(), 'actor': auth[0].id, 'note': 'Human-reviewed provider evidence; no automatic resubmission'})
    db.commit(); return {'ok': True, 'state': message.state, 'delivery_status': message.delivery_status}


@router.post('/messages/{mid}/cancel')
def cancel_message(mid: str, auth=Depends(admin), db: Session = Depends(get_db)):
    service.lock(db); message = db.get(service.Message, mid)
    if not message or message.state not in ('draft', 'queued', 'deferred'):
        raise ValueError('Only a message not handed to the provider can be cancelled')
    message.state = 'cancelled'; message.reserved = False
    service.event(db, 'message_cancelled', message.contact_id, mid, {'actor': auth[0].id})
    db.commit(); return {'ok': True, 'note': 'Create and review a new campaign draft; the cancelled frozen message remains in history'}


@router.post('/feedback/{eid}/confirm-invalid')
def confirm_invalid_feedback(eid: str, body: FeedbackReview, auth=Depends(admin), db: Session = Depends(get_db)):
    service.lock(db); entry = db.get(service.Event, eid)
    if not entry or entry.kind != 'ambiguous_feedback' or not entry.message_id or entry.data.get('status') not in ('5.1.1', '5.1.3', '5.1.6'):
        raise ValueError('Only an exactly matched invalid-recipient report can be confirmed using provider evidence')
    message = db.get(service.Message, entry.message_id)
    if not message or message.contact_id != entry.contact_id:
        raise ValueError('The report does not match an application message and contact')
    service.stop_contact(db, get_contact(db, entry.contact_id), 'invalid_email', 'Email does not work')
    message.delivery_status = 'bounced'
    if not entry.data.get('human_review'):
        entry.data = {**entry.data, 'human_review': {**body.model_dump(), 'actor': auth[0].id, 'reviewed_at': now().isoformat()}}
        service.event(db, 'hard_bounce_human_confirmed', entry.contact_id, message.id,
                      {'status': entry.data['status'], 'reference': body.reference, 'notes': body.notes, 'actor': auth[0].id}, key='confirmed-invalid:' + entry.id)
    db.commit(); return {'ok': True, 'sent_count': service.budget(db, get_contact(db, entry.contact_id))['sent_count'],
                         'note': 'Human-reviewed provider evidence; historical accepted submissions are unchanged'}


@router.get('/unsubscribe/{token}')
def unsubscribe_info(token: str, db: Session = Depends(get_db)):
    contact, address = service.token_contact(db, token)
    return {'question': 'Stop receiving offers from us?', 'unsubscribed': contact.reason_code == 'unsubscribed',
            'message': 'No change is made until you confirm. This applies to future CompanyScout offers from this business.'}


@router.post('/unsubscribe/{token}')
def confirm_unsubscribe(token: str, db: Session = Depends(get_db)):
    result = service.unsubscribe(db, token); db.commit(); return result


@router.post('/one-click/{token}')
async def one_click(token: str, request: Request, db: Session = Depends(get_db)):
    if not service.one_click_ready(service.sender(db)):
        raise HTTPException(409, 'One-click headers are disabled until public HTTPS and DKIM/header signing are verified')
    if (await request.body()) != b'List-Unsubscribe=One-Click':
        raise ValueError('Expected RFC 8058 List-Unsubscribe=One-Click POST')
    result = service.unsubscribe(db, token); db.commit(); return result
