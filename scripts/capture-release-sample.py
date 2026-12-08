"""Sequential, bounded public-source checks. Never writes production results."""
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path
sys.path.insert(0,'/app')
from app.jobs import terminate
from app.config import settings
from bs4 import BeautifulSoup

folder=Path('/reports'); captures=folder/'captures';captures.mkdir(exist_ok=True)
audit=json.loads((folder/'historical-audit.json').read_text())
seen={}
for row in audit['sample']+audit['risk_sample']:
    d=row['data']; url=d['website'];key=hashlib.sha256(url.encode()).hexdigest()[:16]
    out=captures/(key+'.json')
    if not out.exists():
        started=time.monotonic()
        proc=subprocess.Popen([sys.executable,'-m','app.crawler',url,'8',str(out),'30'],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,start_new_session=True)
        try:
            proc.wait(timeout=settings.company_seconds+10)
            if proc.returncode:raise RuntimeError(proc.stderr.read().decode(errors='replace')[-1000:])
        finally:terminate(proc);proc.stderr.close()
        result=json.loads(out.read_text());result['elapsed_seconds']=round(time.monotonic()-started,2)
        out.write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8')
    result=json.loads(out.read_text());texts=[]
    for page in result.get('pages',[]):
        soup=BeautifulSoup(page['html'],'html.parser')
        for tag in soup(['script','style','svg','noscript','head']):tag.decompose()
        texts.append({'url':page['url'],'retrieved':page.get('retrieved'),
                      'text':soup.get_text(' ',strip=True),'links':[a.get('href') for a in soup.select('a[href^="mailto:"],a[href^="tel:"]')]})
    seen[row['company_id']]={'name':d['legal_name'],'city':row['city'],'capture':out.name,'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),
        'pages':texts,'requests':result.get('requests'),'errors':result.get('errors'),'elapsed_seconds':result.get('elapsed_seconds')}
    (folder/'sample-source-text.json').write_text(json.dumps(seen,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'company':d['legal_name'],'pages':len(texts),'requests':result.get('requests'),'errors':result.get('errors')},ensure_ascii=True),flush=True)
