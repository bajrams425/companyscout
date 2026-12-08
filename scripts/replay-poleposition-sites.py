"""Read-only extraction of bounded real captures with the production parser."""
import json,sys
from pathlib import Path
sys.path.insert(0,'/app')
from app.db import DB,Area
from app.discovery import import_csv
from app.extraction import extract,EXTRACTOR_VERSION
from app.geography import resolve_geometry
from app.qualification import QUALIFICATION_VERSION

folder=Path('/reports');spec=json.loads((folder/'profiles.json').read_text())
config={'geography_mode':'municipality','area_ids':[spec['area']['id']]}
with DB() as db:config['geometry'],config['areas']=resolve_geometry(config,db)
config['profiles']=spec['profiles'];config['legal_forms']=['GmbH'];result={}
for key,name,url in [('primary','PolePosition Solutions GmbH','https://polepositionsolutions.de/'),('automation','PolePosition Automation','https://poleposition-automation.de/'),('marketing','PolePosition Marketing','https://poleposition-marketing.de/')]:
    c=import_csv('name,website\n'+name+','+url+'\n',1)[0]
    crawl=json.loads((folder/'captures'/(key+'.json')).read_text());crawl['attempted']=True
    d=extract(c,crawl,config['profiles'],config['legal_forms'],config)
    result[key]=d
out={'extractor_version':EXTRACTOR_VERSION,'qualification_version':QUALIFICATION_VERSION,'rows':result}
suffix='fixed' if '--fixed' in sys.argv else 'baseline'
(folder/('capture-replay-'+suffix+'.json')).write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:{f:d.get(f) for f in ('legal_name','legal_form','registered_address','register_court','register_type','register_number','roles','contacts','locations','profiles','outcome','reasons')} for k,d in result.items()},ensure_ascii=True,indent=2))
