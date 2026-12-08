"""Contact-blind sampling only: no snapshot payload or contact columns are read."""
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from sqlalchemy import select
from app.db import DB, Run, Snapshot, Company

FOLDER=Path('/data/executive-contact-quality-20261120')
SEED='CompanyScout executive quality 2026-11-20 v1|'
MANUAL='CompanyScout executive manual audit v1|'
CITIES={'Berlin':'municipality:110000000000','Hannover':'municipality:032410001001','Hamburg':'municipality:020000000000'}


def main():
    FOLDER.mkdir(exist_ok=True)
    target=FOLDER/'selection.json'
    if target.exists():raise SystemExit('Frozen selection already exists; it must not be silently replaced.')
    pools=defaultdict(dict);runs={}
    with DB() as db:
        for run in db.scalars(select(Run).order_by(Run.created,Run.id)):
            if run.status not in ('completed','completed_with_warnings') or run.config.get('source') not in ('overture','osm','both'):continue
            city=next((city for city,area in CITIES.items() if run.config.get('area_ids')==[area] and run.config.get('geography_mode')=='municipality'),None)
            if city is None:continue
            # Payload deliberately excluded. Original qualification is eligibility,
            # not an assertion that later contact claims are accurate.
            records=db.execute(select(Snapshot.id,Snapshot.company_id).join(Company,Company.id==Snapshot.company_id)
                .where(Snapshot.run_id==run.id,Snapshot.outcome=='qualified',Company.suppressed==False).order_by(Snapshot.id)).all()
            if not records:continue
            runs[run.id]={'id':run.id,'title':run.title,'created':str(run.created),'status':run.status,'filters':run.config}
            for sid,cid in records:pools[city][cid]={'city':city,'company_id':cid,'snapshot_id':sid,'source_run_id':run.id}
    selected=[];seen=set();manual=[];population={}
    for city in CITIES:
        ordered=sorted(pools[city].values(),key=lambda row:hashlib.sha256((SEED+city+'|'+row['company_id']).encode()).hexdigest())
        population[city]=ordered
        eligible=[row for row in ordered if row['company_id'] not in seen]
        if len(eligible)<20:raise SystemExit('Insufficient contact-blind population for '+city+': '+str(len(eligible)))
        chosen=eligible[:20]
        for row in chosen:
            row={**row,'selection_hash':hashlib.sha256((SEED+city+'|'+row['company_id']).encode()).hexdigest()}
            selected.append(row);seen.add(row['company_id'])
        manual.extend(sorted(chosen,key=lambda row:hashlib.sha256((MANUAL+city+'|'+row['company_id']).encode()).hexdigest())[:5])
    result={'created':datetime.now(timezone.utc).isoformat(),'selection_rule':SEED+'{city}|{company_id}',
        'manual_rule':MANUAL+'{city}|{company_id}','contact_fields_read_before_freeze':False,'selected':selected,
        'manual_subset':manual,'population':population,'source_runs':runs,'municipalities':CITIES,
        'limits':{'companies':60,'per_city':20,'manual_per_city':5,'followup_websites':12,'followup_per_city':4,'pages_per_site':8,'requests_per_site':30,'site_concurrency':1}}
    result['selection_sha256']=hashlib.sha256(json.dumps(selected,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    target.write_text(json.dumps(result,indent=2,ensure_ascii=False,default=str))
    print(json.dumps({'frozen':True,'selection_sha256':result['selection_sha256'],'total':len(selected),
        'cities':{city:{'eligible_unique':len(population[city]),'selected':20,'manual':5} for city in CITIES},
        'source_run_ids':sorted({row['source_run_id'] for row in selected})},indent=2))


if __name__=='__main__':main()
