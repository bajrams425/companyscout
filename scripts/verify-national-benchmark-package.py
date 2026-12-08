"""Read-only package/XLSX consistency checks; no network, DB or XLSX authoring."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import zipfile
from xml.etree import ElementTree as ET

backend=Path(__file__).resolve().parents[1]/'services'/'backend'
if backend.is_dir():sys.path.insert(0,str(backend))
from app.benchmark import read_table

NS={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
SHEET_NAMES={'Kontakte','Unternehmen','Quellen','Prüfung erforderlich','Laufdetails','Companies','Quality metrics','Contacts','Sources','Run details','Licences and notices','Discovery candidates','Needs review'}


def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024**2),b''):h.update(chunk)
    return h.hexdigest()


def literal(value):
    if value is None:return ''
    if isinstance(value,bool):return str(value).lower()
    if isinstance(value,(dict,list)):return json.dumps(value,ensure_ascii=False)
    return str(value)


def json_rows(path):
    if not path.exists():return
    with path.open(encoding='utf-8') as stream:
        for line in stream:
            if len(line.encode('utf-8'))>16*1024**2:raise ValueError('Oversize package record.')
            yield json.loads(line)


def verify(package,output):
    folder=Path(package).resolve();output=Path(output).resolve()
    if folder==output or folder in output.parents:raise ValueError('Write verification outside the immutable package directory.')
    manifest=json.loads((folder/'manifest.json').read_text(encoding='utf-8-sig'))
    checks=[];failures=[];books=[]
    def check(condition,message):
        checks.append(message)
        if not condition:failures.append(message)
    check(manifest.get('status')=='complete','Dataset package completed without hidden partial-file failure')
    check(manifest.get('read_only_database') is True,'Dataset read-only transaction recorded')
    check(all(v is False for v in manifest.get('delivery_flags',{}).values()) and len(manifest.get('delivery_flags',{}))==4,'All four delivery/mailbox flags false')
    for item in manifest.get('files',[]):
        path=(folder/item['path']).resolve()
        check(folder in path.parents,'Manifest path remains within package: '+item['path'])
        if folder not in path.parents:continue
        check(path.is_file(),'Artifact exists: '+item['path'])
        if path.is_file():
            check(path.stat().st_size==item['bytes'],'Artifact byte count: '+item['path'])
            check(digest(path)==item['sha256'],'Artifact SHA-256: '+item['path'])
    with tempfile.TemporaryDirectory(prefix='companyscout-package-verification-') as temporary:
        db=sqlite3.connect(Path(temporary)/'expected.sqlite')
        db.executescript('''CREATE TABLE companies(run_id TEXT,company_id TEXT,outcome TEXT,name TEXT,PRIMARY KEY(run_id,company_id));
          CREATE TABLE people(run_id TEXT,company_id TEXT,person_id TEXT,name TEXT,expected TEXT,PRIMARY KEY(run_id,company_id,person_id));
          CREATE TABLE runs(run_id TEXT PRIMARY KEY,include_review INTEGER);''')
        observations=Counter()
        for row in json_rows(folder/'companies.jsonl'):
            observations[row['outcome']]+=1
            db.execute('INSERT INTO companies VALUES(?,?,?,?)',(row['run_id'],row['company_id'],row['outcome'],row.get('legal_name')))
            check(not row.get('identity_corroborated') or bool(row.get('data',{}).get('identity_match')),'Corroborated company preserves explicit identity_match: '+row['record_id'])
        for row in json_rows(folder/'decision-makers.jsonl'):
            db.execute('INSERT INTO people VALUES(?,?,?,?,?)',(row['run_id'],row['company_id'],row['person_id'],row['name'],json.dumps(row,ensure_ascii=False)))
            if row['generate'] is True:
                check(row['email_classification']=='generated_unverified' and not row.get('email_source_url'),'Suggestion stays unverified without target publication URL: '+row['record_id'])
            if row['email_classification']=='publicly_attributed_work_email':
                check(row['generate'] is False and bool(row.get('email_source_url')),'Publication distinct from suggestion: '+row['record_id'])
        for row in json_rows(folder/'runs.jsonl'):db.execute('INSERT INTO runs VALUES(?,?)',(row['run_id'],int(bool(row['config'].get('include_review')))))
        db.commit()
        for item in manifest.get('workbooks',[]):
            path=folder/item['path'];run_id=item['run_id'];result={'run_id':run_id,'path':item['path'],'sheets':[],'rows':{}}
            with zipfile.ZipFile(path) as z:
                infos=z.infolist()
                check(sum(i.file_size for i in infos)<=64*1024**2,'Expanded XLSX within64MiB: '+item['path'])
                check(not any(i.filename.endswith('.bin') or 'externalLinks/' in i.filename for i in infos),'No macros/external workbook links: '+item['path'])
                wb=ET.fromstring(z.read('xl/workbook.xml'));sheets=wb.find('s:sheets',NS)
                names=[s.attrib['name'] for s in sheets];result['sheets']=names
                expected_names=SHEET_NAMES-({'Needs review'} if 'Needs review' not in names else set())
                check(set(names)==expected_names and len(names) in (12,13),'All application sheets preserved: '+item['path'])
                rels=ET.fromstring(z.read('xl/_rels/workbook.xml.rels'));targets={r.attrib['Id']:r.attrib['Target'] for r in rels}
                for sheet in sheets:
                    target=targets[sheet.attrib['{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id']]
                    member=target.lstrip('/') if target.startswith('/') else 'xl/'+target
                    formula_count=0;freeze=False;autofilter=False;rows=0
                    with z.open(member) as stream:
                        for _,element in ET.iterparse(stream,events=('end',)):
                            local=element.tag.rsplit('}',1)[-1]
                            if local=='f':formula_count+=1
                            if local=='pane' and element.attrib.get('ySplit')=='1':freeze=True
                            if local=='autoFilter':autofilter=True
                            if local=='row':rows+=1;element.clear()
                    check(formula_count==0,'No formula execution cells: '+item['path']+'/'+sheet.attrib['name'])
                    check(freeze and autofilter,'Frozen/filterable header: '+item['path']+'/'+sheet.attrib['name'])
                    result['rows'][sheet.attrib['name']]=max(0,rows-1)
            company_rows,meta=read_table(path,'Companies')
            expected={r[0]:r[1] for r in db.execute("SELECT company_id,name FROM companies WHERE run_id=? AND outcome='qualified'",(run_id,))}
            check(len(company_rows)==len(expected),'Qualified-company row count agrees with actual snapshots: '+run_id)
            check({r['Company ID'] for r in company_rows}==set(expected),'Qualified company IDs agree with actual snapshots: '+run_id)
            for row in company_rows:
                check(row['Qualification status']=='qualified' and row['Legal name']==expected.get(row['Company ID']),'Qualified legal name/status: '+run_id+'/'+row['Company ID'])
            contact_rows,meta=read_table(path,'Kontakte')
            check(meta['columns'][4:6]==['E-Mail','Generate'],'Generate immediately follows E-Mail: '+run_id)
            check(len(meta['columns'])==63,'All63German contact columns preserved: '+run_id)
            expected_people={r[0]:json.loads(r[1]) for r in db.execute("SELECT p.person_id,p.expected FROM people p JOIN companies c USING(run_id,company_id) WHERE p.run_id=? AND c.outcome='qualified'",(run_id,))}
            check({r['Personen-ID'] for r in contact_rows}==set(expected_people),'Qualified person scope agrees with actual snapshots: '+run_id)
            for row in contact_rows:
                person=expected_people.get(row['Personen-ID'])
                if person is None:continue
                raw=person['person'];role=raw.get('business_profile_relevance') or {}
                values={'Unternehmens-ID':person['company_id'],'Person':person['name'],
                        'Position':'; '.join(dict.fromkeys(raw.get('titles') or [raw.get('title') or ''])),
                        'E-Mail':person.get('individual_email'),'Generate':person.get('generate'),
                        'Normalisierte Rollenkategorie':raw.get('role_category'),'Normalisierte Rolle':raw.get('normalized_role'),
                        'Priorität':raw.get('priority'),'Geschäftsprofil-Relevanz':role.get('status'),
                        'Erkannte Entscheidungsperson':raw.get('is_decision_maker'),'Relevante Entscheidungsperson':raw.get('is_relevant_decision_maker'),
                        'Erfasst am':raw.get('collected'),'Sent count':person.get('sent_count'),'Do not contact':person.get('do_not_contact'),'Reason':person.get('reason')}
                for field,value in values.items():check(row[field]==literal(value),'Frozen person/export parity: '+run_id+'/'+person['person_id']+'/'+field)
            legacy,meta=read_table(path,'Contacts')
            check(meta['columns'][4:6]==['Email','Generate'] and len(meta['columns'])==35,'Legacy35columns and Generate adjacency preserved: '+run_id)
            books.append(result)
        db.close()
    check({w['run_id'] for w in manifest.get('workbooks',[])}==set(manifest.get('run_ids',[])),'Actual authenticated workbook exists for each selected run checkpoint')
    report={'status':'passed' if not failures else 'failed','checks':len(checks),'failures':failures,'workbooks':books,
            'company_outcome_observations':dict(observations),'qualified_only_default':True if not failures else None,
            'no_network_or_mailbox_calls':True,'source_package_manifest_sha256':digest(folder/'manifest.json'),
            'limits':'Structural/source parity, not independent website accuracy, registry verification, deliverability or authorisation to send. Native Excel visual QA is recorded separately.'}
    output.parent.mkdir(parents=True,exist_ok=True);output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--package',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args();result=verify(args.package,args.output)
    print(json.dumps({'status':result['status'],'checks':result['checks'],'failures':result['failures'][:10],'workbooks':len(result['workbooks'])}))
    if result['failures']:raise SystemExit(1)


if __name__=='__main__':main()
