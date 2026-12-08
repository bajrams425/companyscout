"""Run frozen baseline and current production extraction on identical real HTML."""
import json,sys,importlib.util,hashlib
from pathlib import Path
sys.path.insert(0,'/app')
from app.db import DB,Run,Candidate
from sqlalchemy import select
from app.extraction import extract
from app.quality import quality_metrics

root=Path('/reports');spec=importlib.util.spec_from_file_location('app._audit_baseline',root/'baseline-extraction.py')
baseline=importlib.util.module_from_spec(spec);spec.loader.exec_module(baseline)
with DB() as db:
    run=db.get(Run,'2f57d490-b82b-4e35-93fa-bfe2eb416c8a');config=run.config
    candidates=db.scalars(select(Candidate).where(Candidate.run_id==run.id)).all()
    results=[]
    for path in sorted((root/'audit').glob('*.json')):
        crawl=json.loads(path.read_text());old=json.loads(Path('/data-reports/coverage-validation/both.json').read_text())
        snapshot=next(r for r in old['rows'] if r['company_id']==crawl['historical_company_id'])
        c=next(c.data for c in candidates if c.source_id in snapshot['data']['candidate_ids'])
        before=baseline.extract(c,crawl,config['profiles'],config['legal_forms'],config)
        after=extract(c,crawl,config['profiles'],config['legal_forms'],config)
        results.append({'historical':snapshot['data'],'baseline':before,'current':after,'html_sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
    report={'results':results,'baseline_metrics':quality_metrics([{'outcome':r['baseline']['outcome'],'data':r['baseline']} for r in results]),
            'current_metrics':quality_metrics([{'outcome':r['current']['outcome'],'data':r['current']} for r in results])}
    (root/'audit-replay.json').write_text(json.dumps(report,ensure_ascii=False),encoding='utf-8')
    print(json.dumps([{'name':r['current']['legal_name'],'address':r['current']['registered_address'],'email':[(c['value'],c['association']) for c in r['current']['contacts'] if c['kind']=='email'],'outcome':r['current']['outcome']} for r in results],ensure_ascii=True))
