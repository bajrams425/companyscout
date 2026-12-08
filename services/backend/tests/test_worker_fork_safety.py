"""A warm RQ parent must never lend its PostgreSQL session to a workhorse."""
import json
import os
import subprocess
import sys
import zipfile

import pytest
from sqlalchemy import select, text

from app import db as database
from app.config import settings
from app.db import DB, Export
from app.jobs import queue
from .test_integration import environment, persist_fixture


def test_fork_pool_reset_never_closes_parent_connections(monkeypatch):
    calls = []
    monkeypatch.setattr(database.engine, 'dispose', lambda **kwargs: calls.append(kwargs))
    database.reset_connection_pool_after_fork()
    assert calls == [{'close': False}]


def export_from_real_workhorse(run_id):
    """Importable isolated fixture; actual production XLSX generation is used."""
    if os.environ.get('RUN_INTEGRATION') != '1':
        raise RuntimeError('Explicit isolated infrastructure is required.')
    from app.exporting import generate_export
    with DB() as db:
        backend_pid = db.scalar(text('SELECT pg_backend_pid()'))
        for export in db.scalars(select(Export).where(Export.run_id == run_id)):
            export.valid = False
        db.commit()
    export_id = generate_export(run_id)
    return {'backend_pid': backend_pid, 'export_id': export_id}


@pytest.mark.integration
@pytest.mark.skipif(os.environ.get('RUN_INTEGRATION') != '1', reason='Explicit isolated infrastructure required')
def test_two_rq_exports_use_fresh_child_connections_and_preserve_warm_parent(environment):
    from rq import Queue
    from rq.serializers import JSONSerializer
    from .test_executive_export import sheet_xml, NS
    _, run_id = environment
    persist_fixture(run_id)
    connection = queue().connection
    q = Queue('fork-safety-' + run_id, connection=connection, serializer=JSONSerializer)
    jobs = [q.enqueue('tests.test_worker_fork_safety.export_from_real_workhorse', run_id, job_timeout=90)
            for _ in range(2)]
    # This is the same warm-parent/fork boundary as startup recovery followed by
    # real RQ workhorses. Preparing statements makes accidental session sharing
    # observable, rather than relying only on a mocked disposal call.
    code = '''
import json,sys
from rq import Queue,Worker
from rq.serializers import JSONSerializer
from sqlalchemy import select,text
from app.db import DB,OutreachAddress
from app.jobs import queue
with DB() as db:
    db.connection().connection.driver_connection.prepare_threshold=0
    before=db.scalar(text('SELECT pg_backend_pid()'))
    for _ in range(8):list(db.scalars(select(OutreachAddress.email_key)))
worker=Worker([Queue(sys.argv[1],connection=queue().connection,serializer=JSONSerializer)],
              connection=queue().connection,serializer=JSONSerializer)
worker.work(burst=True,with_scheduler=False)
with DB() as db:after=db.scalar(text('SELECT pg_backend_pid()'))
print('PARENT_PROOF='+json.dumps({'before':before,'after':after}))
'''
    try:
        result = subprocess.run([sys.executable, '-c', code, q.name], capture_output=True, text=True, timeout=240)
        assert result.returncode == 0, result.stdout + result.stderr
        proof = json.loads(next(line.split('=', 1)[1] for line in result.stdout.splitlines()
                                if line.startswith('PARENT_PROOF=')))
        results = []
        for job in jobs:
            job.refresh()
            assert job.is_finished, (job.exc_info or '') + result.stdout + result.stderr
            results.append(job.return_value())
        assert proof['before'] == proof['after'], 'A child must not close or replace the parent connection.'
        assert len({proof['before'], *(r['backend_pid'] for r in results)}) == 3
        assert len({r['export_id'] for r in results}) == 2
        for outcome in results:
            path = settings.data_dir / 'exports' / (outcome['export_id'] + '.xlsx')
            with zipfile.ZipFile(path) as book:
                assert book.testzip() is None
                assert len(sheet_xml(book, 'Companies').findall('s:sheetData/s:row', NS)) == 2
                assert sheet_xml(book, 'Sources').find('s:sheetData', NS) is not None
        with DB() as db:
            versions = list(db.scalars(select(Export.version).where(Export.run_id == run_id).order_by(Export.version)))
            assert versions == [1, 2, 3]
    finally:
        for job in jobs:
            job.delete()
        q.delete()
