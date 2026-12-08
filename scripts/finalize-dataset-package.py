"""Local artifact checks, actual-PDF rasterization, manifest and portable ZIP."""
import csv
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from zipfile import ZipFile,ZIP_DEFLATED
from xml.etree import ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'data/dataset-package-tools'))
import pymupdf

NS={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
FILES=['dataset_overview.pdf','companyscout_dataset.xlsx','discovery_candidates.csv','source_records.jsonl','metadata.json','README.md','ATTRIBUTION.md']


def main():
    folder=Path(sys.argv[1]).resolve()
    if not folder.is_relative_to(ROOT/'data/exports/dataset-package'):raise ValueError('Package must stay under the intended export root.')
    for name in FILES:
        if not (folder/name).is_file():raise ValueError('Missing '+name)
    metadata=json.loads((folder/'metadata.json').read_text(encoding='utf-8'))
    work=folder.parent/'_working'/folder.name
    work.mkdir(parents=True,exist_ok=True)
    with (folder/'discovery_candidates.csv').open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f);rows=list(reader)
    records=[json.loads(line) for line in (folder/'source_records.jsonl').read_text(encoding='utf-8').splitlines() if line.strip()]
    def sensitive(obj):
        if isinstance(obj,dict):
            for k,v in obj.items():
                if str(k).casefold() in ('password','password_hash','database_url','valkey_url','session_secret','session_token','csrf','authorization','access_token','refresh_token'):
                    raise ValueError('Credential-like key found in artifact.')
                sensitive(v)
        elif isinstance(obj,list):
            for item in obj:sensitive(item)
        elif isinstance(obj,str):
            if re.search(r'(?:postgres(?:ql)?(?:\+psycopg)?|redis)://',obj,re.I):raise ValueError('Connection URL found in package.')
            for url in re.findall(r'https?://[^\s<>"\x27]+',obj):
                parsed=urlsplit(url)
                if parsed.username or parsed.password:raise ValueError('URL credentials found in package.')
                if any(k.casefold() in ('access_token','refresh_token','api_key','session_token','csrf','x-amz-signature') for k in parse_qs(parsed.query)):
                    raise ValueError('Credential-like URL query found in package.')
    sensitive(metadata)
    for row in rows:
        sensitive(row)
        for value in row.values():
            if value and re.match(r'^[\s\ufeff]*[=+@-]',value):raise ValueError('Unsafe formula-leading CSV cell.')
    for row in records:sensitive(row)
    with ZipFile(folder/'companyscout_dataset.xlsx') as z:
        assert z.testzip() is None
        strings=[''.join(e.itertext()) for e in ET.fromstring(z.read('xl/sharedStrings.xml'))] if 'xl/sharedStrings.xml' in z.namelist() else []
        for s in strings:sensitive(s)
        formulas=0
        for member in z.namelist():
            if re.fullmatch(r'xl/worksheets/sheet\d+\.xml',member):
                tree=ET.fromstring(z.read(member));formulas+=len(tree.findall('.//s:f',NS))
                assert tree.find('s:autoFilter',NS) is not None
                assert tree.find('s:sheetViews/s:sheetView/s:pane',NS) is not None
            elif member.endswith('.rels'):
                for rel in ET.fromstring(z.read(member)):
                    if rel.attrib.get('TargetMode')=='External':assert rel.attrib['Target'].startswith(('http://','https://'))
        assert formulas==0
    doc=pymupdf.open(folder/'dataset_overview.pdf')
    assert 2<=len(doc)<=3,'PDF must contain approximately 2–3 pages.'
    pdf_text='\n'.join(p.get_text() for p in doc)
    assert metadata.get('run_id',metadata.get('run',{}).get('id')) in pdf_text
    assert str(len(rows)) in pdf_text and str(len(records)) in pdf_text and 'PolePosition' in pdf_text
    sensitive(pdf_text)
    text_outside=[]
    for index,page in enumerate(doc):
        for block in page.get_text('dict')['blocks']:
            if block.get('type')!=0:continue
            for line in block.get('lines',[]):
                for span in line.get('spans',[]):
                    box=pymupdf.Rect(span['bbox'])
                    if box.x0<0 or box.y0<0 or box.x1>page.rect.width+.5 or box.y1>page.rect.height+.5:text_outside.append([index+1,span['text']])
        page.get_pixmap(matrix=pymupdf.Matrix(1.6,1.6),alpha=False).save(work/f'pdf-page-{index+1}.png')
    assert not text_outside,'Text extends outside PDF page.'
    (work/'pdf-extracted-text.txt').write_text(pdf_text,encoding='utf-8')
    reviewed='--visual-reviewed' in sys.argv[2:]
    validation={'status':'passed' if reviewed else 'checks_passed_pending_visual_review','pdf_pages':len(doc),'pdf_text_outside_page':0,'candidate_csv_rows':len(rows),'retained_source_record_lines':len(records),
                'workbook_formula_cells':formulas,'credential_scan':'passed: JSON/CSV/PDF/XLSX strings and URLs',
                'pdf_visual_inspection':'passed: all rendered PDF pages visually inspected' if reviewed else 'Rendered PNG pages require the operator visual check before delivery.'}
    metadata['artifact_validation']=validation
    metadata['archive']={'file':'companyscout_dataset.zip','contains':FILES,'note':'ZIP size/hash are verified externally; including them here would create a circular self-reference.'}
    manifest={name:{'bytes':(folder/name).stat().st_size,'sha256':hashlib.sha256((folder/name).read_bytes()).hexdigest()} for name in FILES if name!='metadata.json'}
    manifest['metadata.json']={'bytes':0,'note':'Self SHA-256 intentionally omitted to avoid circular self-reference.'}
    metadata['files']=manifest
    metadata['file_sizes_bytes']={name:item['bytes'] for name,item in manifest.items()}
    for _ in range(8):
        content=json.dumps(metadata,ensure_ascii=False,indent=2)+'\n'
        size=len(content.encode('utf-8'))
        if manifest['metadata.json']['bytes']==size:break
        manifest['metadata.json']['bytes']=size
        metadata['file_sizes_bytes']['metadata.json']=size
    else:raise ValueError('Self-size manifest failed to converge.')
    (folder/'metadata.json').write_text(content,encoding='utf-8',newline='')
    assert (folder/'metadata.json').stat().st_size==manifest['metadata.json']['bytes']
    zip_path=folder/'companyscout_dataset.zip'
    with ZipFile(zip_path,'w',compression=ZIP_DEFLATED,compresslevel=9) as z:
        for name in FILES:z.write(folder/name,arcname=name)
    with ZipFile(zip_path) as z:
        assert z.testzip() is None and z.namelist()==FILES
        for name in FILES:assert z.read(name)==(folder/name).read_bytes()
    result={**validation,'folder':str(folder),'archive_bytes':zip_path.stat().st_size,'archive_sha256':hashlib.sha256(zip_path.read_bytes()).hexdigest(),
            'files':manifest}
    (work/'artifact-validation.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':main()
