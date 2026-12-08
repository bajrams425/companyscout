"""Frozen discovery pools, old/new orders and explicitly incomplete outcomes."""
import json,sys,importlib.util
from pathlib import Path
sys.path.insert(0,'/app')
from app.candidates import folded,website_info,priority,priority_details

def old_details(c,profiles):
    def strength(r):
        tax=r.get('taxonomy') or {};keys={k for p in profiles for k in p['taxonomy']}
        base=max(int(tax.get('primary') in keys)*2,int(bool(keys.intersection((tax.get('hierarchy') or [])+(tax.get('alternates') or [])))),r.get('osm_profile_strength',0))
        return max(base,r.get('discovery_profile_strength',0))
    import re
    records=c.get('discovery_records') or [c]
    text=folded(' '.join(str(r.get(k) or '') for r in records for k in ('name','description'))+' '+' '.join(str((r.get('osm_tags') or {}).get('description') or '') for r in records))
    matched={k for p in profiles for k in p['keywords'] if re.search(r'\b'+re.escape(folded(k))+r'\b',text)}
    hint=c.get('cache_hint') or {};geo=c.get('geographic_match') and c.get('coordinates') and c.get('source_adapter') in ('osm','overture')
    return min(36,12*max(map(strength,records)))+min(20,10*len({folded(k) for k in matched}))+25*bool(website_info(c)[0])+10*({'overture','osm'}<={r.get('source_adapter') for r in records})+9*bool(geo)+6*bool(hint.get('identity'))+8*bool(hint.get('profile'))-12*bool(hint.get('failed_crawl'))

def old_priority(c,profiles):
    return (c.get('operating_status')=='permanently_closed',not bool(website_info(c)[0]),-old_details(c,profiles),-float(c.get('confidence') or 0),c['source_id'])

def compare(folder):
    runs=json.loads((folder/'frozen-cohorts.json').read_text());report=[]
    selected=[r for r in runs if r['id'] in ['b96ee598-87dc-41ed-915a-45142faa94e7','a08ae0f3-6636-4ba5-b95f-6069ae0aa586','edc4846c-96f1-4081-92fa-2b890d2c144e','4706690f-584a-4a4a-8fcc-285ed1512c27','16df207a-5350-424e-a4d3-2dfc2ed53896']]
    for run in selected:
        cs=[c['data'] for c in run['candidates']];profiles=run['config']['profiles']
        origin=next((r for r in runs if r['id']==run['config'].get('evidence_replay_of')),run)
        cached={c['source_id'] for c in origin['candidates'] if c['data'].get('processing_decision')=='cache_reused'}
        old=sorted(cs,key=lambda c:old_priority(c,profiles));new=sorted(cs,key=lambda c:priority(c,profiles))
        outcomes={sid:s for s in run['snapshots'] for sid in s['data'].get('candidate_ids',[]) if s['data'].get('crawl',{}).get('attempted') and s['data'].get('crawl',{}).get('skip_reason')!='website_limit'}
        curves={}
        for label,order in [('old',old),('new',new)]:
            eligible=[c for c in order if website_info(c)[0] and c.get('operating_status')!='permanently_closed']
            curves[label]=[]
            for n in (20,50,100):
                cohort=[];attempts=0
                for c in eligible:
                    cohort.append(c)
                    if c['source_id'] not in cached:attempts+=1
                    if attempts>=n:break
                known=[outcomes[c['source_id']] for c in cohort if c['source_id'] in outcomes]
                qualified={s['company_id'] for s in known if s['outcome']=='qualified'}
                curves[label].append({'budget':n,'selected':len(cohort),'attempt_slots':attempts,'cached_results':sum(c['source_id'] in cached for c in cohort),'known':len(known),'unknown':len(cohort)-len(known),'qualified_lower_bound':len(qualified),'complete':len(known)==len(cohort)})
        examples=[]
        for c in old:
            s=outcomes.get(c['source_id'])
            if 'poleposition' not in (c.get('name') or '').casefold() and (not s or s['outcome']!='qualified' or len(examples)>=6):continue
            examples.append({'name':c.get('name'),'source_id':c['source_id'],'websites':c.get('websites'),'old_rank':old.index(c)+1,'new_rank':new.index(c)+1,'old_score':old_details(c,profiles),'new_priority':priority_details(c,profiles),'outcome':s['outcome'] if s else 'not_assessed'})
        report.append({'id':run['id'],'title':run['title'],'n':len(cs),'curves':curves,'examples':examples})
    (folder/'ranking-comparison.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps([{'title':r['title'],'examples':[(e['name'],e['old_rank'],e['new_rank']) for e in r['examples']],'curves':r['curves']} for r in report],ensure_ascii=True))

if __name__=='__main__':compare(Path(sys.argv[1] if len(sys.argv)>1 else '/data/discovery-optimisation'))
