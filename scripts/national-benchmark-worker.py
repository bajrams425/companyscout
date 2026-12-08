"""Production research worker with mail hard traps and bounded audit-only copies.

Copies are made AFTER the normal restricted subprocess succeeds. No candidates,
webpages, extraction fields or qualification outcomes are injected or altered.
"""
import gzip
import hashlib
import json
import runpy
import shutil
import sys
from pathlib import Path

sys.path.insert(0, '/app')
import app.mail_transport as mail


def forbidden(*args, **kwargs):
    raise RuntimeError('National research benchmark forbids all mailbox/provider access')


mail._graph_client = forbidden
mail._smtp_connect = forbidden
mail._imap_connect = forbidden

from app import jobs
from app.config import settings
from app.db import DB, Run, now
from sqlalchemy import select

assert not any(getattr(settings, key) for key in (
    'outreach_enable_prospects', 'outreach_outbound_delivery_enabled',
    'outreach_automatic_delivery_enabled', 'outreach_mailbox_access_enabled'))
assert not (settings.outreach_secrets_dir.exists() and any(settings.outreach_secrets_dir.iterdir()))

AUDIT = Path('/audit')
CAPTURE_LIMIT = 2 * 1024 ** 3
original_child = jobs.child


def audited_child(module, args, run_id, seconds, memory_mb, temp_dir):
    result = original_child(module, args, run_id, seconds, memory_mb, temp_dir)
    if module not in ('app.crawler', 'app.discovery', 'app.osm_discovery'):
        return result
    if module == 'app.crawler':
        source = Path(args[2]); token = Path(args[4]).stem if len(args) > 4 else source.stem
    else:
        source = Path(args[1]); token = module.rsplit('.', 1)[-1]
    if not source.exists(): return result
    folder = AUDIT / 'source-captures'
    folder.mkdir(exist_ok=True)
    stored = sum(p.stat().st_size for p in folder.rglob('*.gz'))
    with DB() as db:
        counters = db.scalars(select(Run.counters).where(Run.title.like('National2026:%')))
        attempts = sum((r or {}).get('websites_attempted', 0) for r in counters)
    chosen = module != 'app.crawler' or attempts <= 500 or int(hashlib.sha256(str(token).encode()).hexdigest(), 16) % 20 == 0
    if not chosen or stored >= CAPTURE_LIMIT: return result
    destination = folder / str(run_id) / (str(token) + '.json.gz')
    destination.parent.mkdir(exist_ok=True)
    if destination.exists(): return result
    if source.stat().st_size + stored > CAPTURE_LIMIT: return result
    with source.open('rb') as stream: digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    with source.open('rb') as incoming, gzip.open(destination, 'wb', compresslevel=1) as outgoing:
        shutil.copyfileobj(incoming, outgoing, 1024 * 1024)
    record = {'run_id': str(run_id), 'module': module, 'candidate_generation_token': token,
              'path': str(destination.relative_to(AUDIT)), 'raw_bytes': source.stat().st_size,
              'gzip_bytes': destination.stat().st_size, 'raw_sha256': digest,
              'copied_after_production_subprocess': True, 'copied_at': now().isoformat(),
              'selection': 'all first500 website attempts, then fixedSHA256 one-in20; discovery outputs always until2GiB cap'}
    with (AUDIT / 'source-capture-index.jsonl').open('a', encoding='utf-8') as output:
        output.write(json.dumps(record, ensure_ascii=False) + '\n')
    return result


jobs.child = audited_child
runpy.run_module('app.worker', run_name='__main__')
