"""Bounded independent source capture for the eight historical qualified sites.
Uses the real production crawler. Does not write company results or qualification.
"""
import json,sys,subprocess,time
from pathlib import Path
sys.path.insert(0,'/app')
from app.jobs import terminate
from app.config import settings

root=Path('/reports');scale='--scale' in sys.argv
folder=root/('scale-audit' if scale else 'audit');folder.mkdir(parents=True,exist_ok=True)
original=json.loads(Path('/data-reports/quality-scale-validation/berlin.json' if scale else '/data-reports/coverage-validation/both.json').read_text())
for row in original['rows']:
    if row['outcome']!='qualified':continue
    d=row['data'];out=folder/(row['company_id']+'.json')
    if scale and not any(x in d['legal_name'] for x in ('Cross ALM','Gothaer','Bechtle')):continue
    if out.exists():continue
    started=time.monotonic()
    proc=subprocess.Popen([sys.executable,'-m','app.crawler',d['website'],'8',str(out),'30'],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,start_new_session=True)
    try:
        proc.wait(timeout=settings.company_seconds+10)
        if proc.returncode:raise RuntimeError(proc.stderr.read().decode(errors='replace')[-1200:])
    finally:terminate(proc);proc.stderr.close()
    result=json.loads(out.read_text())
    result['audited_company']=d['legal_name'];result['historical_company_id']=row['company_id'];result['elapsed_seconds']=round(time.monotonic()-started,2)
    out.write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8')
    print(json.dumps({'name':d['legal_name'],'pages':len(result.get('pages',[])),'requests':result.get('requests'),'errors':result.get('errors')},ensure_ascii=True),flush=True)
