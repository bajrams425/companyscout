"""Read-only database selection for a stratified national research benchmark.

Writes audit artifacts only. Does not create runs, download source data, enqueue
jobs, alter profiles, inspect contact completeness, or invoke mailbox code.
"""
import hashlib
import json
from collections import Counter,defaultdict
from pathlib import Path
from sqlalchemy import select,text
from shapely.geometry import shape
from app.db import DB,Area,Profile,Run,now
from app.schemas import LEGAL_FORMS
from app.config import settings
from app.osm_discovery import regional_catalog,SUPPORTED_KEYS

SEED='CompanyScout national geography 2026-11-20 v1'
OUT=settings.data_dir/'national-benchmark-20261120'

# Qualitative settlement strata are predeclared, not inferred from company or
# email yields. BKG imports retain no population column; no numeric population
# category is claimed. Each exact name is resolved against the stored state.
SELECTION={
 'Schleswig-Holstein':['Kiel','Neumünster','Bordesholm'],
 'Hamburg':['Hamburg'],
 'Niedersachsen':['Hannover','Celle','Lachendorf'],
 'Bremen':['Bremen','Bremerhaven'],
 'Nordrhein-Westfalen':['Köln','Soest','Bad Sassendorf'],
 'Hessen':['Frankfurt am Main','Marburg','Cölbe'],
 'Rheinland-Pfalz':['Mainz','Landau in der Pfalz','Kirchheimbolanden'],
 'Baden-Württemberg':['Stuttgart','Schwäbisch Hall','Gaildorf'],
 'Bayern':['München','Ansbach','Dinkelsbühl'],
 'Saarland':['Saarbrücken','St. Ingbert','Perl'],
 'Berlin':['Berlin'],
 'Brandenburg':['Potsdam','Eberswalde','Bad Belzig'],
 'Mecklenburg-Vorpommern':['Rostock','Wismar','Dummerstorf'],
 'Sachsen':['Dresden','Freiberg','Oederan'],
 'Sachsen-Anhalt':['Magdeburg','Halberstadt','Osterwieck'],
 'Thüringen':['Erfurt','Weimar','Bad Berka'],
}
NORMAL_PROFILES=['Business & management consulting','IT consulting','Marketing consulting','Marketing agencies & services','Process automation & IT consulting','Industrial & engineering consulting']


def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()


def key(value):return hashlib.sha256((SEED+'|'+value).encode()).hexdigest()


def stage_quotas(target,states,selected):
    """Soft cumulative targets; deficits remain visible, never filled by raw rows."""
    per,remainder=divmod(target,len(states));state_order=sorted(states,key=key)
    result=[]
    for state in states:
        state_target=per+int(state in state_order[:remainder]);rows=[r for r in selected if r['state']==state]
        base,extra=divmod(state_target,len(rows));order=sorted(rows,key=lambda r:key(r['id']))
        for row in rows:result.append({'area_id':row['id'],'state':state,'municipality':row['name'],'stratum':row['stratum'],'cumulative_soft_investigation_target':base+int(row in order[:extra])})
    assert sum(r['cumulative_soft_investigation_target'] for r in result)==target
    return result


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    with DB() as db:
        db.execute(text('SET TRANSACTION READ ONLY'))
        states=list(db.scalars(select(Area).where(Area.kind=='state').order_by(Area.ags)))
        assert len(states)==16 and {a.name for a in states}==set(SELECTION)
        frame=[{'id':a.id,'ags':a.ags,'ars':a.ars,'name':a.name,'state':a.state,'district':a.district,'reserve_hash':key(a.id)}
               for a in db.scalars(select(Area).where(Area.kind=='municipality').order_by(Area.ags))]
        assert len(frame)==10939
        chosen=[]
        for state in states:
            for index,name in enumerate(SELECTION[state.name]):
                matches=list(db.scalars(select(Area).where(Area.kind=='municipality',Area.state==state.name,Area.name==name)))
                if len(matches)!=1:raise ValueError('Municipality selection is not unique: '+state.name+' / '+name)
                area=matches[0];geometry=shape(area.geometry)
                if geometry.is_empty or not geometry.is_valid:raise ValueError('Stored boundary is invalid: '+area.id)
                if state.name in ('Berlin','Hamburg'):stratum='city_state_only'
                elif state.name=='Bremen':stratum='city_state_anchor' if index==0 else 'city_state_secondary'
                else:stratum=('metropolitan_anchor','secondary_city','smaller_municipality')[index]
                chosen.append({'id':area.id,'ags':area.ags,'ars':area.ars,'name':area.name,'state':area.state,'state_id':state.id,'district':area.district,
                    'stratum':stratum,'size_basis':'Predeclared qualitative settlement role; no population retained or inferred.',
                    'population':None,'geometry':area.geometry,'geometry_sha256':digest(area.geometry),'bbox':list(geometry.bounds),'source':area.source})
        profiles=[]
        for name in NORMAL_PROFILES:
            matches=list(db.scalars(select(Profile).where(Profile.name==name)))
            if len(matches)!=1:raise ValueError('Missing/ambiguous existing profile '+name)
            profile=matches[0];profiles.append({'id':profile.id,'name':profile.name,**profile.config,
                'overture_mapping_implemented':True,'osm_mapping_implemented':set(profile.config['taxonomy'])<=SUPPORTED_KEYS})
        last=db.scalar(select(Run).where(Run.dataset['release'].as_string()!=None).order_by(Run.created.desc()))
        cached=last.dataset;collection=cached.get('collection') or {};taxonomy=cached.get('taxonomy') or {}
        historical_source={'run_id':last.id,'release':cached.get('release'),'collection_url':cached.get('collection_url'),'schema_columns':cached.get('schema_columns'),
          'stac_item_links':sum(l.get('rel')=='item' for l in collection.get('links',[])),'taxonomy_url':taxonomy.get('url'),'taxonomy_sha256':taxonomy.get('sha256'),
          'configured_keys_present_in_saved_taxonomy':all(k in taxonomy.get('keys',[]) for p in profiles for k in p['taxonomy'])}
        state_counts=dict(db.execute(text("select state,count(*) from administrative_areas where kind='municipality' group by state")).all())
    regions=regional_catalog()
    from shapely.ops import unary_union
    for row in chosen:
        polygon=shape(row['geometry']);overlaps=[r for r in regions if shape(r['geometry']).intersects(polygon)]
        covered=bool(overlaps) and unary_union([shape(r['geometry']) for r in overlaps]).buffer(.00001).covers(polygon)
        row['osm_available_now']=covered;row['osm_regions_now']=[r['region'] for r in overlaps] if covered else []
        row['available_sources_now']=['overture']+(['osm','both_for_supported_profiles'] if covered else [])
    selected_ids={r['id'] for r in chosen};reserve=[]
    for state in states:
        reserve.extend({**r,'reserve_stratum':'unclassified_additional_municipality','population':None} for r in sorted((a for a in frame if a['state']==state.name and a['id'] not in selected_ids),key=lambda a:a['reserve_hash']))
    protocol={'created':now().isoformat(),'seed':SEED,'selection_before_new_candidate_or_contact_inspection':True,'states':len(states),'selected_municipalities':len(chosen),
       'municipality_frame_count':len(frame),'frame_sha256':digest(frame),'selection_sha256':digest(chosen),'stratification':'16 state strata; 13 territorial states have an explicit major/secondary/smaller settlement; city-state exceptions are not presented as small towns.',
       'size_limitation':'Population and BKG settlement type were not retained by import_bkg. Qualitative strata do not establish numeric population bands or probability-proportional sampling.',
       'legal_forms':LEGAL_FORMS,'profiles':profiles,'selected':chosen,'stages':{stage:{'cumulative_target':target,'municipality_soft_targets':stage_quotas(target,[s.name for s in states],chosen)} for stage,target in [('A',100),('B',500),('C',2000),('D',22413)]},
       'reserve_rule':'If coverage is insufficient, activate unused municipalities by state round-robin and stored SHA-256 reserve order. Additional municipalities stay unclassified for size; do not label them medium/small without evidence. Preserve actual deficits and source failures. No replacement is chosen by contacts or qualification yield.',
       'stage_accounting':'Targets are cumulative distinct investigated businesses, not raw sources, websites, Candidate.status=done, historical offices or processed/deferred rows. Do not launch a next stage without measured safety/recovery acceptance.',
       'recommended_discovery':'Use all six existing profiles for Overture; OSM is a separately declared supplemental mode for five mapped profiles only where local coverage is complete. Industrial OSM is explicitly unavailable. Do not silently change Both into Overture.',
       'run_limits':{'max_candidates':1000,'max_websites':1000,'continuation_additional_websites':200,'run_seconds':settings.run_seconds,'request_budget':settings.request_budget,'discovery_bytes':settings.discovery_bytes,'discovery_seconds':settings.discovery_seconds,'discovery_memory_mb':settings.discovery_memory_mb,
          'conservative_pages_per_site':4,'company_seconds':settings.company_seconds,'per_company_request_cap_for_four_pages':18,'recommended_active_workers':1},
       'warnings':['Initial43 municipalities and source caps do not guarantee22,413 unique investigations; small-town/state deficits must remain reported.',
          'StageD equal-state values are soft targets. A single municipality/profile-union run cannot exceed1000 completed candidates/websites; city-state source/profile partitioning or explicit deficits are necessary.',
          'The four mandatory cities have at most approximatelyone-sixth of equal-state first-wave quotas, before actual source deficits; never redistribute solely to them to hit the target.',
          'The management-consulting Personalvermittlung exclusion is applied globally by current multi-profile extraction. Preserve/document criteria rather than quietly removing it.',
          'OSM current footprints are not nationwide; preparing othercitycuts is a separate bounded regional operation.',
          'Historical cached metadata is not latest-release verification; see root source-preflight.json for current official metadata.']}
    readiness={'created':now().isoformat(),'read_only_database':True,'public_requests_by_this_script':0,'db_counts':{'states':16,'municipalities':len(frame),'by_state':state_counts},
       'historical_saved_overture':historical_source,'live_preflight_artifact':'source-preflight.json (root-owned actual official metadata fetch)',
       'osm_catalog':[{k:v for k,v in r.items() if k!='geometry'} for r in regions],
       'selected_osm_coverage':{'covered':sum(r['osm_available_now'] for r in chosen),'not_covered':sum(not r['osm_available_now'] for r in chosen)},
       'profile_compatibility':[{'id':p['id'],'name':p['name'],'taxonomy':p['taxonomy'],'osm_supported':p['osm_mapping_implemented']} for p in profiles],
       'counting_risks':['Run.counters.processed / Candidate.status=done include missing/rejected websites, cached facts and closed sources; not all have new field evaluation.',
          'Candidate merging needs name+domain+address/location or explicit register ID. Different offices/source IDs can survive cross-run dedup; stableCompany.id alone may use fallback identity keys.',
          'Range byte metrics cover Parquet data/metadata ranges; STACcatalog/item JSON metadata bytes are not charged by discovery.Budget. Account separately for a truthful total.',
          'Samehost doesnotprove samelegalentity. Deduplicate only strong identity; unresolved shared-domain candidates remain visible/deferred rather than silentlymerged.',
          'No persistent national orchestrator/ledger exists in ordinary single-run UI; stages need a reproducible separate manifest of constituent run IDs and globaldedup decisions.']}
    (OUT/'municipality-frame.json').write_text(json.dumps({'seed':SEED,'frame':frame,'reserves':reserve},ensure_ascii=False,indent=2),encoding='utf-8')
    (OUT/'geography-selection.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8')
    (OUT/'source-readiness.json').write_text(json.dumps(readiness,ensure_ascii=False,indent=2),encoding='utf-8')
    lines=['# National geography/source selection readiness','', 'Read-only database inspection; no discovery/crawl/download/job/restart/mailbox action by this selector.','',
        f'Frozen seed: `{SEED}`. Actual stored BKG municipalities: 10,939; states: 16; first wave: 43. Population and settlement fields were not retained. These are qualitative predeclared settlement strata, not numeric population bands.','',
        '| State | Municipality | Stratum | Actual areaID | OSMavailable now |','|---|---|---|---|---|']
    lines.extend('| '+' | '.join([r['state'],r['name'],r['stratum'],r['id'],'yes' if r['osm_available_now'] else 'no'])+' |' for r in chosen)
    lines+=['','Current normal API ceilings: 1,000 processed candidates and 1,000 website attempts per run; continuation adds at most 200 websites. Discovery limits are 256 MiB, 300 seconds and 1,536 MiB RAM; the production company deadline is 160 seconds. Four pages yield an 18-request company ceiling. Use one active research worker.','',
       'The OSM industrial/engineering taxonomy is not implemented. OSM currently covers four of the 43 selected municipalities. Both mode requires every selected profile to be mapped and complete imported geometry coverage. Use an explicit Overture baseline and declared OSM supplements; do not claim national OSM availability.','',
       'See geography-selection.json for exact geometry hashes, source attribution, profiles and soft cumulative stage targets of 100, 500, 2,000 and 22,413 investigations. See municipality-frame.json for every actual municipality and the contact-blind state reserve order. See source-readiness.json for source compatibility and counting limitations.','',
       'This selection is not an executed benchmark. Geographic coverage, source caps, repeated websites and candidate completion counters do not establish that the investigation target was met.']
    (OUT/'source-selection.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({'selected':len(chosen),'states':len(states),'municipalities':len(frame),'osm_covered':readiness['selected_osm_coverage'],
                     'profile_ids':[p['id'] for p in profiles],'selection_sha256':protocol['selection_sha256'],'artifacts':['geography-selection.json','municipality-frame.json','source-readiness.json','source-selection.md']},ensure_ascii=False))


if __name__=='__main__':main()
