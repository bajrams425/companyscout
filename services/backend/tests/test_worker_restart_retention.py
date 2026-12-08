"""A worker restart recovers jobs but never silently age-deletes source data."""
import hashlib
import os
import runpy
import tempfile
import time
from types import SimpleNamespace as NS

from app import cli,jobs,outreach
from app.config import settings


def test_worker_start_preserves_aged_exports_cache_and_export_records(monkeypatch,tmp_path):
    import redis,rq
    data=tmp_path/'data';(data/'extracts').mkdir(parents=True);(data/'exports').mkdir()
    temporary=tmp_path/'temporary';temporary.mkdir()
    retained_temporary=temporary/'scout-retained-fixture';retained_temporary.mkdir()
    files=[data/'extracts'/'old-source.parquet',data/'exports'/'old-export.xlsx',retained_temporary/'checkpoint.json']
    old=time.time()-45*86400
    for path in files:path.write_bytes(b'original retained bytes');os.utime(path,(old,old))
    os.utime(retained_temporary,(old,old))
    hashes={path:hashlib.sha256(path.read_bytes()).hexdigest() for path in files}
    export=NS(valid=True)
    class FakeDB:
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def execute(self,*args,**kwargs):pass
        def scalars(self,*args,**kwargs):return [export]
        def commit(self):pass
    monkeypatch.setattr(settings,'data_dir',data)
    monkeypatch.setattr(settings,'cache_days',14);monkeypatch.setattr(settings,'export_days',30)
    monkeypatch.setattr(tempfile,'gettempdir',lambda:str(temporary))
    monkeypatch.setattr(cli,'DB',FakeDB)
    events=[]
    monkeypatch.setattr(jobs,'recover',lambda:events.append('research_recovered'))
    monkeypatch.setattr(outreach,'recover_outreach',lambda:events.append('outreach_recovered'))
    monkeypatch.setattr(redis.Redis,'from_url',lambda *args,**kwargs:NS())
    class FakeWorker:
        def __init__(self,queues,**kwargs):assert queues==['research']
        def work(self,**kwargs):assert kwargs['with_scheduler'] is True;events.append('worker_started')
    monkeypatch.setattr(rq,'Worker',FakeWorker)
    runpy.run_module('app.worker',run_name='__main__')
    assert events==['research_recovered','outreach_recovered','worker_started']
    assert export.valid is True
    assert all(path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==digest for path,digest in hashes.items())
    # Explicit cleanup remains available and actually applies the documented
    # policy. Its effects are confined to this temporary fixture and fake DB.
    cli.cleanup()
    assert not (data/'extracts'/'old-source.parquet').exists()
    assert not (data/'exports'/'old-export.xlsx').exists()
    assert not retained_temporary.exists() and export.valid is False
