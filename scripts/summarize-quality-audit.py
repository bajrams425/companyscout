import json,re
from pathlib import Path
from bs4 import BeautifulSoup
root=Path('/reports');records=[]
for p in (root/'audit').glob('*.json'):
    audit=json.loads(p.read_text())
    pages=[]
    for page in audit['pages']:
        soup=BeautifulSoup(page['html'],'html.parser')
        for el in soup(['script','style','head','nav']):el.decompose()
        pages.append({'url':page['url'],'text':soup.get_text('\n',strip=True),'contacts':[{'href':a['href'],'label':a.get_text(' ',strip=True),'context':a.parent.get_text(' ',strip=True)[:500]} for a in soup.select('a[href^="mailto:"],a[href^="tel:"]')]})
    records.append({'name':audit['audited_company'],'id':audit['historical_company_id'],'pages':pages})
(root/'audit-text.json').write_text(json.dumps(records,ensure_ascii=False),encoding='utf-8')
print(json.dumps([{'name':r['name'],'pages':[p['url'] for p in r['pages']]} for r in records],ensure_ascii=True))
