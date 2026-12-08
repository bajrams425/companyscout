"""Verify the actual downloaded release workbook against its frozen API rows."""
import json
import re
import sys
import zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'services/backend'))
from app.benchmark import read_table
from app.quality import quality_metrics,MANAGEMENT,OWNER,DIRECTOR,PERSON_LABEL

folder=Path('data/release-acceptance');key='full-run-corrected' if (folder/'full-run-corrected.json').exists() else 'full-run'
report=json.loads((folder/(key+'.json')).read_text(encoding='utf-8'))
path=folder/(key+'.xlsx');rows,meta=read_table(path,'Companies')
qualified={r['company_id']:r for r in report['rows'] if r['outcome']=='qualified'}
assert len(rows)==len(qualified) and {r['Company ID'] for r in rows}==set(qualified),'Companies sheet must contain every qualified snapshot and no review/excluded rows.'
checks=0
for row in rows:
    d=qualified[row['Company ID']]['data']
    def expect(column,value):
        global checks
        if value in (None,[],{},''):expected=''
        elif isinstance(value,(list,dict)):expected=json.dumps(value,ensure_ascii=False)
        else:expected=str(value)
        assert row[column]==expected,(row['Company ID'],column,row[column],expected)
        checks+=1
    for column,key in [('Legal name','legal_name'),('Legal form','legal_form'),('Registered address','registered_address'),
                       ('Business profiles','profiles'),('Services / specialities','services'),('Explicit service areas','service_areas'),
                       ('Collected at','collected'),('Registration evidence status','registration_status'),('Impressum URLs','legal_notice_urls')]:expect(column,d.get(key))
    roles=d.get('roles',[])
    expect('Owner / shareholder entities',[r for r in roles if OWNER.search(r['title'])])
    expect('Management (actual titles)',[r for r in roles if MANAGEMENT.search(r['title'])])
    expect('Company email','; '.join(c['value'] for c in d['contacts'] if c['kind']=='email' and c.get('association')=='company'))
    expect('Company phone','; '.join(c['value'] for c in d['contacts'] if c['kind']=='phone' and c.get('association')=='company'))
    expect('Owner email (explicit)','; '.join(r['email'] for r in roles if OWNER.search(r['title']) and r.get('email')))
    expect('Qualification status','qualified')
    assert not any(PERSON_LABEL.fullmatch(r['name']) for r in roles if r.get('entity_type')=='person')
    for contact in d['contacts']:
        assert any(e.get('field')=='contacts' and isinstance(e.get('value'),dict) and e['value'].get('value')==contact['value'] and e.get('retrieved') and e.get('url','').startswith(('http://','https://')) for e in d['evidence']),(d['legal_name'],contact)
    for role in roles:
        if role.get('email'):
            assert any(e.get('field')=='roles.email' and e.get('value')==role['email'] and role['name'] in e.get('context','') for e in d['evidence']),(d['legal_name'],role)
sources,_=read_table(path,'Sources')
for row in rows:
    proofs=[s for s in sources if s['Company ID']==row['Company ID']]
    assert proofs and all(p['Source URL / reference'] and p['Retrieved at'] for p in proofs)
metrics,_=read_table(path,'Quality metrics');expected=quality_metrics(report['rows'])
assert {r['Metric']:int(r['Companies with field']) for r in metrics}==expected['counts']
assert all(int(r['Qualified companies'])==len(qualified) for r in metrics)
review,_=read_table(path,'Needs review')
assert len(review)==sum(r['outcome']=='needs_review' for r in report['rows'])
assert all(not ('Impressum' in r['Reasons'] or 'legal form' in r['Reasons']) for r in review if r['Assessment coverage'].startswith('Not assessed'))
with zipfile.ZipFile(path) as z:
    assert z.testzip() is None
    sheets=[n for n in z.namelist() if re.fullmatch(r'xl/worksheets/sheet\d+\.xml',n)]
    assert len(sheets)==8
    assert all(b'<f>' not in z.read(n) and b'<f ' not in z.read(n) for n in sheets)
out={'status':'passed','run_id':report['run']['id'],'workbook':path.name,'company_rows':len(rows),'review_rows':len(review),'field_equality_checks':checks,
     'sheets':8,'crc':'passed','formula_cells':meta['formula_cells_ignored_or_flagged'],
     'source_rows':len(sources),'qualified_only':True,'unknown_fields_blank':True,'contact_source_evidence':'all qualified contact values have retained URL/time evidence',
     'limits':'Field equality and evidence references do not establish registry accuracy, deliverability or correctness of every source statement.'}
(folder/'excel-acceptance.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print(json.dumps(out,indent=2))
