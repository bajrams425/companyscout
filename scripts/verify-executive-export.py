"""Validate the actual API-downloaded workbook against the same run snapshots."""
import json
import argparse
import re
from collections import Counter
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from app.benchmark import read_table
from app.decision_makers import decision_makers_for
from app.quality import quality_metrics
from app.config import settings

FOLDER=settings.data_dir/'executive-validation'
NS={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
CORE=['Nr','Firma','Person','Position','E-Mail','Anrede','Hinweis','Telefon (Person)','Telefon (Firma)','Webseite','PLZ','Ort',
      'Quelle - Firma','Quelle - Person','Quelle - Position','Quelle - E-Mail','Quelle - Telefon','LinkedIn (Person)','LinkedIn (Firma)',
      'Mitarbeiter','Adresse (Handelsregister)','PLZ (HR)','Ort (HR)','Land','Zona']


def main():
    global FOLDER
    parser=argparse.ArgumentParser()
    parser.add_argument('--revision')
    args=parser.parse_args()
    if args.revision:
        if not re.fullmatch(r'[a-z][a-z0-9-]{1,30}',args.revision):raise SystemExit('Invalid local validation revision.')
        FOLDER=settings.data_dir/('executive-validation-'+args.revision)
    observed=json.loads((FOLDER/'observed.json').read_text())
    baseline=json.loads((FOLDER/'baseline.json').read_text())
    path=FOLDER/'contacts.xlsx'
    contacts,headers=read_table(path,'Kontakte')
    companies,_=read_table(path,'Unternehmen')
    old_companies,_=read_table(path,'Companies')
    legacy_contacts,_=read_table(path,'Contacts')
    qualified=[r for r in observed['rows'] if r['outcome']=='qualified']
    expected={(r['company_id'],p['person_id']):(r,p) for r in qualified for p in decision_makers_for(r['data'],r['company_id'])}
    assert headers['columns'][:25]==CORE
    assert len(contacts)==len(expected)
    assert len(companies)==len(qualified)==len(old_companies)
    assert {r['Unternehmens-ID'] for r in companies}=={r['company_id'] for r in qualified}
    seen=[]
    for row in contacts:
        company,person=expected[(row['Unternehmens-ID'],row['Personen-ID'])]
        assert row['Firma']==company['data']['legal_name'] and row['Person']==person['name']
        assert row['Position']=='; '.join(person['titles'])
        assert row['Quelle - Position']==(person.get('position_source_url') or person.get('person_source_url') or '')
        assert row['Telefon (Person)']==(person.get('phone') or '')
        assert row['E-Mail']==(person.get('email') or '')
        if row['E-Mail']:
            assert person['email_classification']=='publicly_attributed_work_email'
            assert row['Quelle - E-Mail']==person['email_source_url']
            assert person['email_source_url'] and person['collected'] and person['context']
            assert row['E-Mail'].casefold() not in {c['value'].casefold() for c in company['data'].get('contacts',[]) if c.get('kind')=='email' and c.get('association')=='company'}
            seen.append((company['company_id'],row['E-Mail'].casefold()))
            legacy=[r for r in legacy_contacts if r['Company ID']==company['company_id'] and r['Email'].casefold()==row['E-Mail'].casefold()]
            assert len(legacy)==1 and legacy[0]['Entity / name']==person['name']
        assert not any(row[k] for k in ['Adresse (Handelsregister)','PLZ (HR)','Ort (HR)'])
        assert row['Anrede']==(person.get('salutation') or '')
    assert len(seen)==len(set(seen)),'One mailbox must not be copied across managers.'
    assert len(observed['preview'])==min(10,len(qualified))
    assert {r['company_id'] for r in observed['filters']['attributed_email']}=={cid for (cid,_),(_,p) in expected.items() if p.get('email')}
    sheets=[];links=0;formula_count=0
    with ZipFile(path) as z:
        assert z.testzip() is None
        workbook=ET.fromstring(z.read('xl/workbook.xml'))
        sheets=[e.attrib['name'] for e in workbook.findall('s:sheets/s:sheet',NS)]
        assert sheets[:5]==['Kontakte','Unternehmen','Prüfung erforderlich','Quellen','Laufdetails']
        styles=z.read('xl/styles.xml').decode()
        assert all(value in styles for value in ('FF17365D','FFE2F0D9','FFFFF2CC','FFF2F5F9'))
        for name in z.namelist():
            if name.startswith('xl/worksheets/sheet') and name.endswith('.xml'):
                root=ET.fromstring(z.read(name));formula_count+=len(root.findall('.//s:f',NS))
                assert root.find('s:autoFilter',NS) is not None
                assert root.find('s:sheetViews/s:sheetView/s:pane',NS) is not None
                if name=='xl/worksheets/sheet1.xml':
                    assert root.find('s:sheetViews/s:sheetView/s:pane',NS).attrib.get('xSplit')=='3'
                    for cell in root.findall('s:sheetData/s:row/s:c',NS):
                        col=''.join(c for c in cell.attrib['r'] if c.isalpha())
                        row_number=int(''.join(c for c in cell.attrib['r'] if c.isdigit()))
                        if row_number>1 and col in ('H','I','K','V') and cell.find('s:v',NS) is not None:
                            assert cell.attrib.get('t')=='s','Phone/postcode values must be strings.'
            if name.endswith('.rels'):
                for e in ET.fromstring(z.read(name)):
                    if e.attrib.get('TargetMode')=='External':
                        assert e.attrib['Target'].startswith(('https://','http://'))
                        links+=1
        assert formula_count==0
    before=[{'outcome':'qualified','data':s['data']} for s in baseline['selection']]
    all_people=[p for _,p in expected.values()]
    fields=['email','phone','profile_url','salutation','person_source_url','position_source_url','collected','context']
    present={key:sum(bool(p.get(key)) for p in all_people) for key in fields}
    summary={'run_id':observed['run']['id'],'sample_method':baseline['method'],
             'baseline':quality_metrics(before),'fresh':observed['run']['quality'],
             'legacy_raw_role_email_companies':sum(any(p.get('email') for p in s['data'].get('roles',[])) for s in baseline['selection']),
             'person_field_completeness':{'people':len(all_people),'present':present,
                                          'missing_percentages':{k:round(100*(len(all_people)-v)/len(all_people),1) if all_people else None for k,v in present.items()}},
             'workbook':{'status':'PASS','sheets':sheets,'qualified_company_rows':len(companies),'person_rows':len(contacts),'individual_email_rows':len(seen),
                         'safe_external_links':links,'formula_cells':formula_count,'header_columns':25,'bytes':path.stat().st_size},
             'rows':[{'company_id':r['company_id'],'name':r['data'].get('legal_name'),'outcome':r['outcome'],'reasons':r['data'].get('reasons'),
                      'pages':r['data'].get('crawl',{}).get('page_count'),'errors':r['data'].get('crawl',{}).get('errors'),
                      'general_contacts':[c for c in r['data'].get('contacts',[]) if c.get('association')=='company'],
                      'people':decision_makers_for(r['data'],r['company_id'])} for r in observed['rows']]}
    (FOLDER/'verification.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    print(json.dumps({'run_id':summary['run_id'],'workbook':summary['workbook'],'person_field_completeness':summary['person_field_completeness'],'baseline_counts':summary['baseline']['counts'],'fresh_counts':summary['fresh']['counts']},ensure_ascii=False))


if __name__=='__main__':main()
