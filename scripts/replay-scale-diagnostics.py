import json,sys
from pathlib import Path
sys.path.insert(0,'/app')
from sqlalchemy import select
from app.db import DB,Run,Candidate
from app.extraction import extract
root=Path('/reports');original=json.loads((root/'berlin.json').read_text())
with DB() as db:
    run=db.get(Run,original['run']['id']);candidates=db.scalars(select(Candidate).where(Candidate.run_id==run.id)).all()
    rows=[]
    for path in sorted((root/'scale-audit').glob('*.json')):
        captured=json.loads(path.read_text());before=next(r['data'] for r in original['rows'] if r['company_id']==captured['historical_company_id'])
        candidate=next(c.data for c in candidates if c.source_id in before['candidate_ids'])
        current=extract(candidate,captured,run.config['profiles'],run.config['legal_forms'],run.config)
        rows.append({'candidate':candidate['name'],'historical':before,'current':current})
    (root/'scale-diagnostics.json').write_text(json.dumps(rows,ensure_ascii=False),encoding='utf-8')
    print(json.dumps([{'candidate':r['candidate'],'name':r['current']['legal_name'],'outcome':r['current']['outcome'],'roles':[(v['name'],v['title']) for v in r['current']['roles']],'reasons':r['current']['reasons']} for r in rows],ensure_ascii=True))
