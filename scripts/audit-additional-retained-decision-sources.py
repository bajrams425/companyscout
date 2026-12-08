"""Separate real extraction control for additional saved originals, no network.

Source captures are copied byte-for-byte before inspecting expanded contacts.
Each legal company is extracted independently with its original candidate and
filters. Sharing a host or capture is never permission to join legal entities.
"""
import copy
import json
import runpy
from pathlib import Path
from datetime import datetime,timezone
from app.extraction import extract,identity_key,EXTRACTOR_VERSION
from app.decision_makers import CONTACT_VERSION

ROOT=Path('/audit')


def timestamp(value):
    try:
        parsed=datetime.fromisoformat(value.replace('Z','+00:00'))
        return parsed.replace(tzinfo=parsed.tzinfo or timezone.utc).timestamp()
    except (ValueError,AttributeError,TypeError):return None


def main():
    selected=json.loads((ROOT/'additional-originals-selection.json').read_text())
    cohort={r['company_id']:r for r in json.loads((ROOT/'baseline-cohort-data.json').read_text())['companies']}
    configs=json.loads((ROOT/'selection.json').read_text())['source_runs']
    candidates={r['company_id']:r['candidate'] for r in json.loads((ROOT/'candidate-resolution.json').read_text())}
    read_people=runpy.run_path('/scripts/audit-decision-maker-discovery.py')['person_rows']
    source_hashes=read_people.__globals__['source_hashes']
    continuity=runpy.run_path('/scripts/build-executive-quality-cohort.py')['continuity']
    results=[]
    for rec in selected['companies']:
        row=cohort[rec['company_id']];capture=json.loads((ROOT/rec['copy']).read_text())
        pages=[p for p in capture.get('pages',[]) if isinstance(p,dict) and timestamp(p.get('retrieved')) is not None]
        omitted=[p.get('url') for p in capture.get('pages',[]) if isinstance(p,dict) and timestamp(p.get('retrieved')) is None]
        if not pages:
            results.append({'company_id':row['company_id'],'name':row['name'],'status':'unknown_source_collection_date','dropped_undated_urls':omitted});continue
        candidate=candidates[row['company_id']];assert candidate
        config=configs[row['source_run_id']]['filters']
        crawl=copy.deepcopy(capture);crawl['pages']=pages
        data=extract(candidate['data'],crawl,config['profiles'],config['legal_forms'],config)
        # The source was acquired earlier. Never label an offline replay as a
        # new website collection. Per-field proof dates stay exactly unchanged.
        data['collected']=max(pages,key=lambda p:timestamp(p['retrieved']))['retrieved']
        assessment={'exact_identity_key_match':identity_key(row['data'],candidate['source_id'])==identity_key(data,candidate['source_id'])}
        link=continuity(row['data'],data,assessment)
        result={**{k:row[k] for k in ('company_id','city','source_run_id','snapshot_id','name','website')},
                'capture':rec,'data':data,'contacts':read_people(row,data),'identity_link':link,
                'actual_outcome':data['outcome'],'source_mode':'additional_retained_originals','new_public_requests':0,
                'dropped_undated_urls':omitted}
        results.append(result)
        print(json.dumps({'company':row['name'],'observed_identity':data.get('legal_name'),'outcome':data['outcome'],
              'identity_link':link['status'],'people':len(result['contacts']['people']),
              'relevant':sum(p.get('is_relevant_decision_maker') is True for p in result['contacts']['people'])},ensure_ascii=False),flush=True)
    (ROOT/'additional-retained-assessments.json').write_text(json.dumps({'contact_version':CONTACT_VERSION,
       'extractor_version':EXTRACTOR_VERSION,'source_hashes':source_hashes(),'new_public_requests':0,'method':'Additional saved originals, separate evidence layer, no implicit identity merge or website access.','companies':results},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
