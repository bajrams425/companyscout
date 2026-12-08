"""Read frozen source snapshots and preserve a separate baseline; never sync."""
import copy
import hashlib
import json
from pathlib import Path
from sqlalchemy import select
from app.db import DB,Snapshot,Company,Candidate
from app.decision_makers import decision_makers_for,category_for,CONTACT_VERSION
from app.email_suggestions import suggest_email_patterns,MANAGER_CATEGORIES
from app.quality import GENERAL,RESTRICTED

ROOT=Path('/data/executive-contact-quality-20261120')


def main():
    selection=json.loads((ROOT/'selection.json').read_text())
    if (ROOT/'frozen-data.json').exists():raise SystemExit('Original frozen evidence already exists; do not replace it.')
    rows=[];baseline=[];manual=[];manual_ids={r['company_id'] for r in selection['manual_subset']}
    with DB() as db:
        for picked in selection['selected']:
            snapshot=db.get(Snapshot,picked['snapshot_id']);data=copy.deepcopy(snapshot.data)
            candidates=[]
            ids=data.get('candidate_ids') or []
            if ids:
                for c in db.scalars(select(Candidate).where(Candidate.id.in_(ids))):
                    candidates.append({'id':c.id,'run_id':c.run_id,'source_id':c.source_id,'status':c.status,'data':copy.deepcopy(c.data)})
            row={**picked,'name':data.get('legal_name') or data.get('trading_name'),'website':data.get('website'),
                 'data':data,'candidate_records':candidates,'snapshot_sha256':hashlib.sha256(json.dumps(data,sort_keys=True,default=str).encode()).hexdigest()}
            rows.append(row)
            people=decision_makers_for(data,picked['company_id'])
            managers=[]
            for p in people:
                if not any(category_for(t) in MANAGER_CATEGORIES for t in p.get('titles') or [p.get('title') or '']):continue
                suggestion=None
                if p.get('email_classification')!='publicly_attributed_work_email' or not p.get('email'):
                    suggestion=suggest_email_patterns(p,people,company_id=picked['company_id'])
                managers.append({**copy.deepcopy(p),'suggestion_preview':suggestion})
            generic=sorted({c['value'] for c in data.get('contacts',[]) if c.get('kind')=='email' and (c.get('association')=='company' or GENERAL.match(c.get('value',''))) and not RESTRICTED.match(c.get('value',''))})
            baseline.append({**picked,'name':row['name'],'website':row['website'],'people':people,'managers':managers,
                             'generic_company_emails':generic,'crawl':data.get('crawl',{}),'company_conflicts':data.get('conflicts',[])})
            if picked['company_id'] in manual_ids:
                excerpts=[]
                for proof in data.get('evidence',[]):
                    value={k:proof.get(k) for k in ('url','retrieved','context')}
                    if value.get('context') and value not in excerpts:excerpts.append(value)
                manual.append({**picked,'company_name':row['name'],'website':row['website'],
                               'page_manifest':data.get('crawl',{}).get('page_manifest',[]),
                               'retained_source_excerpts':excerpts,'original_html_pages':[],
                               'limitation':'Machine-selected retained source excerpts; not a complete original page or independent registry check.'})
    (ROOT/'frozen-data.json').write_text(json.dumps({'selection_sha256':selection['selection_sha256'],'companies':rows},indent=2,ensure_ascii=False))
    (ROOT/'baseline-contacts.json').write_text(json.dumps({'contact_version':CONTACT_VERSION,'companies':baseline},indent=2,ensure_ascii=False))
    (ROOT/'manual-source-pack.json').write_text(json.dumps({'selection_sha256':selection['selection_sha256'],'companies':manual},indent=2,ensure_ascii=False))
    print(json.dumps({'frozen_companies':len(rows),'manual_source_entries':len(manual),'baseline_version':CONTACT_VERSION,
                     'source_dates_preserved':True,'production_mutations':0}))


if __name__=='__main__':main()
