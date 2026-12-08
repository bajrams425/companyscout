"""Stream an authorised CSV into safe offline benchmark input parts. No network.

Each part retains headers and local IDs. Formula-triggering text receives an
apostrophe; already escaped CompanyScout CSV is not double-escaped. Original
input is never overwritten. This creates no research or validation claims.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil

MAX_INPUT_BYTES=256*1024**2
MAX_PART_BYTES=20*1024**2
MAX_ROWS=100000


def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024**2),b''):h.update(chunk)
    return h.hexdigest()


def safe(value):
    return "'"+value if re.match(r'^[\s\ufeff]*[=+\-@]',value) else value


def split_csv(source,output,rows_per_part=10000):
    source=Path(source).resolve();output=Path(output).resolve()
    if source.suffix.casefold()!='.csv' or not source.is_file() or source.stat().st_size>MAX_INPUT_BYTES:raise ValueError('Expected an authorised UTF-8 CSV, at most256MiB. Export XLSX references as CSV first.')
    if not 1<=rows_per_part<=10000:raise ValueError('Rows per part must be1–10,000.')
    if output==source or output in source.parents:raise ValueError('Output must be a distinct new directory, not an input ancestor.')
    if output.exists() and any(output.iterdir()):raise ValueError('Output directory must be new/empty; no prior files are overwritten.')
    output.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(output).free<512*1024**2:raise ValueError('At least512MiB free is required.')
    manifest={'status':'incomplete','source':str(source),'source_bytes':source.stat().st_size,'source_sha256':digest(source),
              'rows':0,'parts':[],'formula_escaped_values':0,'rows_per_part':rows_per_part,
              'semantics':'Exact source-row cohort, headers and values retained except an apostrophe before formula-triggering literal text. Use the same local IDs in company/person tables; no normalization or matching occurs.'}
    stream=None;part=None;count=0
    def close_part():
        nonlocal stream
        if stream:
            stream.close();stream=None
            part['bytes']=Path(output/part['path']).stat().st_size
            if part['bytes']>MAX_PART_BYTES:raise ValueError('A part exceeds20MiB; rerun into a new folder with fewer --rows.')
            part['sha256']=digest(output/part['path'])
    try:
        with source.open('r',encoding='utf-8-sig',newline='') as input_stream:
            sample=input_stream.read(10000);input_stream.seek(0)
            try:dialect=csv.Sniffer().sniff(sample,delimiters=',;\t')
            except csv.Error:dialect=csv.excel
            reader=csv.reader(input_stream,dialect)
            header=next(reader,None)
            if not header or len(header)>100 or len(set(h.strip().casefold() for h in header))!=len(header):raise ValueError('Missing, duplicate or excessive header fields.')
            for row in reader:
                if not any(row):continue
                count+=1
                if count>MAX_ROWS:raise ValueError('Input exceeds100,000rows; partition the original authorised cohort before this import.')
                if len(row)!=len(header):raise ValueError('CSV row width differs from header; preserve input for correction.')
                if stream is None or part['rows']==rows_per_part:
                    close_part();part={'path':f'part-{len(manifest["parts"])+1:04d}.csv','rows':0,'original_first_data_row':count+1}
                    manifest['parts'].append(part);stream=(output/part['path']).open('w',encoding='utf-8-sig',newline='')
                    writer=csv.writer(stream);escaped_header=[safe(value) for value in header];writer.writerow(escaped_header)
                    manifest['formula_escaped_values']+=sum(a!=b for a,b in zip(header,escaped_header))
                values=[safe(v) for v in row];manifest['formula_escaped_values']+=sum(a!=b for a,b in zip(row,values))
                writer.writerow(values);part['rows']+=1;part['original_last_data_row']=count+1
                if part['rows']%100==0 and stream.tell()>MAX_PART_BYTES:raise ValueError('A part exceeds20MiB; use fewer --rows in a new folder.')
        close_part();manifest.update(status='complete',rows=count)
        (output/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
        return manifest
    except BaseException as exc:
        if stream:stream.close()
        manifest.update(rows=count,error=type(exc).__name__+': '+str(exc))
        (output/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
        raise


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source');parser.add_argument('--output',required=True);parser.add_argument('--rows',type=int,default=10000)
    args=parser.parse_args();result=split_csv(args.source,args.output,args.rows)
    print(json.dumps({'status':result['status'],'rows':result['rows'],'parts':len(result['parts']),'formula_escaped_values':result['formula_escaped_values']}))


if __name__=='__main__':main()
