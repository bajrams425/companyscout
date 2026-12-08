"""Enforce the user's absolute live-research deadline in the isolated stack."""
import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, '/app')
import httpx
from sqlalchemy import select
from app.auth import new_session
from app.config import settings
from app.db import DB, Run, Session, User, now

parser = argparse.ArgumentParser()
parser.add_argument('--wait-deadline', action='store_true')
args = parser.parse_args()
audit = Path('/audit')
context = json.loads((audit / 'context.json').read_text(encoding='utf-8-sig'))
budget = json.loads((audit / 'execution-budget.json').read_text(encoding='utf-8'))
assert context['project'] == 'companyscout-national-20261120'
assert settings.overture_release == '2026-11-18.0'
assert not any(getattr(settings, key) for key in ('outreach_enable_prospects',
    'outreach_outbound_delivery_enabled', 'outreach_automatic_delivery_enabled', 'outreach_mailbox_access_enabled'))
deadline = datetime.fromisoformat(budget['live_research_deadline_at']).astimezone(timezone.utc)
if args.wait_deadline:
    while (deadline - now()).total_seconds() > 10: time.sleep(2)
if (deadline - now()).total_seconds() > 11:
    raise RuntimeError('Deadline guard invoked early; no research cancelled.')
stop = audit / 'STOP'
if not stop.exists(): stop.write_text('User two-hour live-research deadline; no further crawling.', encoding='utf-8')
with DB() as db:
    actor = db.scalar(select(User).where(User.username.in_([v.strip() for v in settings.outreach_admin_users.split(',')])).order_by(User.username))
    token, session = new_session(db, actor); session_id = session.id
    ids = list(db.scalars(select(Run.id).where(Run.title.like('National2026:%'), Run.status.in_(['running', 'queued']))))
record = {'deadline_at': deadline.isoformat(), 'triggered_at': now().isoformat(), 'run_ids': ids,
          'scope': 'isolated National2026 runs only', 'results': [], 'no_mail_routes': True}
try:
    with httpx.Client(base_url='http://127.0.0.1:8000', trust_env=False, timeout=5,
         cookies={'scout_session': token}, headers={'x-csrf-token': session.csrf, 'Origin': settings.app_origin}) as client:
        for rid in ids:
            try:
                response = client.post('/api/runs/' + rid + '/cancel', json={})
                response.raise_for_status()
                record['results'].append({'run_id': rid, 'method': 'existing authenticated cancel API', 'http_status': response.status_code})
            except Exception as error:
                # Identical existing cancel flag, only when the API is unavailable.
                # Never writes a result, counter or qualification decision.
                with DB() as db:
                    run = db.get(Run, rid)
                    if run and run.title.startswith('National2026:') and run.status in ('running', 'queued'):
                        run.cancel_requested = True; db.commit()
                record['results'].append({'run_id': rid, 'method': 'cancel_requested fallback', 'error': str(error)[:200]})
        for _ in range(30):
            with DB() as db:
                active = list(db.scalars(select(Run.id).where(Run.id.in_(ids), Run.status.in_(['queued', 'running'])))) if ids else []
            if not active: break
            time.sleep(0.5)
        record.update(checked_at=now().isoformat(), still_active=active)
finally:
    with DB() as db:
        existing = db.get(Session, session_id)
        if existing: db.delete(existing); db.commit()
    (audit / 'deadline-cancellation.json').write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(record), flush=True)
