"""Bounded provider discovery only. Never creates a run or crawls a company."""
import copy,json,os,signal,subprocess,sys,tempfile,time
from pathlib import Path
sys.path.insert(0,'/app')
import psutil
from sqlalchemy import select
from app.db import DB,Run,Profile
from app.config import settings
from app.candidates import priority

with DB() as db:
    db.connection().exec_driver_sql('SET TRANSACTION READ ONLY')
    run=db.get(Run,'2935c30b-ea2d-4ae0-8e49-2fd5802d5657')
    reference=db.get(Run,'d326669a-dca5-4331-87be-3d3e243bf530')
    chosen=list(db.scalars(select(Profile).where(Profile.name.in_(['IT consulting','Marketing agencies & services'])).order_by(Profile.name)))
    assert len(chosen)==2
    config=copy.deepcopy(run.config);config.update(profiles=[{'id':p.id,'name':p.name,**p.config} for p in chosen],max_candidates=1000)
    dataset=copy.deepcopy(reference.dataset)
started=time.monotonic();peak=0
with tempfile.TemporaryDirectory(prefix='profile-discovery-only-') as temp:
    folder=Path(temp);inp=folder/'input.json';out=folder/'output.json'
    inp.write_text(json.dumps({'config':config,'dataset':dataset}),encoding='utf-8')
    process=subprocess.Popen([sys.executable,'-m','app.discovery',str(inp),str(out)],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,start_new_session=True)
    try:
        while process.poll() is None:
            try:peak=max(peak,psutil.Process(process.pid).memory_info().rss)
            except psutil.NoSuchProcess:pass
            if time.monotonic()-started>settings.discovery_seconds or peak>settings.discovery_memory_mb*1024**2:raise RuntimeError('Discovery validation exceeded normal process time/memory budget.')
            if sum(p.stat().st_size for p in folder.iterdir() if p.is_file())>300*1024**2:raise RuntimeError('Discovery validation exceeded normal temporary disk budget.')
            time.sleep(.2)
        if process.returncode:raise RuntimeError(process.stderr.read().decode(errors='replace')[-2500:])
        result=json.loads(out.read_text())
    finally:
        if process.poll() is None:
            os.killpg(process.pid,signal.SIGTERM)
            try:process.wait(timeout=3)
            except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
        process.stderr.close()
ordered=sorted(result['candidates'],key=lambda c:priority(c,config['profiles']))
target=next((c for c in ordered if c['source_id']=='8639ff9a-f514-4a95-84f3-1b14e32ace98'),None)
assert target is not None,'The real provider query did not return the saved record.'
report={'method':'Real production Overture discovery adapter; no research run or company website crawl',
        'release':dataset['release'],'profiles':config['profiles'],'max_candidates':config['max_candidates'],'area_ids':config['area_ids'],
        'metrics':result['metrics'],'target':target,'target_source_rank_before_cache_and_dedup':ordered.index(target)+1,
        'seconds':round(time.monotonic()-started,2),'sampled_peak_child_rss_mib':round(peak/1024**2,1),'company_website_attempts':0}
folder=settings.data_dir/'filter-diagnosis';folder.mkdir(exist_ok=True,parents=True)
(folder/'live-discovery-only.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k not in ('target','profiles')}))
