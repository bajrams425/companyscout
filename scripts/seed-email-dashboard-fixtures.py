"""Fictional dashboard states, only for an empty isolated browser-test database.

No provider is contacted. Accepted rows below are explicitly simulated history,
not observations of a delivery. Never use this script in the running app stack.
"""
import copy
import hashlib
import json
import os
import sys
from datetime import timedelta

sys.path.insert(0,'/app')

from sqlalchemy import func,select
from app import outreach as service
from app.config import settings
from app.db import DB,Company,User,Profile,OutreachContact as Contact,OutreachAddress as Address,OutreachCampaign as Campaign,OutreachMessage as Message,OutreachSender as Sender,now,uid
from app.decision_makers import decision_makers_for
from app.auth import hasher
from app.cli import DEFAULTS

if os.environ.get('SCOUT_BROWSER_FIXTURE')!='email-dashboard':
    raise SystemExit('Explicit isolated browser fixture opt-in is required.')
if any(getattr(settings,key) is not False for key in ('outreach_outbound_delivery_enabled','outreach_automatic_delivery_enabled','outreach_mailbox_access_enabled','outreach_enable_prospects')):
    raise SystemExit('All three delivery/mailbox locks must remain false.')
if any((settings.outreach_secrets_dir/name).exists() for name in ('microsoft.enc','smtp.enc','imap.enc')):
    raise SystemExit('Mail credentials must not be mounted into browser fixtures.')

stamp=now().isoformat();manifest={'fixture':'OFFLINE fictional email-dashboard acceptance','created':stamp,'contacts':{},'companies':{},'simulated_history':True,'actual_sends':0}
roles_by_company={}
account=json.loads(sys.stdin.read())
if not isinstance(account.get('username'),str) or not account['username'].startswith('dashboard-browser-') or len(account.get('password',''))<32:
    raise SystemExit('A fresh isolated browser account and random password are required.')

def company(db,key,label,people,profile=None):
    host=key.replace('_','-')+'.example.org';source='https://'+host+'/team/'
    roles=[];proofs=[]
    for published in people:
        name,email=published[:2];title=published[2] if len(published)>2 else 'Geschäftsführer'
        role={'name':name,'entity_type':'person','title':title,'email':email,'phone':None,'source_url':source,
              'context':name+' '+title+(' '+email if email else ''),'collected':stamp}
        roles.append(role)
        proofs.append({'field':'roles','value':copy.deepcopy(role),'url':source,'retrieved':stamp,'context':role['context'],'method':'OFFLINE fictional leadership fixture'})
        if email:proofs.append({'field':'roles.email','value':email,'url':source,'retrieved':stamp,'context':name+' '+email,'method':'OFFLINE fictional named professional email'})
    facts={'legal_name':label,'trading_name':label,'legal_form':'GmbH','website':'https://'+host+'/',
           'roles':roles,'contacts':[{'kind':'email','value':'info@'+host,'association':'company'}],
           'evidence':proofs,'conflicts':[],'collected':stamp,'candidate_ids':[],'profile_rules':[copy.deepcopy(profile)] if profile else []}
    row=Company(identity_key=hashlib.sha256(('OFFLINE-browser-company:'+key).encode()).hexdigest(),data=facts)
    db.add(row);db.flush()
    manifest['companies'][key]={'id':row.id,'name':label,'host':host}
    roles_by_company[key]=decision_makers_for(facts,row.id)
    assert {person['name'] for person in roles_by_company[key]}=={published[0] for published in people}, 'Guarded fictional fixture lost a supplied published person'
    return row

with DB() as db:
    # Guard before any writes: a production or previously used test database is
    # refused rather than reset, cleared or repurposed.
    if any(db.scalar(select(func.count()).select_from(model)) for model in (Company,Contact,Address,Campaign,Message)):
        raise SystemExit('Fixture database is not empty; create a fresh isolated project. Nothing was deleted.')
    if db.scalar(select(User.id).where(User.username==account['username'])):
        raise SystemExit('Fixture account already exists; no password changed.')
    db.add(User(username=account['username'],password_hash=hasher.hash(account['password'])))
    for name,keywords,exclusions,taxonomy in DEFAULTS:
        if not db.scalar(select(Profile.id).where(Profile.name==name)):
            db.add(Profile(name=name,config={'keywords':keywords,'exclusions':exclusions,'taxonomy':taxonomy,
                   'taxonomy_reference':{'url':'OFFLINE BROWSER FIXTURE','sha256':'OFFLINE'}}))
    db.add(Sender(id=service.SENDER_ID,paused=True,emergency_stop=True,
                  config={'from_email':service.TEST_FROM,'transport':'graph','followup_days':7,'daily_limit':3,'unsubscribe_base_url':settings.app_origin},
                  data={'mailbox_disconnected':True,'connection_verified':False,'feedback_connected':False}))
    names=['Alpha','Bravo','Charlie','Delta','Echo','Foxtrot','Golf','Hotel','India','Juliet','Kilo','Lima','Mike','November','Oscar','Papa','Quebec','Romeo','Sierra','Tango','Uniform','Victor','Whiskey','Xray','Yankee','Zulu','Omega']
    for index,suffix in enumerate(names,1):
        key='published_'+str(index).zfill(2)
        company(db,key,'OFFLINE Dashboard Published '+str(index).zfill(2)+' GmbH',[('Ada '+suffix,'ada'+str(index).zfill(2)+'@'+key.replace('_','-')+'.example.org')])
    specs={
        'generated':('OFFLINE Dashboard Generated GmbH',[('Greta Generated',None)]),
        'missing':('OFFLINE Dashboard Missing GmbH',[('Mara Missing',None)]),
        'generic':('OFFLINE Dashboard Generic GmbH',[('Gina Generic',None)]),
        'review':('OFFLINE Dashboard Review GmbH',[('Rita Review',None)]),
        'awaiting':('OFFLINE Dashboard Awaiting GmbH',[('Anton Awaiting','anton@awaiting.example.org')]),
        'replied':('OFFLINE Dashboard Replied GmbH',[('Rene Replied','rene@replied.example.org')]),
        'contact_limit':('OFFLINE Dashboard Contact Limit GmbH',[('Clara Contactlimit','clara@contact-limit.example.org')]),
        'company_split':('OFFLINE Dashboard Company Split GmbH',[(name,email+'@company-split.example.org') for name,email in [('Selma Split','selma'),('Sven Split','sven'),('Sofia Split','sofia')]]),
        'test_only':('OFFLINE Dashboard Test History GmbH',[('Tessa Testhistory',None)]),
        'invalid':('OFFLINE Dashboard Invalid GmbH',[('Inga Invalid','inga@invalid.example.org')]),
        'overlap':('OFFLINE Dashboard Objection Overlay GmbH',[('Olga Open','olga@overlap.example.org'),('Una Unsubscribed','una@overlap.example.org'),('Max Missing',None)]),
        'multi_address':('OFFLINE Dashboard Multi Address GmbH',[('Mila Multi','mila@multi-address.example.org')]),
        'decision_marketing':('OFFLINE Dashboard Decision Marketing GmbH',[('Clara Beispiel','clara.chief@decision-marketing.example.org','Geschäftsführerin'),('Martha Muster','martha.marketing@decision-marketing.example.org','Head of Marketing'),('Max Nordlicht',None,'Marketing Manager'),('Theo Technik','theo.technik@decision-marketing.example.org','Head of IT')]),
        'decision_it':('OFFLINE Dashboard Decision IT GmbH',[('Cora Fiktiv','cora.chief@decision-it.example.org','CTO'),('Ina Beispiel',None,'IT Manager'),('Markus Markt','markus.markt@decision-it.example.org','Marketing Manager')]),
    }
    role_profiles={'decision_marketing':{'name':'Marketing agencies & services','taxonomy':['marketing_agency'],'keywords':['Marketingagentur'],'exclusions':[]},
                   'decision_it':{'name':'IT consulting','taxonomy':['it_consultant'],'keywords':['IT-Beratung'],'exclusions':[]}}
    for key,(label,people) in specs.items():company(db,key,label,people,role_profiles.get(key))
    service.sync_contacts(db)
    db.flush()
    for key,people in roles_by_company.items():
        company_id=manifest['companies'][key]['id']
        for person in people:
            contact=db.scalar(select(Contact).where(Contact.company_id==company_id,Contact.person_id==person['person_id']))
            assert contact is not None
            label=key if len(people)==1 else key+'_'+person['name'].split()[0].lower()
            address=service.preferred_address(db,contact)
            manifest['contacts'][label]={'id':contact.id,'person':person['name'],'company_id':company_id,'company':manifest['companies'][key]['name'],
                                         'address_id':address.id if address else None,'email':address.email if address else None}
    def get(key):return db.get(Contact,manifest['contacts'][key]['id'])
    def address(key,email,origin,kind='individual_business',evidence=None):
        row=service.add_address(db,get(key),email,origin,kind,evidence or {})
        manifest['contacts'][key].update(address_id=row.id,email=email)
        return row
    observed={'name':'Felix Example','email':'felix@generated.example.org','person_id':'OFFLINE-example',
              'source_url':'https://generated.example.org/team/','collected_at':stamp,'evidence':[{'field':'roles.email','value':'felix@generated.example.org',
              'url':'https://generated.example.org/team/','retrieved':stamp,'context':'Felix Example Geschäftsführer felix@generated.example.org','method':'OFFLINE simulated pattern example'}]}
    pattern={'pattern':'first','domain':'generated.example.org','evidence_level':'low_evidence','supporting_people_count':1,'evidence':[observed]}
    address('generated','greta@generated.example.org','generated_pattern',evidence=pattern)
    get('generated').data={**get('generated').data,'pattern':{'status':'generated_unverified','supporting_people_count':1,'evidence':[observed],'reasons':[]}}
    address('generic','bio@generic.example.org','published','general_company',{'source_url':'https://generic.example.org/contact/','collected':stamp,'association':'company'})
    address('review','possible@review.example.org','unknown',evidence={'reference':'OFFLINE unresolved association'})
    address('test_only','test-history@test-only.example.org','user_provided',evidence={'reference':'OFFLINE explicitly supplied synthetic test address'})
    get('test_only').data={**get('test_only').data,'authorized_self_test':True}
    original=copy.deepcopy(manifest['contacts']['multi_address'])
    generic=address('multi_address','bio@multi-address.example.org','published','general_company',
                    {'source_url':'https://multi-address.example.org/contact/','collected':stamp,'association':'company'})
    generic.created=now()-timedelta(days=30)
    address('multi_address','mila.multi@multi-address.example.org','generated_pattern',evidence={**pattern,'pattern':'first.last','domain':'multi-address.example.org'})
    manifest['contacts']['multi_address'].update(published_email=original['email'],published_address_id=original['address_id'],
        generated_email='mila.multi@multi-address.example.org',generic_email='bio@multi-address.example.org')

    def history(key,count,*,test_only=False,replied=False,failed=False):
        contact=get(key);selected=service.preferred_address(db,contact)
        campaign=Campaign(name='OFFLINE simulated '+key,templates=[{'subject':'OFFLINE history only','text':'Never queued or submitted.'}],
                          contact_ids=[contact.id],test_only=test_only,state='completed',data={'offline_fixture':True})
        db.add(campaign);db.flush()
        last=None
        for step in range(1,count+1):
            mid=uid();when=now()-timedelta(days=5,minutes=count-step)
            last=Message(id=mid,campaign_id=campaign.id,contact_id=contact.id,address_id=selected.id,step=step,
                         message_id='<offline-dashboard.'+mid+'@example.org>',state='accepted',accepted_at=when,reserved=False,attempts=1,
                         frozen={'offline_fixture':True,'test_mode':test_only,'note':'Simulated historic classification; no message was sent'},
                         delivery_status='bounced' if failed else 'unknown',last_error={'offline_fixture':True})
            db.add(last);db.flush()
            service.event(db,'accepted',contact.id,last.id,{'offline_fixture':True,'transport':'simulated_history_only'},key='OFFLINE-browser-accepted:'+mid)
        if replied:service.event(db,'human_reply',contact.id,last.id,{'offline_fixture':True,'matched_application_message_id':last.message_id},key='OFFLINE-browser-reply:'+last.id)
        if failed:service.stop_contact(db,contact,'invalid_email','OFFLINE known invalid recipient fixture')
    history('awaiting',1);history('replied',1,replied=True);history('contact_limit',3)
    for key in ('company_split_selma','company_split_sven','company_split_sofia'):history(key,1)
    history('test_only',3,test_only=True);history('invalid',1,failed=True)
    contact=get('overlap_una');service.stop_contact(db,contact,'unsubscribed','OFFLINE fixture: explicit unsubscribe retained')
    manifest['contacts']['overlap_una']['stopped_at']=contact.stopped_at.isoformat()
    db.commit()
    manifest['counts']={'companies':len(manifest['companies']),'contacts':len(manifest['contacts']),'simulated_production_messages':9,'simulated_test_messages':3}
    retained=[{key:getattr(m,key) for key in ('id','state','accepted_at','reserved','attempts','frozen','delivery_status')} for m in db.scalars(select(Message).order_by(Message.id))]
    manifest['simulated_history_sha256']=hashlib.sha256(json.dumps(retained,sort_keys=True,default=str).encode()).hexdigest()
print(json.dumps(manifest,ensure_ascii=False))
