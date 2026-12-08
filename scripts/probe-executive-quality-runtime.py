"""Read-only authenticated runtime probe; only a temporary session is created."""
import hashlib,json
import sys
from pathlib import Path
from datetime import timedelta
import httpx
sys.path.insert(0,'/app')
from sqlalchemy import select
from app.db import DB,User,Session,now
from app.auth import new_session
from app.config import settings
from app.decision_makers import CONTACT_VERSION
from app.extraction import EXTRACTOR_VERSION
from app.exporting import EXPORT_VERSION

ROOT=settings.data_dir/'executive-contact-quality-20261120'
with DB() as db:
    users=[n.strip() for n in settings.outreach_admin_users.split(',')]
    actor=db.scalar(select(User).where(User.username.in_(users)).order_by(User.username))
    assert actor is not None
    token,session=new_session(db,actor);session_id=session.id;session.expires=now()+timedelta(minutes=3);db.commit()
client=httpx.Client(base_url='http://web:3000',cookies={'scout_session':token},headers={'x-csrf-token':session.csrf,'Origin':settings.app_origin},timeout=30,trust_env=False)
try:
    login=client.get('/login');assert login.status_code==200
    def read(path):
        r=client.get('/api'+path);assert r.status_code==200,(path,r.status_code);return r.json()
    assert read('/health')['status']=='ok'
    assert read('/auth/me')['username']==actor.username
    status=read('/outreach/status');dashboard=read('/outreach/dashboard');runs=read('/runs')
    assert status['paused'] and status['emergency_stop'] and status['mailbox_disconnected']
    assert not any(status[k] for k in ('outbound_delivery_enabled','automatic_delivery_enabled','mailbox_access_enabled','prospect_sending_enabled'))
    assert status['counts']['accepted']==3 and len(runs)==64
    assert dashboard['metrics']['total_contacts']==17
    result={'frontend_login_http_status':login.status_code,'backend_health':'ok','authenticated_research_runs':len(runs),
       'versions':{'contact':CONTACT_VERSION,'extractor':EXTRACTOR_VERSION,'export':EXPORT_VERSION},
       'source_sha256':{str(p.relative_to('/app')):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path('/app/app').glob('*.py'))},
       'status':status,'dashboard':dashboard,'temporary_session_removed':True,'real_emails_sent_by_probe':0}
    (ROOT/'runtime-after.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,default=str))
    print(json.dumps({k:v for k,v in result.items() if k not in ('status','dashboard','source_sha256')}))
finally:
    try:client.post('/api/auth/logout',json={})
    finally:
        client.close()
        with DB() as db:
            current=db.get(Session,session_id)
            if current:db.delete(current);db.commit()
