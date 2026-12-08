"""Recorded-contact dashboard and reversible operational blocks. No transport."""
from collections import defaultdict
from datetime import datetime,timezone
from types import SimpleNamespace
import copy
import re
from sqlalchemy import select,func
from .db import (Company,now,OutreachContact as Contact,OutreachAddress as Address,
                 OutreachCampaign as Campaign,OutreachMessage as Message,OutreachEvent as Event,OutreachBlacklist as Blacklist)
from .decision_makers import valid_email,category_for,person_key
from .email_suggestions import email_provenance,_kind,_affiliation,_date as _proof_date,_source as _proof_source,effective_role_person
from .quality import GENERAL,RESTRICTED

VIEWS=('published','generated','missing','all','new','contacted','replied','blacklisted','unsubscribed','company_limit','failed','review')
SORTS=('company','person','production_sent_count','company_production_sent_count','last_contact_at','created','status','priority','relevance')
ROLE_SCOPES=('all','decision_makers','executive_leadership','department_leadership','relevant_manager')
RELEVANCE_FILTERS=('all','matched','high','relevant','global','not_relevant','unknown')
ROLE_FIELDS=('role_category','normalized_role','normalized_roles','priority','business_profile_relevance',
             'is_decision_maker','is_relevant_decision_maker','role_ranking_version')
OFFICE_HOURS={'weekdays':[1,2,3,4,5],'start':'09:00','end':'17:00','timezone':'Europe/Berlin'}


def blacklist_dto(row):
    return {key:getattr(row,key) for key in ('id','scope','company_id','contact_id','address_id','active','reason','created','updated','removed_at','removal_reason')}


def matching_blacklists(contact,address,rows):
    matches=[]
    for row in rows:
        if not row.active:continue
        if (row.scope=='company' and contact.company_id and row.company_id==contact.company_id) or (row.scope=='contact' and row.target_key==contact.identity_key) or (row.scope=='email' and address and row.target_key==address.email_key):
            matches.append(blacklist_dto(row))
    # Existing objections remain protected until an explicitly audited removal.
    if contact.do_not_contact and contact.reason_code=='manual_objection' and not any(r.scope=='contact' and r.target_key==contact.identity_key for r in rows):
        matches.append({'id':'legacy:'+contact.id,'scope':'contact','contact_id':contact.id,'company_id':contact.company_id,
                        'address_id':None,'active':True,'reason':contact.reason,'created':contact.stopped_at,'updated':contact.stopped_at,
                        'removed_at':None,'removal_reason':None,'legacy':True})
    return matches


def blacklists_for(db,contact,address=None):
    return matching_blacklists(contact,address,list(db.scalars(select(Blacklist))))


def set_blacklists(db,*,contact_ids=(),company_ids=(),address_ids=(),reason='',actor=None,remove=False):
    from . import outreach as service
    service.lock(db)
    if not remove and not 3<=len(reason.strip())<=1000:raise ValueError('Record a blacklist reason of 3–1000 characters')
    if len(reason)>1000 or len(contact_ids)+len(company_ids)+len(address_ids)>500:raise ValueError('Bounded blacklist selection/reason required')
    if not contact_ids and not company_ids and not address_ids:raise ValueError('Select a company, contact or email address')
    targets=[]
    for cid in set(company_ids):
        company=db.get(Company,cid)
        if not company or company.suppressed:raise ValueError('Select an available company')
        targets.append(('company',company.id,company.id,None,None))
    for cid in set(contact_ids):
        contact=db.get(Contact,cid)
        if not contact or contact.data.get('suppressed'):raise ValueError('Select an available contact')
        targets.append(('contact',contact.identity_key,contact.company_id,contact.id,None))
    for aid in set(address_ids):
        address=db.get(Address,aid)
        if not address or not address.email:raise ValueError('Select an available recorded email')
        contact=db.get(Contact,address.contact_id)
        if not contact or contact.data.get('suppressed'):raise ValueError('Select an available contact')
        targets.append(('email',address.email_key,contact.company_id,contact.id,address.id))
    changed=[]
    for scope,key,company_id,contact_id,address_id in targets:
        row=db.scalar(select(Blacklist).where(Blacklist.scope==scope,Blacklist.target_key==key))
        if not row:
            row=Blacklist(scope=scope,target_key=key,company_id=company_id,contact_id=contact_id,address_id=address_id,
                          reason=reason.strip() or 'Removed legacy manual objection',created_by=actor,active=not remove)
            db.add(row);db.flush()
        row.active=not remove;row.updated=now()
        if remove:
            row.removed_at=now();row.removed_by=actor;row.removal_reason=reason.strip() or 'Manual blacklist removed'
            if scope=='contact':
                contact=db.get(Contact,contact_id)
                # Never clear an unsubscribe, reply stop, invalid-address stop,
                # or any other durable objection when removing a manual block.
                if contact.do_not_contact and contact.reason_code=='manual_objection':
                    peers=service.component(db,contact)
                    protected=db.scalar(select(Event.id).where(Event.contact_id.in_(peers),Event.kind.in_(('unsubscribed','human_reply','invalid_email','suppressed'))).limit(1))
                    if not protected:
                        contact.do_not_contact=False;contact.reason_code=None;contact.reason=None;contact.stopped_at=None
        else:
            row.reason=reason.strip();row.removed_at=None;row.removed_by=None;row.removal_reason=None
            affected=select(Contact.id)
            if scope=='company':affected=affected.where(Contact.company_id==company_id)
            elif scope=='contact':affected=affected.where(Contact.identity_key==key)
            else:affected=affected.where(Contact.id.in_(select(Address.contact_id).where(Address.email_key==key)))
            query=select(Message).where(Message.contact_id.in_(affected),Message.state.in_(('draft','queued','deferred')),Message.accepted_at==None)
            if scope=='email':query=query.where(Message.address_id.in_(select(Address.id).where(Address.email_key==key)))
            for message in db.scalars(query):
                message.state='cancelled';message.reserved=False;message.next_attempt=None
                message.last_error={'reason_code':'manual_blacklist','diagnostic':row.reason}
        service.event(db,'manual_blacklist_removed' if remove else 'manual_blacklist_added',contact_id,
                      data={'blacklist_id':row.id,'scope':scope,'company_id':company_id,'reason':reason,'actor':actor})
        changed.append(blacklist_dto(row))
    return {'ok':True,'blacklists':changed,'unsubscribe_unchanged':True,'sending_enabled':False}


def message_mode(message,campaign,contact):
    frozen=message.frozen if isinstance(message.frozen,dict) else {}
    if contact.data.get('authorized_self_test') is True or frozen.get('test_mode') is True or (campaign and campaign.test_only is True):return 'test'
    if frozen.get('test_mode') is False and campaign and campaign.test_only is False:return 'production'
    return 'unknown'


def foreign_person_proof_scope(person,contact,proofs,fields=None):
    """An explicit foreign proof scope is contradictory, not missing metadata.

    Unscoped legacy named-email proofs remain usable without a job-title proof.
    Ordinary company/organisation facts unrelated to this person are ignored.
    """
    fields=fields or {'roles','roles.email','published_contact_candidate','manual_role_check'}
    for proof in proofs:
        if not isinstance(proof,dict) or proof.get('field') not in fields:continue
        value=proof.get('value') if isinstance(proof.get('value'),dict) else {}
        if proof.get('field')=='roles' and value.get('name') and person_key(value['name'])!=person_key(person.get('name')):continue
        for field,expected in (('company_id',contact.company_id),('person_id',contact.person_id)):
            if any(scope not in (None,'',expected) for scope in (proof.get(field),value.get(field))):return True
    return False


def publication_provenance(address,contact,*,company_data=None):
    if address.origin!='published' or address.kind!='individual_business' or address.status in ('rejected','suppressed') or not valid_email(address.email) or _kind(address.email,address.kind)!='individual_business':return None
    from .decision_makers import company_general_mailbox_proofs
    if address.email.casefold() in company_general_mailbox_proofs(company_data):return None
    person=contact.data.get('person') or {}
    if not isinstance(person,dict) or not person.get('name') or person.get('conflicts') and any(not isinstance(c,dict) or c.get('field')!='phone' for c in person['conflicts']):return None
    if person.get('company_id') not in (None,contact.company_id) or person.get('person_id') not in (None,contact.person_id):return None
    if person_key(person.get('name'))!=person_key(contact.data.get('name')):return None
    proofs=[p for p in person.get('evidence') or [] if isinstance(p,dict)]
    proofs.extend(p for p in address.data.get('proofs',[]) if isinstance(p,dict))
    if foreign_person_proof_scope(person,contact,proofs):return None
    provenance=email_provenance({'email':address.email,'origin':address.origin,'kind':address.kind,'evidence':proofs},person)
    return provenance if provenance['origin']=='published' and provenance['kind']=='individual_business' and provenance['evidence'] else None


def published_address(address,contact,*,company_data=None):
    return bool(publication_provenance(address,contact,company_data=company_data))


def detail_address(address,contact,*,published_ids=None,general_ids=None):
    from .outreach import address_dto
    result=address_dto(address)
    result['stored_origin']=address.origin
    provenance=publication_provenance(address,contact) if published_ids is None or address.id in published_ids else None
    if general_ids is not None and address.id in general_ids:
        result.update(stored_kind=address.kind,kind='general_company',generate=None,
                      email_status='generic_company_email',individual_association=False)
    elif result['kind'] in ('general_company','department'):
        result.update(generate=None,email_status='generic_company_email' if result['kind']=='general_company' else 'department_email',individual_association=False)
    elif provenance:
        result.update(generate=False,origin='published',email_status='publicly_attributed_work_email',
                      source_url=provenance['source_url'],collected=provenance['collected_at'],publication_provenance=provenance,individual_association=True)
    elif address.origin=='generated_pattern':
        result.update(generate=True,email_status='generated_unverified',source_url=None,individual_association=False)
    else:
        result.update(generate=None,origin='unknown' if address.origin=='published' else address.origin,
                      email_status='needs_verification' if address.email else 'not_found',source_url=None,individual_association=False)
    return result


def conflicting_publication_keys(contacts,addresses):
    """One company mailbox is not an individual address for distinct people.

    Duplicate aliases of one stable person retain their publication. Company
    identities remain separate even when they share a website/email domain.
    """
    contact_map={c.id:c for c in contacts};owners=defaultdict(set)
    for address in addresses:
        contact=contact_map.get(address.contact_id)
        if not contact or not contact.company_id or not published_address(address,contact):continue
        person=contact.data.get('person') or {}
        identity=('id',contact.person_id) if contact.person_id else ('name',person_key(person.get('name') or contact.data.get('name')))
        owners[(contact.company_id,address.email_key)].add(identity)
    return {key for key,people in owners.items() if len(people)>1}


def pattern_people_without_shared_publications(people,company_id,contacts,addresses):
    from .outreach import email_key
    conflicts=conflicting_publication_keys(contacts,addresses)
    result=[]
    for person in people:
        person=copy.deepcopy(person)
        if valid_email(person.get('email')) and (company_id,email_key(person['email'])) in conflicts:
            person['email_candidates']=list(dict.fromkeys([*(person.get('email_candidates') or []),person['email']]))
            person['email']=None;person['email_source_url']=None;person['email_classification']='needs_verification'
            person['conflicts']=[*(person.get('conflicts') or []),{'field':'email','context':'The same published mailbox has distinct recorded person identities at this company; it cannot establish an individual naming convention.'}]
        result.append(person)
    return result


def _date(value):
    if not value:return None
    if isinstance(value,datetime):return value.replace(tzinfo=value.tzinfo or timezone.utc)
    try:
        parsed=datetime.fromisoformat(value.replace('Z','+00:00'));return parsed.replace(tzinfo=parsed.tzinfo or timezone.utc)
    except (ValueError,TypeError,AttributeError):return None


def _status(row,blacklisted):
    if row['unsubscribed']:return 'unsubscribed','Unsubscribed'
    if blacklisted:return 'blacklisted','Blacklisted'
    if row['failed_delivery']:return 'failed','Delivery failed'
    if row['budget_limited']:return 'limit_reached','Limit reached'
    if row['production_replied']:return 'replied','Replied'
    if row['production_sent_count']>0:return 'awaiting_reply','Awaiting reply'
    if row['generated_suggestion'] and not row['published_individual']:return 'generated_review','Generated — review'
    if row['needs_review']:return 'needs_review','Needs review'
    if not row['published_individual']:return 'no_email','No email'
    return 'sending_disabled','Sending disabled'


def redact_payload(db,payload):
    """Present a privacy-safe copy without erasing operational ledger facts."""
    from .privacy import scrub,suppressed
    from fastapi.encoders import jsonable_encoder
    fingerprints=suppressed(db)
    if not fingerprints:return payload
    result=scrub({'dashboard_output':jsonable_encoder(payload)},fingerprints)['dashboard_output']
    def urls(obj):
        if isinstance(obj,dict):
            for key,value in list(obj.items()):
                if isinstance(value,str) and '[suppressed contact]' in value and (key in ('url','source_url','reference_url') or key.endswith('_source_url')):obj[key]=None
                else:urls(value)
        elif isinstance(obj,list):
            for value in obj:urls(value)
    urls(result)
    return result


def build_rows(contacts,addresses,messages,campaigns,events,blacklists,companies,*,global_reason=None):
    """Batch read model; no synchronization, evidence promotion or mutation."""
    by_address=defaultdict(list);by_message=defaultdict(list);by_event=defaultdict(list)
    cmap={c.id:c for c in campaigns};company_map={c.id:c for c in companies}
    from .decision_makers import company_general_mailbox_proofs
    general_by_company={c.id:company_general_mailbox_proofs(c.data) for c in companies}
    shared_publications=conflicting_publication_keys(contacts,addresses)
    for a in addresses:by_address[a.contact_id].append(a)
    for m in messages:by_message[m.contact_id].append(m)
    for e in events:by_event[e.contact_id].append(e)
    mid={m.id:m for m in messages};contact_map={c.id:c for c in contacts};rows=[]
    for contact in contacts:
        if contact.data.get('suppressed'):continue
        own=sorted(by_address[contact.id],key=lambda a:(a.created,a.id))
        usable=[a for a in own if a.email and a.status not in ('rejected','suppressed') and valid_email(a.email)]
        company=company_map.get(contact.company_id)
        company_data=company.data if company else None
        general=[a for a in usable if a.email.casefold() in general_by_company.get(contact.company_id,{})]
        legacy_general=[a for a in general if a.kind=='individual_business']
        shared=[a for a in usable if (contact.company_id,a.email_key) in shared_publications]
        published=[a for a in usable if a not in shared and a not in general and published_address(a,contact,company_data=company_data)]
        generated=[a for a in usable if a not in general and a.origin=='generated_pattern' and a.kind=='individual_business' and _kind(a.email,a.kind)=='individual_business']
        uncertain=[a for a in usable if a not in general and a.kind=='individual_business' and _kind(a.email,a.kind)=='individual_business' and a not in published and a not in generated]
        selected=next(iter([*published,*generated,*uncertain]),None)
        counts={'production':0,'test':0,'unknown':max(0,contact.prior_sent_count)}
        accepted=[];replied=False;test_replied=False;failed=False;invalid=set()
        for m in by_message[contact.id]:
            mode=message_mode(m,cmap.get(m.campaign_id),contact)
            if m.accepted_at is not None:counts[mode]+=1;accepted.append(m)
            error=m.last_error or {}
            if error.get('reason_code')=='invalid_email' or m.delivery_status=='bounced':invalid.add(m.address_id)
            if m.delivery_status in ('bounced','temporary_failure') or (m.state=='rejected' and error.get('scope') not in ('sender',None)):failed=True
        for e in by_event[contact.id]:
            m=mid.get(e.message_id)
            if e.kind=='human_reply' and m and m.contact_id==contact.id:
                mode=message_mode(m,cmap.get(m.campaign_id),contact)
                replied|=mode=='production';test_replied|=mode=='test'
        if contact.reason_code=='invalid_email':invalid.update(a.id for a in own if a.email)
        blocks=matching_blacklists(contact,None,blacklists)
        for address in own:
            for block in matching_blacklists(contact,address,blacklists):
                if block['id'] not in {b['id'] for b in blocks}:blocks.append(block)
        unsubscribed=contact.reason_code=='unsubscribed' or any(e.kind=='unsubscribed' for e in by_event[contact.id])
        test_contact=contact.data.get('authorized_self_test') is True
        person=contact.data.get('person') or {};person=person if isinstance(person,dict) else {}
        from .decision_roles import decorate_person
        role_person=copy.deepcopy(person)
        namespace=role_person.get('company_id')
        if not contact.company_id or namespace not in (None,contact.company_id):
            role_person['conflicts']=[*(role_person.get('conflicts') or []),
                {'field':'company_relationship','context':'The stored person is not bound to this contact’s legal company; decision-maker attribution requires review.'}]
        elif namespace is None:
            # Use the existing contact FK only as the proof's expected scope;
            # an explicitly different company namespace is never overwritten.
            role_person['company_id']=contact.company_id
        if role_person.get('person_id') not in (None,contact.person_id) or person_key(role_person.get('name'))!=person_key(contact.data.get('name')):
            role_person['conflicts']=[*(role_person.get('conflicts') or []),
                {'field':'person_identity','context':'The stored source person differs from this contact record; role attribution requires review.'}]
        if foreign_person_proof_scope(role_person,contact,role_person.get('evidence') or [],{'roles','manual_role_check'}):
            role_person['conflicts']=[*(role_person.get('conflicts') or []),
                {'field':'company_relationship','context':'A named-role proof explicitly belongs to another legal company or person; attribution requires review.'}]
        role_person=effective_role_person(role_person,contact.data.get('role_check'),
                                         title=contact.data.get('position') or role_person.get('title'))
        role_person=decorate_person(role_person,company.data if company else {})
        role_proofs,role_problem=_affiliation(role_person,contact.company_id,role_only=True)
        if role_problem:role_proofs=[]
        company_key='company:'+contact.company_id if contact.company_id else 'contact:'+contact.id
        last=max((m.accepted_at for m in accepted),default=None)
        row={'id':contact.id,'company_id':contact.company_id,'company_key':company_key,'person_id':contact.person_id,
             'name':contact.data.get('name'),'person':contact.data.get('name'),'display_name':contact.data.get('name'),
             'company':contact.data.get('company_name') or (company.data.get('legal_name') if company else None),
             'position':contact.data.get('position') or person.get('title'),'person_source_url':contact.data.get('person_source_url') or person.get('person_source_url'),
             'role_source_url':next((_proof_source(proof) for proof in role_proofs if _proof_source(proof)),None) or person.get('position_source_url') or contact.data.get('role_source_url'),
             'role_collected':next((_proof_date(proof) for proof in role_proofs if _proof_date(proof)),None),
             'role_attribution_evidence':copy.deepcopy(role_proofs),
             'published_individual':bool(published),'generated_suggestion':bool(generated),'missing_individual_email':not published and not generated,
             'production_sent_count':counts['production'],'individual_sent_count':counts['production'],'test_sent_count':counts['test'],
             'unknown_history_count':counts['unknown'],'last_contact_at':last,'created':contact.created,'production_replied':replied,'test_replied':test_replied,
             'is_test_contact':test_contact,'blacklisted':bool(blocks),'blacklists':blocks,'unsubscribed':unsubscribed,
             'do_not_contact':contact.do_not_contact or bool(blocks),'reason_code':contact.reason_code,
             'reason':contact.reason or ('; '.join(b['reason'] or '' for b in blocks) if blocks else global_reason),
             'failed_delivery':failed or bool(invalid),'invalid_address_count':len(invalid),'delivery_status':max(by_message[contact.id],key=lambda m:m.created).delivery_status if by_message[contact.id] else 'unknown',
             'needs_review':bool(shared or legacy_general or uncertain or person.get('conflicts') or contact.data.get('role_check',{}).get('status') in ('former','uncertain') or any(a.origin=='generated_pattern' and not a.reviewed for a in generated)),
             'attribution_conflicts':([{'field':'email','reason_code':'shared_published_mailbox','context':'One published mailbox is associated with distinct recorded people at this company; individual attribution and naming-pattern learning are withheld.'}] if shared else [])+
                ([{'field':'email','reason_code':'company_general_mailbox','context':'A legal-contact publication identifies this address as a general company mailbox; individual attribution is withheld.'}] if legacy_general else []),
             '_published':published,'_generated':generated,'_uncertain':uncertain,'_shared_publications':shared,'_addresses':own,'_messages':by_message[contact.id],
             '_contact':contact,'_blacklist_rows':blacklists,'_base_do_not_contact':contact.do_not_contact,
             '_base_reason':contact.reason,'_global_reason':global_reason,
             '_invalid_address_keys':{a.email_key for a in own if a.id in invalid and a.email},
             '_company_data':company_data,'_company_general_ids':{a.id for a in general},
             '_identified_executive':not bool(_affiliation(role_person,contact.company_id,manager=True,role_only=True)[1])}
        row.update({field:copy.deepcopy(role_person.get(field)) for field in ROLE_FIELDS})
        rows.append(row)
    # Preserve the existing shared-mailbox budget as a separate field. It is
    # never counted as several companies' own production history.
    key_contacts=defaultdict(set)
    for a in addresses:key_contacts[a.email_key].add(a.contact_id)
    for row in rows:
        peers={row['id']};changed=True
        while changed:
            before=len(peers)
            for a in addresses:
                if a.contact_id in peers:peers.update(key_contacts[a.email_key])
            changed=len(peers)!=before
        accepted=sum(m.accepted_at is not None for cid in peers for m in by_message[cid])
        prior=max((contact_map[cid].prior_sent_count for cid in peers if cid in contact_map),default=0)
        row['sent_count']=prior+accepted;row['shared_budget_sent_count']=row['sent_count']
        row['reserved_count']=sum(m.reserved and m.accepted_at is None for cid in peers for m in by_message[cid])
        row['budget_limited']=row['sent_count']>=3
        stopped=[contact_map[cid] for cid in peers if cid in contact_map and contact_map[cid].do_not_contact]
        if stopped:
            row['_base_do_not_contact']=True;row['do_not_contact']=True
            row['_base_reason']=row['_base_reason'] or stopped[0].reason
            row['reason']=row['reason'] or stopped[0].reason
            row['inherited_suppression']=any(peer.id!=row['id'] for peer in stopped)
            row['unsubscribed']=row['unsubscribed'] or any(peer.reason_code=='unsubscribed' for peer in stopped)
    grouped={}
    for row in rows:
        group=grouped.setdefault(row['company_key'],{'company_key':row['company_key'],'company_id':row['company_id'],'company':row['company'],
             'contact_count':0,'production_sent_count':0,'test_sent_count':0,'unknown_history_count':0,'blacklisted':False,'blacklists':[]})
        group['contact_count']+=1
        for field in ('production_sent_count','test_sent_count','unknown_history_count'):group[field]+=row[field]
        own_blocks=[blacklist_dto(b) for b in blacklists if b.active and b.scope=='company' and b.company_id==row['company_id'] and row['company_id']]
        group['blacklisted']=bool(own_blocks);group['blacklists']=own_blocks
    for row in rows:
        group=grouped[row['company_key']]
        row['company_production_sent_count']=group['production_sent_count'];row['company_test_sent_count']=group['test_sent_count'];row['company_unknown_history_count']=group['unknown_history_count']
        code,label=_status(row,row['blacklisted'])
        row['status_code']=code;row['contact_status']=label
    return rows,grouped


def in_view(row,view):
    return {'published':row['published_individual'],'generated':row['generated_suggestion'],'missing':row['missing_individual_email'],'all':True,
            'new':not row['is_test_contact'] and row['production_sent_count']==0 and row['unknown_history_count']==0,
            'contacted':not row['is_test_contact'] and row['production_sent_count']>0 and not row['production_replied'],
            'replied':row['production_replied'],'blacklisted':row['blacklisted'],'unsubscribed':row['unsubscribed'],
            'company_limit':bool(row['company_id']) and row['company_production_sent_count']>=3,
            'failed':row['failed_delivery'],'review':row['needs_review']}[view]


def present_row(row,view='all',address_id=None):
    result={k:v for k,v in row.items() if not k.startswith('_')}
    candidates=row['_published'] if view=='published' else row['_generated'] if view=='generated' else [] if view=='missing' else [*row['_published'],*row['_generated'],*row['_uncertain']]
    if view=='blacklisted':
        candidates=[a for a in [*row['_published'],*row['_generated'],*row['_uncertain']] if matching_blacklists(row['_contact'],a,row['_blacklist_rows'])]
    if address_id:
        candidates=[a for a in [*row['_published'],*row['_generated'],*row['_uncertain']] if a.id==address_id]
        if not candidates:raise ValueError('Select an available individual business address belonging to this contact')
    address=next(iter(candidates),None)
    provenance=publication_provenance(address,row['_contact'],company_data=row.get('_company_data')) if address and address in row['_published'] else None
    applicable=matching_blacklists(row['_contact'],address,row['_blacklist_rows'])
    if view=='blacklisted' and not address:applicable=row['blacklists']
    result['selected_address_blacklisted']=bool(applicable)
    result['blacklisted']=bool(applicable)
    result['selected_address_blacklists']=applicable
    result['do_not_contact']=row['_base_do_not_contact'] or bool(applicable)
    result['reason']='; '.join(b['reason'] or '' for b in applicable) if applicable else row['_base_reason'] or row['_global_reason']
    selected_status={**row,'published_individual':bool(address and address in row['_published']),
                     'generated_suggestion':bool(address and address in row['_generated'])}
    result['status_code'],result['contact_status']=_status(selected_status,bool(applicable))
    result.update(address_id=address.id if address else None,email=address.email if address else None,
                  origin=('unknown' if address.origin=='published' and not provenance else address.origin) if address else 'unknown',
                  stored_origin=address.origin if address else 'unknown',kind=address.kind if address else 'individual_business',
                  generate=False if address in row['_published'] else True if address in row['_generated'] else None,
                  email_status='needs_verification' if address and address in row['_uncertain'] and address.origin=='published' else address.status if address else 'not_found',email_source_url=provenance['source_url'] if provenance else None,
                  source_url=provenance['source_url'] if provenance else None,
                  evidence=copy.deepcopy(address.data) if address else {},reviewed=bool(address and address.reviewed),
                  email_provenance=provenance,email_evidence=provenance['evidence'] if provenance else [],
                  collected=provenance['collected_at'] if provenance else None)
    result['status']=result['email_status']
    result['eligibility']={'eligible':False,'reasons':[r for r in [result.get('reason'),'Sending disabled'] if r],
                           'sent_count':result['sent_count'],'reserved_count':result['reserved_count'],'do_not_contact':result['do_not_contact'],'reason':result.get('reason')}
    return result


def load_dashboard(db):
    from . import outreach as service
    contacts=list(db.scalars(select(Contact).order_by(Contact.created,Contact.id)))
    addresses=list(db.scalars(select(Address)));messages=list(db.scalars(select(Message)));campaigns=list(db.scalars(select(Campaign)));events=list(db.scalars(select(Event)))
    blacklists=list(db.scalars(select(Blacklist)))
    from .privacy import scrub,suppressed
    fingerprints=suppressed(db)
    if fingerprints:
        # ORM rows are never edited merely by opening the dashboard. Retained
        # operational copies can predate a phone suppression, so classify only
        # redacted copies and keep counters/opaque identity keys unchanged.
        safe_contacts=[];safe_addresses=[]
        for contact in contacts:
            fields={k:getattr(contact,k) for k in ('id','identity_key','company_id','person_id','prior_sent_count','do_not_contact','reason_code','stopped_at','created')}
            values=scrub({'read_copy':{'data':contact.data,'reason':contact.reason}},fingerprints)['read_copy']
            safe_contacts.append(SimpleNamespace(**fields,**values))
        for address in addresses:
            fields={k:getattr(address,k) for k in ('id','contact_id','email_key','origin','kind','status','reviewed','created')}
            values=scrub({'read_copy':{'data':address.data,'email':address.email}},fingerprints)['read_copy']
            if not valid_email(values['email']):values['email']=''
            safe_addresses.append(SimpleNamespace(**fields,**values))
        contacts=safe_contacts;addresses=safe_addresses
    company_ids={c.company_id for c in contacts if c.company_id}
    companies=list(db.scalars(select(Company).where(Company.id.in_(company_ids)))) if company_ids else []
    rows,groups=build_rows(contacts,addresses,messages,campaigns,events,blacklists,companies,global_reason=service.delivery_block_reason(service.sender(db)))
    linked={r['company_id'] for r in rows if r['company_id']}
    public={r['company_id'] for r in rows if r['company_id'] and r['published_individual']}
    metrics={'scope':'recorded_contacts','research_companies':db.scalar(select(func.count()).select_from(Company).where(Company.suppressed==False)),
             'recorded_contact_companies':len(linked),'total_companies':len(linked),'total_contacts':len(rows),
             'companies_with_identified_executives':len({r['company_id'] for r in rows if r['company_id'] and r['_identified_executive']}),
             'published_individual_emails':sum(r['published_individual'] for r in rows),'generated_email_suggestions':sum(r['generated_suggestion'] for r in rows),
             'companies_without_suitable_individual_emails':len(linked-public),'new_contacts':sum(in_view(r,'new') for r in rows),
             'contacted_awaiting_reply':sum(in_view(r,'contacted') for r in rows),'replied_contacts':sum(r['production_replied'] for r in rows),
             'blacklisted_companies':len({b.company_id for b in blacklists if b.active and b.scope=='company'}),
             'blacklisted_contacts':sum(r['blacklisted'] for r in rows),'unsubscribed_contacts':sum(r['unsubscribed'] for r in rows),
             'contacts_at_three_message_limit':sum(r['production_sent_count']>=3 and not r['is_test_contact'] for r in rows),
             'test_contacts_at_three_message_limit':sum(r['test_sent_count']>=3 for r in rows),'budget_limited_contacts':sum(r['budget_limited'] for r in rows),
             'invalid_email_addresses':len(set().union(*(r['_invalid_address_keys'] for r in rows))),'unresolved_company_contacts':sum(not r['company_id'] for r in rows),
             'history_scope':'Production requires consistent non-test frozen and campaign evidence. Self-tests are separate; legacy prior floors and unknown message modes are not production.',
             'missing_scope':'Missing excludes recorded generated suggestions; general or unverified imported addresses never fill missing individual email.'}
    metrics.update(decision_role_metrics(rows))
    return rows,groups,metrics


def decision_role_metrics(rows):
    """Proof-backed tiers and relevant subset; legacy metrics unchanged."""
    identified=[r for r in rows if r.get('is_decision_maker') is True]
    relevant=[r for r in identified if r.get('is_relevant_decision_maker') is True]
    return {'companies_with_relevant_decision_makers':len({r['company_id'] for r in relevant if r.get('company_id')}),
            'identified_decision_makers':len(identified),'relevant_decision_makers':len(relevant),
            **{'decision_makers_'+priority.lower():sum(r.get('priority')==priority for r in identified) for priority in ('P1','P2','P3')},
            **{'relevant_decision_makers_'+priority.lower():sum(r.get('priority')==priority for r in relevant) for priority in ('P1','P2','P3')},
            'decision_makers_with_published_individual_email':sum(r['published_individual'] for r in relevant),
            'decision_makers_with_generated_suggestions':sum(r['generated_suggestion'] for r in relevant),
            'decision_makers_without_individual_email':sum(r['missing_individual_email'] for r in relevant),
            'decision_maker_scope':'P1/P2/P3 totals use current dated target-company role proofs. Relevant company/person/email totals additionally require a selected-profile match or global executive role; no authority, mailbox validity or marketing-permission inference.'}


def matches_role_filters(row,role_scope='all',relevance='all'):
    if role_scope not in ROLE_SCOPES or relevance not in RELEVANCE_FILTERS:raise ValueError('Invalid decision-maker role or relevance filter')
    if role_scope=='decision_makers' and row.get('is_decision_maker') is not True:return False
    if role_scope not in ('all','decision_makers') and (row.get('is_decision_maker') is not True or row.get('role_category')!=role_scope):return False
    status=(row.get('business_profile_relevance') or {}).get('status') or 'unknown'
    if relevance=='matched':return status in ('high','relevant')
    return relevance=='all' or status==relevance


def query_contacts(db,*,view='published',q='',sort='company',direction='asc',offset=0,limit=50,company_id='',origin='',kind='',sent_count=None,eligibility='all',reason='',role_scope='all',relevance='all'):
    if view not in VIEWS or sort not in SORTS or direction not in ('asc','desc') or offset<0 or not 1<=limit<=100 or len(q)>200 or eligibility not in ('all','eligible','blocked') or role_scope not in ROLE_SCOPES or relevance not in RELEVANCE_FILTERS:raise ValueError('Invalid dashboard filter, sorting or pagination')
    rows,groups,metrics=load_dashboard(db)
    matches=[]
    for row in rows:
        dto=present_row(row,view)
        if q and q.casefold() not in ' '.join(str(row.get(k) or '') for k in ('name','company','position')).casefold()+' '+' '.join(a.email for a in row['_addresses']).casefold():continue
        if company_id and company_id!=row['company_id']:continue
        if origin and not any(a.origin==origin for a in row['_addresses']):continue
        if kind and not any(a.kind==kind for a in row['_addresses']):continue
        if sent_count is not None and row['sent_count']!=sent_count:continue
        if eligibility=='eligible':continue # All delivery gates remain locked; detail explains the full policy.
        if reason and reason.casefold() not in str(row.get('reason') or '').casefold():continue
        if not matches_role_filters(row,role_scope,relevance):continue
        matches.append(row)
    counts={name:sum(in_view(r,name) for r in matches) for name in VIEWS}
    selected=[r for r in matches if in_view(r,view)]
    field={'person':'name','status':'contact_status'}.get(sort,sort)
    def key(row):
        if sort=='priority':return ({'P1':1,'P2':2,'P3':3}.get(row.get('priority'),4),str(row.get('name') or '').casefold(),row['id'])
        value=row.get(field)
        if sort in ('last_contact_at','created'):return (_date(value).timestamp() if _date(value) else float('-inf')),row['id']
        return (value if isinstance(value,int) else str(value or '').casefold()),row['id']
    from .decision_roles import decision_rank
    if sort=='company':
        # The direction changes company order, not the relevance of contacts
        # inside each company. Use the same role rank as extraction/export.
        selected.sort(key=decision_rank)
        selected.sort(key=lambda row:str(row.get('company') or '').casefold(),reverse=direction=='desc')
    elif sort=='relevance':selected.sort(key=decision_rank,reverse=direction=='asc')
    else:selected.sort(key=key,reverse=direction=='desc')
    page=selected[offset:offset+limit]
    from .outreach import VERSION
    return redact_payload(db,{'items':[present_row(r,view) for r in page],'total':len(selected),'view':view,'role_scope':role_scope,'relevance':relevance,'offset':offset,'limit':limit,'view_counts':counts,
            'companies':[groups[k] for k in dict.fromkeys(r['company_key'] for r in page)],'metrics':metrics,
            'outreach_state_at':now(),'outreach_version':VERSION})
