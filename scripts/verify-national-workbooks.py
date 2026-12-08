"""Hash-bound, read-only structural/provenance QA of actual downloaded XLSX parts.

No database, HTTP, mailbox, workbook authoring or research. Previous unchanged
passed parts may be reused; newly archived parts are explicitly listed each run.
"""
import argparse
from collections import Counter
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit
import zipfile
from xml.etree import ElementTree as ET

backend=Path(__file__).resolve().parents[1]/'services'/'backend'
if backend.is_dir():sys.path.insert(0,str(backend))
from app.benchmark import read_table

NS={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
EXPECTED={'Kontakte','Unternehmen','Prüfung erforderlich','Quellen','Laufdetails','Companies','Quality metrics','Contacts','Sources','Run details','Licences and notices','Discovery candidates','Needs review'}


def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024**2),b''):h.update(block)
    return h.hexdigest()


def http(value):
    try:
        u=urlsplit(value);return u.scheme in ('http','https') and bool(u.hostname) and not u.username and not u.password
    except ValueError:return False


def inspect_part(path,item):
    checks=[];failures=[];rows={};metrics=Counter()
    def check(value,text):
        checks.append(text)
        if not value:failures.append(text)
    before=digest(path)
    check(item.get('download_http_status')==200,'Actual download recorded HTTP200')
    check(path.stat().st_size==item['bytes'],'Actual bytes match authenticated download metadata')
    check(before==item['sha256'],'Actual SHA256 matches authenticated download metadata')
    check(path.stat().st_size<=20*1024**2,'Workbook within20MiB partition budget')
    with zipfile.ZipFile(path) as z:
        infos=z.infolist();expanded=sum(i.file_size for i in infos)
        check(len(infos)<=200 and expanded<=64*1024**2,'Workbook members/expanded size within safe bounds')
        if expanded>64*1024**2:raise ValueError('Expanded workbook exceeds64MiB; read-only validation stopped.')
        check(not any(i.filename.endswith('.bin') or '/externalLinks/' in i.filename for i in infos),'No macros/external workbook links')
        wb=ET.fromstring(z.read('xl/workbook.xml'));sheets=wb.find('s:sheets',NS)
        names=[s.attrib['name'] for s in sheets];check(set(names)==EXPECTED and len(names)==13,'All13real application sheets preserved')
        rels=ET.fromstring(z.read('xl/_rels/workbook.xml.rels'));targets={r.attrib['Id']:r.attrib['Target'] for r in rels}
        styles=ET.fromstring(z.read('xl/styles.xml'))
        check(any(e.attrib.get('rgb')=='FF17365D' for e in styles.iter() if e.tag.endswith('}fgColor')),'Existing darkblue header style retained')
        for sheet in sheets:
            target=targets[sheet.attrib['{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id']]
            member=target.lstrip('/') if target.startswith('/') else 'xl/'+target
            formulas=0;freeze=False;filtered=False;count=0
            with z.open(member) as stream:
                for _,element in ET.iterparse(stream,events=('end',)):
                    tag=element.tag.rsplit('}',1)[-1]
                    if tag=='f':formulas+=1
                    if tag=='pane' and element.attrib.get('ySplit')=='1':freeze=True
                    if tag=='autoFilter':filtered=True
                    if tag=='row':count+=1;element.clear()
            check(formulas==0,'Literal cells/no formulas: '+sheet.attrib['name'])
            check(freeze and filtered,'Frozen/filterable header: '+sheet.attrib['name'])
            rows[sheet.attrib['name']]=max(0,count-1)
    companies,company_meta=read_table(path,'Companies');review,_=read_table(path,'Needs review')
    qualified={r['Company ID'] for r in companies};included=qualified|{r['Company ID'] for r in review}
    check(len(qualified)==len(companies),'No duplicate company IDs in qualified default sheet')
    check(all(r['Qualification status']=='qualified' and r['Legal name'] for r in companies),'Default Companies has qualified legal-name records only')
    check(all(r['Qualification status']=='needs_review' for r in review),'Review records stay in review worksheet')
    german,_=read_table(path,'Unternehmen')
    check({r['Unternehmens-ID'] for r in german}==qualified,'German company sheet has exactly qualified IDs')
    contacts,meta=read_table(path,'Kontakte');legacy,lmeta=read_table(path,'Contacts')
    check(len(meta['columns'])==63 and meta['columns'][4:6]==['E-Mail','Generate'],'63German columns and E-Mail/Generate adjacency')
    check(len(lmeta['columns'])==35 and lmeta['columns'][4:6]==['Email','Generate'],'35legacy columns and Email/Generate adjacency')
    check(all(r['Unternehmens-ID'] in qualified for r in contacts),'Default contacts belong only to qualified companies')
    check(len({(r['Unternehmens-ID'],r['Personen-ID']) for r in contacts})==len(contacts),'Qualified person IDs unique within company')
    check(all(r['Company ID'] in included for r in legacy),'Legacy contacts remain in explicit qualified/review scope')
    sources,_=read_table(path,'Quellen');english_sources,_=read_table(path,'Sources')
    check(all(r['Unternehmens-ID'] in included for r in sources),'German provenance retains an included company ID')
    check(all(r['Company ID'] in included for r in english_sources),'Legacy provenance retains an included company ID')
    for row in contacts:
        metrics['qualified_named_people']+=1
        if row['Erkannte Entscheidungsperson']=='true':metrics['identified_decision_makers']+=1
        if row['Relevante Entscheidungsperson']=='true':metrics['relevant_decision_makers']+=1
        key=row['Unternehmens-ID']+'/'+row['Personen-ID']
        check(row['Sent count'].isdigit() and int(row['Sent count'])>=0,'Preserved nonnegative sent counter: '+key)
        check(row['Do not contact'] in ('true','false'),'Explicit do-not-contact boolean: '+key)
        check(bool(row['Reason']),'Operational reason retained: '+key)
        check(row['Generate'] in ('','true','false'),'Tri-state Generate is explicit: '+key)
        if row['Priorität']:
            check(row['Priorität'] in ('P1','P2','P3') and row['Erkannte Entscheidungsperson']=='true','Recognized priority is separate from actual position: '+key)
            check(bool(row['Position']) and bool(row['Erfasst am']) and http(row['Quelle - Position']),'Priority has dated actual position source: '+key)
        if row['E-Mail'] and row['Generate']=='false':
            metrics['qualified_published_personal_email_rows']+=1
            check(row['E-Mail verification classification']=='publicly_attributed_work_email' and http(row['Quelle - E-Mail']),'Published email retains own source/classification: '+key)
            proofs=[r for r in sources if r['Unternehmens-ID']==row['Unternehmens-ID'] and r['Person']==row['Person'] and r['Feld'] in ('roles.email','operational.email_publication') and r['Veröffentlichter Wert'].casefold()==row['E-Mail'].casefold() and r['Abgerufen am'] and http(r['Quell-URL / Referenz'])]
            check(bool(proofs),'Published email has dated literal named proof: '+key)
        elif row['E-Mail'] and row['Generate']=='true':
            metrics['qualified_generated_unverified_rows']+=1
            check(row['E-Mail verification classification']=='generated_unverified' and not row['Quelle - E-Mail'],'Generated proposal is not falsely sourced as publication: '+key)
            check(bool(row['Email pattern']) and bool(row['Recorded pattern support count']),'Generated proposal retains observed model/support count: '+key)
        else:metrics['qualified_without_selected_individual_email_rows']+=1
    details,_=read_table(path,'Run details')
    check(any(r['Setting']=='Run ID' and r['Value']==item['run_id'] for r in details),'Workbook contains declared real Run ID')
    status=next((r['Value'] for r in details if r['Setting']=='Status'),None)
    check(status in ('completed','completed_with_warnings','cancelled','failed','interrupted'),'Workbook archived from an actual terminal checkpoint; interrupted/partial status stays explicit')
    check(digest(path)==before,'Source XLSX bytes unchanged after read-only QA')
    return {'path':str(path),'run_id':item['run_id'],'generation':item.get('generation'),'export_id':item.get('export_id'),
            'bytes':path.stat().st_size,'sha256':before,'status':'passed' if not failures else 'failed','checks':len(checks),'failures':failures,'sheet_count':len(names),'rows':rows,'metrics':dict(metrics),'terminal_research_status':status}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--directory',required=True);parser.add_argument('--output',required=True)
    parser.add_argument('--selection',help='Optional JSON list of fixed metadata filenames; absent freezes current complete metadata files at start')
    parser.add_argument('--previous',help='Reuse already passed hash-identical parts; inspect only newly archived parts')
    args=parser.parse_args();folder=Path(args.directory)
    selected=json.loads(Path(args.selection).read_text(encoding='utf-8-sig')) if args.selection else [p.name for p in sorted(folder.glob('*.json'))]
    if isinstance(selected,dict) and isinstance(selected.get('workbooks'),list):
        selected=[Path(row['path']).with_suffix('.json').name for row in selected['workbooks']]
    if not isinstance(selected,list) or any(not isinstance(name,str) or Path(name).name!=name for name in selected):raise ValueError('Selection must be fixed metadata basenames or an explicit current-workbook index.')
    prior=json.loads(Path(args.previous).read_text(encoding='utf-8-sig')) if args.previous else {}
    previous={r['sha256']:r for r in prior.get('parts',[]) if r.get('status')=='passed'}
    started=datetime.now(timezone.utc).isoformat();parts=[];new=0;reused=0
    for filename in selected:
        metadata=folder/filename;item=json.loads(metadata.read_text(encoding='utf-8-sig'))
        path=folder/(metadata.stem+'.xlsx')
        if not path.is_file():raise ValueError('Completed metadata has no matching actual XLSX: '+filename)
        sha=digest(path)
        if sha in previous and previous[sha]['run_id']==item['run_id'] and previous[sha].get('generation')==item.get('generation') and sha==item['sha256'] and item['bytes']==path.stat().st_size and item.get('download_http_status')==200:
            row={**previous[sha],'reused_unchanged_previous_checks':True};reused+=1
        else:row=inspect_part(path,item);new+=1
        row['download_metadata_sha256']=digest(metadata);row['metadata_file']=filename;parts.append(row)
    failures=[{'path':r['path'],'failures':r['failures']} for r in parts if r['failures']]
    report={'status':'passed' if not failures and parts else 'failed','started_at':started,'finished_at':datetime.now(timezone.utc).isoformat(),
            'fixed_metadata_selection':selected,'parts':parts,'newly_checked_parts':new,'reused_unchanged_parts':reused,'checks':sum(r['checks'] for r in parts),'failures':failures,
            'read_only':True,'no_network_database_mailbox_or_xlsx_authoring':True,'scope':'Only the explicitly hash-listed archived parts; later live runner parts are not covered. Structure/provenance consistency is not independent source accuracy, registry or deliverability verification.'}
    Path(args.output).parent.mkdir(parents=True,exist_ok=True);Path(args.output).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:report[k] for k in ('status','checks','newly_checked_parts','reused_unchanged_parts','failures')}))
    if report['status']!='passed':raise SystemExit(1)


if __name__=='__main__':main()
