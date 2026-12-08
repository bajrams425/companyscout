"""Explain order/label differences; no new requests or production writes."""
import json,sys
from pathlib import Path
sys.path.insert(0,'/app');sys.path.insert(0,str(Path(__file__).parent))
from app.candidates import priority,website_info
folder=Path(sys.argv[1] if len(sys.argv)>1 else '/reports')
frozen=json.loads((folder/'frozen-cohorts.json').read_text())
old=next(r for r in frozen if r['id']=='16df207a-5350-424e-a4d3-2dfc2ed53896')
fresh=json.loads((folder/'berlin-both-20.json').read_text())
expected=[c['data'] for c in old['candidates'] if website_info(c['data'])[0] and c['data'].get('operating_status')!='permanently_closed']
expected=sorted(expected,key=lambda c:priority(c,old['config']['profiles']))[:20]
actual=[c for c in fresh['candidates'] if (c.get('crawl') or {}).get('attempted') and c['processing_decision']!='cache_reused']
before={c['source_id'] for c in expected};after={c['source_id'] for c in actual}
old_outcomes={sid:s for s in old['snapshots'] for sid in s['data'].get('candidate_ids',[])}
current={sid:r for r in fresh['rows'] for sid in r['data'].get('candidate_ids',[])}
changes=[]
for c in actual:
    a=old_outcomes.get(c['source_id']);b=current.get(c['source_id'])
    if a and b and a['outcome']!=b['outcome']:
        changes.append({'name':c['name'],'source_id':c['source_id'],'old_outcome':a['outcome'],'new_outcome':b['outcome'],'new_reasons':b['data']['reasons'],
                        'new_crawl':b['data'].get('crawl'),'legal_name':b['data'].get('legal_name'),'conflicts':b['data'].get('conflicts')})
result={'overlap':len(before&after),'expected_count':len(before),'actual_count':len(after),'dropped':[c['name'] for c in expected if c['source_id'] not in after],
        'newly_selected':[c['name'] for c in actual if c['source_id'] not in before],'changed_outcomes':changes}
(folder/'fresh-berlin-comparison.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
print(json.dumps({**result,'changed_outcomes':[{k:v for k,v in c.items() if k not in ('new_crawl',)} for c in changes]},ensure_ascii=True))
