"""Deterministic read-only audit of retained three-city validation exports."""
import collections
import hashlib
import json
from pathlib import Path

ROOT = Path('data/release-acceptance')
ROOT.mkdir(parents=True, exist_ok=True)
SEED = 'CompanyScout release acceptance v1'


def digest(city, row):
    return hashlib.sha256((SEED+'|'+city+'|'+row['company_id']).encode()).hexdigest()


def main():
    reviews=[]; sample=[]; qualified=[]; cities={}
    for city in ('berlin','hamburg','munich'):
        report=json.loads(Path(f'data/quality-scale-validation/{city}-corrected.json').read_text(encoding='utf-8-sig'))
        rows=report['rows']; qs=[r for r in rows if r['outcome']=='qualified']
        qualified.extend({'city':city,**r} for r in qs)
        cities[city]={'run_id':report['run']['id'],'outcomes':dict(collections.Counter(r['outcome'] for r in rows))}
        for r in rows:
            if r['outcome']!='needs_review':continue
            d=r['data']; crawl=d.get('crawl',{}); skip=crawl.get('skip_reason')
            if skip=='website_limit': primary='not_attempted_budget'
            elif skip=='rejected_url':primary='rejected_url'
            elif skip=='missing_website' or not d.get('website'):primary='no_website'
            elif not crawl.get('page_count',len(crawl.get('page_manifest',[]))):primary='blocked_or_inaccessible'
            else:primary='assessed_insufficient_evidence'
            codes=[]
            if primary=='assessed_insufficient_evidence':
                if not d.get('legal_notice_urls'):codes.append('no_legal_notice')
                if not d.get('legal_form'):codes.append('unknown_legal_form')
                if not d.get('profiles'):codes.append('insufficient_profile')
                if not d.get('geographic_match'):codes.append('uncertain_geography')
                if not d.get('identity_match') or d.get('conflicts'):codes.append('conflicting_or_uncertain_identity')
                if not codes:codes.append('other_extraction_or_source_state')
            reviews.append({'city':city,'run_id':report['run']['id'],'company_id':r['company_id'],
                'name':d.get('trading_name'),'website':d.get('website'),'primary':primary,'evidence_gaps':codes,
                'attempted':crawl.get('attempted'),'pages':crawl.get('page_count',0),
                'errors':crawl.get('errors',[]),'original_reasons':d.get('reasons',[])})
        for r in sorted(qs,key=lambda r:digest(city,r))[:4]:
            sample.append({'city':city,'hash':digest(city,r),'selection':'four lowest SHA-256 per city',**r})
    # Additional risk checks are labelled separately and never pooled into accuracy.
    selected={r['company_id'] for r in sample}
    risk=[]
    for r in qualified:
        if any(t in (r['data'].get('legal_name') or '') for t in ('Layer-X','SustainIT','Eraneos','sbt solutions')) and r['company_id'] not in selected:
            risk.append({'selection':'targeted contact/identity anomaly',**r});selected.add(r['company_id'])
    out={'seed':SEED,'sample_method':'SHA-256(seed|city|company_id), four lowest per city; frozen historical inputs',
         'cities':cities,'review_primary':dict(collections.Counter(r['primary'] for r in reviews)),
         'attempted_evidence_gaps_nonexclusive':dict(collections.Counter(c for r in reviews for c in r['evidence_gaps'])),
         'reviews':reviews,'qualified':qualified,'sample':sample,'risk_sample':risk}
    (ROOT/'historical-audit.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:out[k] for k in ('review_primary','attempted_evidence_gaps_nonexclusive')},indent=2))
    print(json.dumps([{'city':r['city'],'name':r['data']['legal_name'],'id':r['company_id'],'selection':r['selection']} for r in sample+risk],ensure_ascii=True,indent=2))


if __name__=='__main__':main()
