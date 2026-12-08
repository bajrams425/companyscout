"""Bounded text-only parsing of permitted company PDFs and vCards.

These parsers never fetch links, run scripts, decrypt documents or perform OCR.
Their output is an escaped representation of published text, not invented facts.
"""
import html
import io
import json
import quopri
import re
import subprocess
import sys
from urllib.parse import unquote
from .network import FetchDenied,normalize_url

MAX_DOCUMENT_BYTES=2_000_000
MAX_TEXT=120_000
MAX_PDF_PAGES=10


def parse_pdf(body):
    from pypdf import PdfReader
    if len(body)>MAX_DOCUMENT_BYTES or not body.startswith(b'%PDF-'):raise ValueError('Invalid or oversized PDF.')
    reader=PdfReader(io.BytesIO(body),strict=True)
    if reader.is_encrypted:raise ValueError('Encrypted PDF withheld; no decryption attempted.')
    texts=[];links=[];used=0;warnings=[]
    if len(reader.pages)>MAX_PDF_PAGES:warnings.append('PDF inspection limited to first 10 pages.')
    for index,page in enumerate(reader.pages[:MAX_PDF_PAGES]):
        contents=page.get_contents()
        if contents is not None and len(contents.get_data())>4*1024**2:raise ValueError('PDF content stream exceeds parser budget.')
        text=page.extract_text() or ''
        if used+len(text)>MAX_TEXT:
            text=text[:MAX_TEXT-used];warnings.append('PDF text limit reached.')
        texts.append(text);used+=len(text)
        for ref in (page.get('/Annots') or [])[:100]:
            try:
                action=ref.get_object().get('/A') or {}
                uri=action.get('/URI')
                if isinstance(uri,str) and uri.startswith(('https://','http://','mailto:','tel:')) and len(uri)<1500:links.append(uri)
            except (ValueError,TypeError,AttributeError):continue
        if used>=MAX_TEXT:break
    text='\n'.join(texts)
    if not text.strip():raise ValueError('PDF has no extractable text; scanned documents require manual review.')
    rendered=''.join('<p>'+html.escape(line)+'</p>' for line in text.splitlines() if line.strip())
    # URI annotations are published links; retaining them does not associate
    # a mailbox with a person or cause a network request.
    rendered+=''.join('<a href="'+html.escape(url,quote=True)+'">'+html.escape(url)+'</a>' for url in dict.fromkeys(links))
    return {'document_type':'pdf','text':text,'html':'<article class="published-document">'+rendered+'</article>',
            'document_pages_inspected':min(len(reader.pages),MAX_PDF_PAGES),'document_warnings':warnings}


def pdf_payload(body):
    # PDF compression can expand far beyond its download size. Isolate the
    # parser so one malformed file cannot exhaust the crawler's process budget.
    try:
        proc=subprocess.run([sys.executable,'-m','app.documents','pdf'],input=body,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=7)
    except subprocess.TimeoutExpired as exc:raise FetchDenied('PDF text parser timed out; document withheld.') from exc
    if proc.returncode:raise FetchDenied('PDF text parser refused document: '+proc.stderr.decode(errors='replace')[-350:])
    if len(proc.stdout)>1_500_000:raise FetchDenied('PDF parsed output exceeds text budget.')
    try:return json.loads(proc.stdout)
    except ValueError as exc:raise FetchDenied('Invalid PDF parser output.') from exc


def _unescape(value):
    return re.sub(r'\\([nN,;\\])',lambda m:'\n' if m[1].lower()=='n' else m[1],value).strip()


def _structured(value):
    # Split structural delimiters before decoding escaped literal semicolons.
    parts=[];current=[];escaped=False
    for char in value:
        if char==';' and not escaped:parts.append(_unescape(''.join(current)));current=[];continue
        current.append(char)
        if char=='\\':escaped=not escaped
        else:escaped=False
    parts.append(_unescape(''.join(current)))
    return parts


def parse_vcard(body):
    if len(body)>MAX_DOCUMENT_BYTES:raise FetchDenied('vCard exceeds document budget.')
    text=body.decode('utf-8-sig',errors='replace')
    text=re.sub(r'\r?\n[ \t]','',text)
    text=re.sub(r'=\r?\n','',text)
    cards=[];fields=[];warnings=[];active=False
    def finish():
        if not fields:return
        values={}
        for name,params,value in fields:values.setdefault(name,[]).append((params,value))
        name=(values.get('FN') or [({},'')])[0][1]
        name_parts=[]
        if values.get('N'):name_parts=_structured(values['N'][0][1])
        if not name and name_parts:
            parts=(name_parts+['']*5)[:5]
            name=' '.join(p for p in [parts[3],parts[1],parts[2],parts[0],parts[4]] if p)
        if not name:return
        titles=[v for _,v in values.get('TITLE',[]) if v]
        organisation_parts=_structured((values.get('ORG') or [({},'')])[0][1])
        organisation_claims=[_structured(value) for _,value in values.get('ORG',[])]
        if len({parts[0].casefold() for parts in organisation_claims if parts and parts[0]})>1:
            warnings.append('Conflicting vCard organisation claims; company relationship requires review.')
        card={'name':name[:180],'name_components':name_parts,'title':' / '.join(titles),'titles':titles,
              'organisation':organisation_parts[0] if organisation_parts else '',
              'organisation_units':organisation_parts[1:],'organisation_components':organisation_parts,
              'organisation_full':' ; '.join(organisation_parts),'organisation_claims':organisation_claims,
              'emails':[],'phones':[],'urls':[],'salutation':None,'email_types':{},'phone_types':{}}
        # Salutation is used only if this value was actually published.
        for _,value in values.get('X-SALUTATION',[]):
            if value:card['salutation']=value[:60]
        for prop,key in [('EMAIL','emails'),('TEL','phones')]:
            for params,value in values.get(prop,[]):
                types=[v.upper() for v in params.get('TYPE','').split(',') if v]
                if 'HOME' in types and 'WORK' not in types:
                    warnings.append('Home/private vCard contact field withheld.');continue
                value=unquote(re.sub(r'^(?:mailto:|tel:)','',value,flags=re.I)).strip()
                if not value or any(ord(c)<32 for c in value):continue
                if prop=='EMAIL' and not re.fullmatch(r'[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+',value):continue
                if value not in card[key]:card[key].append(value)
                card['email_types' if prop=='EMAIL' else 'phone_types'][value]=types
        for _,value in values.get('URL',[]):
            try:url=normalize_url(value)
            except ValueError:continue
            if url not in card['urls']:card['urls'].append(url)
        cards.append(card)
    for line in text.splitlines():
        if line.upper()=='BEGIN:VCARD':fields=[];active=True;continue
        if line.upper()=='END:VCARD':
            if active:finish()
            fields=[];active=False
            if len(cards)>=10:break
            continue
        if not active:continue
        if ':' not in line or len(line)>10000:continue
        left,value=line.split(':',1);parts=left.split(';');name=parts[0].split('.')[-1].upper();params={}
        for part in parts[1:]:
            if '=' in part:
                key,val=part.split('=',1);params[key.upper()]=val.strip('"')
            elif part.upper() in ('WORK','HOME','PREF'):params['TYPE']=','.join(filter(None,[params.get('TYPE'),part]))
        if params.get('ENCODING','').upper()=='QUOTED-PRINTABLE':
            try:value=quopri.decodestring(value).decode(params.get('CHARSET','utf-8'),errors='replace')
            except (LookupError,ValueError):continue
        fields.append((name,params,(value if name in ('N','ORG') else _unescape(value))[:5000]))
    if not cards:raise FetchDenied('vCard contains no published named contact.')
    chunks=[]
    for card in cards:
        chunks.append('<article class="person"><h2>'+html.escape(card['name'])+'</h2>')
        for title in card['titles']:chunks.append('<p>'+html.escape(title)+'</p>')
        for organisation in card['organisation_claims']:chunks.append('<p>'+html.escape(' ; '.join(organisation))+'</p>')
        for key,prefix in [('emails','mailto:'),('phones','tel:'),('urls','')]:
            for value in card[key]:chunks.append('<a href="'+html.escape(prefix+value,quote=True)+'">'+html.escape(value)+'</a>')
        chunks.append('</article>')
    public_text='\n'.join(value for card in cards for value in [card['name'],*card['titles'],*[' ; '.join(parts) for parts in card['organisation_claims']],*card['emails'],*card['phones'],*card['urls']] if value)
    return {'document_type':'vcard','text':public_text[:MAX_TEXT],'html':''.join(chunks),'named_contacts':cards,'document_warnings':list(dict.fromkeys(warnings))}


if __name__=='__main__':
    import resource,signal
    resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU,(5,5));signal.alarm(6)
    try:
        body=sys.stdin.buffer.read(MAX_DOCUMENT_BYTES+1)
        print(json.dumps(parse_pdf(body),ensure_ascii=False))
    except Exception as exc:
        sys.stderr.write(str(exc)[:350]);sys.exit(1)
