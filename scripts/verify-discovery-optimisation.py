"""Validate actually downloaded workbooks and frozen queue invariants, offline."""
import json,sys,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'services/backend'))
if Path('/app/app').exists():sys.path.insert(0,'/app')
from app.benchmark import read_table
from app.quality import MANAGEMENT,OWNER

folder=Path(sys.argv[1] if len(sys.argv)>1 else 'data/discovery-optimisation');checks=[];prior={}
files=[p for p in folder.glob('*-both-*.json') if p.stem.split('-')[-1].isdigit()]
for file in sorted(files,key=lambda p:(p.name.split('-both-')[0],int(p.stem.split('-')[-1]))):
    p=json.loads(file.read_text(encoding='utf-8'));run=p['run'];rows=p['rows'];path=file.with_suffix('.xlsx')
    companies,_=read_table(path,'Companies');reviews,_=read_table(path,'Needs review');discovery,_=read_table(path,'Discovery candidates')
    q=[r for r in rows if r['outcome']=='qualified'];review=[r for r in rows if r['outcome']=='needs_review']
    assert p['workbook']['status']==200
    assert len(companies)==len(q)==run['counters']['qualified']
    assert len(reviews)==len(review)==run['counters']['needs_review']
    assert len(p['preview'])==min(10,len(q)) and {r['company_id'] for r in p['preview']}=={r['Company ID'] for r in companies[:10]}
    by_id={r['Company ID']:r for r in companies};field_checks=0
    def literal(value):return '' if value in (None,[],{},'') else json.dumps(value,ensure_ascii=False) if isinstance(value,(dict,list)) else str(value)
    for result in q:
        d=result['data'];row=by_id[result['company_id']]
        for column,key in [('Legal name','legal_name'),('Legal form','legal_form'),('Registered address','registered_address'),('Business profiles','profiles'),('Services / specialities','services'),('Explicit service areas','service_areas'),('Impressum URLs','legal_notice_urls'),('Registration evidence status','registration_status'),('Collected at','collected')]:
            assert row[column]==literal(d.get(key)),(file.name,column);field_checks+=1
        assert row['Qualification status']=='qualified' and d['identity_match'] and d['geographic_match'] and d['profiles'] and d['legal_form'] in run['config']['legal_forms'] and not d.get('conflicts')
        for column,kind in [('Company email','email'),('Company phone','phone')]:
            assert row[column]=='; '.join(c['value'] for c in d['contacts'] if c['kind']==kind and c.get('association')=='company');field_checks+=1
        assert row['Management (actual titles)']==literal([r for r in d['roles'] if MANAGEMENT.search(r['title'])])
        assert row['Owner / shareholder entities']==literal([r for r in d['roles'] if OWNER.search(r['title'])]);field_checks+=2
        assert row['Owner email (explicit)']=='; '.join(r['email'] for r in d['roles'] if OWNER.search(r['title']) and r.get('email'));field_checks+=1
        for field in ('legal_name','legal_form','profiles'):
            assert any(e['field']==field and e.get('url') and e.get('retrieved') for e in d['evidence']),(d['legal_name'],field)
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        assert all(b'<f>' not in z.read(n) for n in z.namelist() if n.startswith('xl/worksheets/sheet'))
    ids={c['source_id'] for c in p['candidates']}
    assert ids=={r['Candidate ID'] for r in discovery}
    assert all(r['Saved queue order'] for r in discovery)
    assert run['counters']['requests']+run['counters'].get('uncertain_request_ceiling',0)<=10000
    assert not any(r['data'].get('crawl',{}).get('skip_reason')=='website_limit' for r in review)
    old=prior.get(run['id']);frozen_checks=0
    if old:
        before={c['source_id']:c for c in old['candidates']};after={c['source_id']:c for c in p['candidates']}
        assert before.keys()==after.keys()
        for sid,c in before.items():
            other=after[sid]
            assert (c['queue_order'],c['priority'],c['source_records'])==(other['queue_order'],other['priority'],other['source_records'])
            if c['status']=='done':assert other['status']=='done' and c['crawl']==other['crawl'],'Completed candidate was revisited.'
            frozen_checks+=1
        assert old['run']['dataset']['source_metrics']==run['dataset']['source_metrics'],'Continuation repeated discovery.'
    prior[run['id']]=p
    checks.append({'file':file.name,'run_id':run['id'],'companies':len(companies),'review_rows':len(reviews),'candidate_rows':len(discovery),'preview_rows':len(p['preview']),
                   'qualified_field_checks':field_checks,'frozen_candidate_checks':frozen_checks,'crc':'passed','formula_cells':0})
(folder/'excel-and-queue-validation.json').write_text(json.dumps(checks,indent=2),encoding='utf-8')
print(json.dumps(checks))
