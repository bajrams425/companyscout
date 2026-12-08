"""Read-only post-browser safety checks against the isolated fictional seed."""
import hashlib,json,os,sys
sys.path.insert(0,'/app')
from sqlalchemy import select,func
from app.config import settings
from app.db import DB,OutreachMessage as Message,OutreachSender as Sender,OutreachContact as Contact
if os.environ.get('SCOUT_BROWSER_FIXTURE')!='email-dashboard' or not settings.outreach_admin_users.startswith('dashboard-browser-'):
    raise SystemExit('Only the dedicated isolated dashboard runner may inspect this fixture database.')
baseline=json.loads(sys.stdin.read())
with DB() as db:
    flags={key:getattr(settings,key) for key in ('outreach_outbound_delivery_enabled','outreach_automatic_delivery_enabled','outreach_mailbox_access_enabled')}
    assert all(value is False for value in flags.values())
    sender=db.get(Sender,'installation')
    assert sender.paused and sender.emergency_stop and sender.data.get('mailbox_disconnected') is True
    assert not any((settings.outreach_secrets_dir/name).exists() for name in ('microsoft.enc','smtp.enc','imap.enc'))
    messages=list(db.scalars(select(Message).order_by(Message.id)))
    assert len(messages)==12 and all(m.state=='accepted' and m.frozen.get('offline_fixture') is True for m in messages)
    retained=[{key:getattr(m,key) for key in ('id','state','accepted_at','reserved','attempts','frozen','delivery_status')} for m in messages]
    digest=hashlib.sha256(json.dumps(retained,sort_keys=True,default=str).encode()).hexdigest()
    assert digest==baseline['simulated_history_sha256'],'Existing synthetic acceptance evidence changed.'
    print(json.dumps({'status':'PASS','actual_sends':0,'all_history_explicitly_simulated':True,'simulated_message_rows':len(messages),
                      'history_sha256_unchanged':True,'credentials_mounted':False,'sender_paused':sender.paused,'emergency_stop':sender.emergency_stop,
                      'flags':flags,'recorded_contacts':db.scalar(select(func.count()).select_from(Contact))}))
