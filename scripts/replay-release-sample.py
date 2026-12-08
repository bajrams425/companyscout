"""Read-only production extraction of captured sample HTML; no manual results."""
import json
import sys
from pathlib import Path
sys.path.insert(0,'/app')
from sqlalchemy import select
from app.db import DB, Candidate, Run
from app.extraction import extract,EXTRACTOR_VERSION
from app.quality import flags,quality_metrics

folder=Path('/reports');audit=json.loads((folder/'historical-audit.json').read_text())
captures=json.loads((folder/'sample-source-text.json').read_text());result=[]
with DB() as db:
    runs={city:db.get(Run,v['run_id']) for city,v in audit['cities'].items()}
    candidates={city:list(db.scalars(select(Candidate).where(Candidate.run_id==r.id))) for city,r in runs.items()}
    for row in audit['sample']+audit['risk_sample']:
        city=row['city']; d=row['data'];meta=captures[row['company_id']]
        crawl=json.loads((folder/'captures'/meta['capture']).read_text());crawl['attempted']=True
        candidate=next(c for c in candidates[city] if c.source_id in d['candidate_ids'])
        config=runs[city].config
        parsed=extract(candidate.data,crawl,config['profiles'],config['legal_forms'],config)
        result.append({'city':city,'company_id':row['company_id'],'selection':row['selection'],
            'historical':d,'current':parsed,'old_flags':flags(d),'new_flags':flags(parsed),
            'capture':meta['capture'],'sha256':meta['sha256']})
(folder/'sample-replay.json').write_text(json.dumps({'extractor':EXTRACTOR_VERSION,'rows':result},ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps([{'name':r['current']['legal_name'],'old_name':r['historical']['legal_name'],'outcome':r['current']['outcome'],
    'roles':[{'name':v['name'],'title':v['title']} for v in r['current']['roles']],
    'contacts':r['current']['contacts'],'reasons':r['current']['reasons']} for r in result],ensure_ascii=True,indent=2))
