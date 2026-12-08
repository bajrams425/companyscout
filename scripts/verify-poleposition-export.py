"""Check real authenticated API previews and downloaded XLSX files, no writes to DB."""
import json,re,sys,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'services/backend'))
from app.benchmark import read_table
from app.quality import phone_key,flags

folder=Path('data/poleposition-validation');results={}
for key,expected in [('fixed-primary',0),('fixed-automation',1),('fixed-marketing',0),('final-combined',0)]:
    p=json.loads((folder/(key+'.json')).read_text(encoding='utf-8'))
    path=folder/(key+'.xlsx');rows,meta=read_table(path,'Companies')
    assert p['workbook']['status']==200 and len(rows)==expected
    assert len(p['preview'])==expected and len(p['preview'])<=10
    assert all(r['outcome']=='qualified' for r in p['preview'])
    q=[r for r in p['rows'] if r['outcome']=='qualified']
    assert {r['Company ID'] for r in rows}=={r['company_id'] for r in q}
    review,_=read_table(path,'Needs review')
    assert len(review)==sum(r['outcome']=='needs_review' for r in p['rows'])
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        sheets=[n for n in z.namelist() if re.fullmatch(r'xl/worksheets/sheet\d+\.xml',n)]
        assert len(sheets)==8 and all(b'<f>' not in z.read(n) for n in sheets)
    if key=='fixed-automation':
        d=q[0]['data'];row=rows[0]
        assert d['legal_name']==row['Legal name']=='PolePosition Solutions GmbH'
        assert d['legal_form']==row['Legal form']=='GmbH'
        assert (d['register_court'],d['register_type'],d['register_number'])==('Hannover','HRB','225375')
        assert d['registered_address']==row['Registered address']=='Vahrenwalder Strasse 269 A, 30179 Hannover'
        assert row['Company email']=='eMail@PolePositionSolutions.de'
        assert '+495111322030' in {phone_key(v.strip()) for v in row['Company phone'].split(';')}
        assert len(d['roles'])==1 and d['roles'][0]['name']=='Oliver Redschlag'
        assert d['roles'][0]['title']=='Vertreten durch (geschäftsführender Gesellschafter)'
        assert not d['roles'][0]['email'] and not row['Director email (published)'] and not row['Owner email (explicit)']
        assert d['registration_status']==row['Registration evidence status']=='published_on_website'
        assert flags(d)['general_email'] and flags(d)['explicit_owners'] and not flags(d)['management_email']
        assert row['Management (actual titles)'] and row['Owner / shareholder entities'] and row['Business profiles']
        assert not any(l.get('street')=='Königinstrasse 28' for l in d['locations'])
        for field in ('legal_name','legal_form','registered_address','register_court','register_type','register_number','roles','contacts','services','profiles','locations'):
            assert any(e['field']==field and e['url'].startswith('https://poleposition-automation.de/') and e['retrieved'] for e in d['evidence']),field
        sources,_=read_table(path,'Sources');assert any(r['Source URL / reference'].endswith('/impressum/') for r in sources)
    if key=='final-combined':
        assert len(p['rows'])==1
        d=p['rows'][0]['data'];assert d['legal_name'] is None and d['registered_address'] is None
        assert {c['value'] for c in d['published_legal_names']}=={'PolePosition Solutions GmbH','PolePosition Marketing GmbH'}
        assert len({r['source_id'] for c in p['candidates'] for r in c['source_records']})==2
        assert 'A.Sommer@PolePositionSolutions.de' in {c['value'] for c in d['contacts']}
        assert len(d['profiles'])==2
    results[key]={'run_id':p['run']['id'],'download_http':p['workbook']['status'],'companies_rows':len(rows),
        'review_rows':len(review),'preview_rows':len(p['preview']),'crc':'passed','formula_cells':meta['formula_cells_ignored_or_flagged']}
(folder/'excel-validation.json').write_text(json.dumps({'status':'passed','runs':results},indent=2),encoding='utf-8')
print(json.dumps(results,indent=2))
