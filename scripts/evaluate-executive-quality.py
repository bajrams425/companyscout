"""Offline production extraction/reader replay for the immutable sample."""
import copy
import json
import os
from pathlib import Path
from app.decision_makers import decision_makers_for,category_for,CONTACT_VERSION
from app.email_suggestions import suggest_email_patterns,MANAGER_CATEGORIES
from app.extraction import extract,identity_key,EXTRACTOR_VERSION
from app.quality import GENERAL,RESTRICTED

ROOT=Path('/audit')
OUTPUT=Path(os.environ.get('EXECUTIVE_QUALITY_OUTPUT_DIR','/audit'))


def contacts(row,data):
    people=decision_makers_for(data,row['company_id']);managers=[]
    for person in people:
        if not any(category_for(t) in MANAGER_CATEGORIES for t in person.get('titles') or [person.get('title') or '']):continue
        suggestion=None
        if person.get('email_classification')!='publicly_attributed_work_email' or not person.get('email'):
            suggestion=suggest_email_patterns(person,people,company_id=row['company_id'])
        managers.append({**copy.deepcopy(person),'suggestion_preview':suggestion})
    generic=sorted({c['value'] for c in data.get('contacts',[]) if c.get('kind')=='email' and
       (c.get('association')=='company' or GENERAL.match(c.get('value',''))) and not RESTRICTED.match(c.get('value',''))})
    return {**{k:row[k] for k in ('city','company_id','snapshot_id','source_run_id','name','website')},
            'people':people,'managers':managers,'generic_company_emails':generic,'company_conflicts':data.get('conflicts',[])}


def main():
    frozen=json.loads((ROOT/'frozen-data.json').read_text())['companies']
    selection=json.loads((ROOT/'selection.json').read_text())
    candidates={r['company_id']:r['candidate'] for r in json.loads((ROOT/'candidate-resolution.json').read_text())}
    captures={r['company_id']:r for r in json.loads((ROOT/'capture-results.json').read_text())['companies']}
    retained=[];fresh=[]
    for row in frozen:
        retained.append(contacts(row,row['data']))
        capture=captures.get(row['company_id'])
        if not capture:continue
        path=ROOT/'captures'/Path(capture['capture_path']).name
        if not path.exists():continue
        crawl=json.loads(path.read_text());source=candidates[row['company_id']]
        if not source:raise RuntimeError('No original discovery evidence for '+row['company_id'])
        candidate=copy.deepcopy(source['data'])
        assert candidate['source_id']==source['source_id']
        config=selection['source_runs'][row['source_run_id']]['filters']
        data=extract(candidate,crawl,config['profiles'],config['legal_forms'],config)
        old_key=identity_key(row['data'],candidate['source_id']);new_key=identity_key(data,candidate['source_id'])
        result={'city':row['city'],'company_id':row['company_id'],'snapshot_id':row['snapshot_id'],'source_run_id':row['source_run_id'],
           'original_name':row['name'],'original_website':row['website'],'old_identity_key':old_key,'fresh_identity_key':new_key,
           'exact_identity_key_match':old_key==new_key,'fresh_outcome':data['outcome'],'fresh_name':data.get('legal_name'),
           'crawl':capture,'data':data,'contacts':contacts(row,data)}
        fresh.append(result)
        print(json.dumps({'city':row['city'],'original':row['name'],'fresh':data.get('legal_name'),'outcome':data['outcome'],
              'identity_key_equal':old_key==new_key,'management_count':len(result['contacts']['managers']),
              'published_individual':sum(bool(m.get('email')) and m.get('email_classification')=='publicly_attributed_work_email' for m in result['contacts']['managers'])},ensure_ascii=False),flush=True)
    (OUTPUT/'retained-after-contacts.json').write_text(json.dumps({'contact_version':CONTACT_VERSION,'companies':retained},indent=2,ensure_ascii=False))
    (OUTPUT/'fresh-assessments.json').write_text(json.dumps({'contact_version':CONTACT_VERSION,'extractor_version':EXTRACTOR_VERSION,'companies':fresh},indent=2,ensure_ascii=False))


if __name__=='__main__':main()
