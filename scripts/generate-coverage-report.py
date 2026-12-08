"""Generate an auditable report from saved production API responses, never guesses."""
import collections
import json
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'services/backend'))
from app.candidates import canonical_domain,website_info

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data/coverage-validation'
reports={s:json.loads((DATA/f'{s}.json').read_text(encoding='utf-8')) for s in ('overture','osm','both')}
old=json.loads((ROOT/'data/discovery-validation/final-candidates.json').read_text(encoding='utf-8-sig'))
lines=[]
def add(s=''):lines.append(s)
def cell(v):return str(v if v is not None and v!='' else 'Unknown').replace('|','\\|').replace('\n',' ')
def table(headers,rows):
    add('| '+' | '.join(headers)+' |');add('| '+' | '.join('---' for _ in headers)+' |')
    for row in rows:add('| '+' | '.join(cell(x) for x in row)+' |')
    add()
def domains(records):return {canonical_domain(u) for c in records for u in website_info(c)[0]}-{None}
def records(report):return [r for c in report['candidates'] for r in c['source_records']]
def qualified(report):return [r for r in report['rows'] if r['outcome']=='qualified']

for s,p in reports.items():
    assert p['run']['status'] in ('completed','completed_with_warnings'),(s,p['run'].get('error'))
    assert p['run']['counters']['websites_attempted']<=20
    assert p['run']['config']['max_candidates']==50 and p['run']['config']['max_pages']==6
    assert len(p['rows'])==sum(p['run']['counters'].get(k,0) for k in ('qualified','needs_review','excluded'))
    assert not any(r['data'].get('cache_reused') for r in p['rows'])

add('# CompanyScout free discovery coverage validation')
add('\nObserved locally on **2026-10-30, Europe/Berlin**. These are bounded development measurements, not a census, registry verification or a claim of complete German company coverage. No paid service, search-engine scraping, external AI or automated Handelsregister access was introduced.\n')
q=[len(qualified(reports[s])) for s in reports]
add(f'**Result:** Overture {q[0]} qualified; OpenStreetMap {q[1]} qualified; combined {q[2]} qualified, each with a maximum of 20 website attempts. Accessible additional candidates and qualified yield are reported separately below.\n')

add('## Controlled comparison and denominators\n')
add('All three runs use the same imported BKG Berlin municipality (`municipality:110000000000`), saved IT consulting profile, seven allowed legal forms, target 50, processing ceiling 50, website-attempt ceiling 20 and six successful pages per website. Refresh is enabled: no collected-company facts were reused. Each site remains limited to 24 transport attempts, one request at a time, public-IP transport, same-site redirects and fail-closed robots enforcement. Each three-mode comparison permits at most 60 website attempts and 360 successful pages across three sequential runs. No extraction thresholds were weakened.\n')
rows=[]
for s,p in reports.items():
    c=p['run']['counters']; fetched=[r for r in p['rows'] if r['data']['crawl'].get('page_count')]
    rows.append([s,p['run']['id'],c['raw_candidates'],c['discovered'],len(domains(records(p))),c['selected'],c.get('deferred',0),c.get('websites_attempted',0),c.get('websites_with_pages',0),len({canonical_domain(r['data']['website']) for r in fetched}),c.get('qualified',0),c.get('needs_review',0),c.get('excluded',0)])
table(['Mode','Run ID','Raw candidates','Unique company hypotheses','Unique websites (domains)','Selected for processing','Deferred','Websites attempted','Attempts returning pages','Unique domains fetched','Qualified','Review','Excluded'],rows)
add('“Unique company hypotheses” means conservative pre-crawl groups, including unverified records. Qualified results have company-site legal-identity evidence; review records are not verified legal companies. Classification counts describe processed snapshots only. A website means a canonical hostname with `www.` removed, not a legal entity; shared-hostname companies stay separate unless independent identity evidence agrees. A syntactically usable URL is not proof that a site is reachable.\n')
add('Overture stops at its 50-record discovery ceiling in overlapping regional Parquet row groups; it does not scan all Berlin matches. OSM must scan its entire local regional file to filter it, and retains a separate bounded audit pool (up to 1,000 matching source records) before the 50-record processing ceiling. Thus the pool-size comparison reflects different source mechanics, not a claim that Overture has only 50 companies in Berlin. Missing-site and deferred records remain visible in the authenticated candidate audit and XLSX Discovery candidates sheet.\n')

add('## Incremental OSM coverage and conservative overlap\n')
o,osm,both=[records(reports[s]) for s in ('overture','osm','both')]
osm_only=[c for c in reports['both']['candidates'] if all(r['source_adapter']=='osm' for r in c['source_records'])]
overlap=[c for c in reports['both']['candidates'] if {r['source_adapter'] for r in c['source_records']}=={'overture','osm'}]
add(f'The OSM pool contains {len(osm)} mapped records with {sum(bool(website_info(c)[0]) for c in osm)} usable URLs and {len(domains(osm))} canonical domains. {len(domains(o)&domains(osm))} domain overlaps the bounded Overture pool. Conservative merging identifies {len(overlap)} cross-source company group(s). It retains **{len(osm_only)} additional OSM candidate groups, {sum(bool(website_info({"websites":c["websites"]})[0]) for c in osm_only)} with usable URLs**, and {len(domains(osm)-domains(o))} additional domains. This is incremental coverage against this Overture sample only; absence from the full Overture release was not established.\n')
if overlap:table(['Merged name','Contributing source IDs','Independent corroboration'],[[c['name'],', '.join(c['source_ids']),'Exact normalised name plus canonical domain and matching address or mapped distance ≤100 m'] for c in overlap])
o_q={r['company_id'] for r in qualified(reports['overture'])}
osm_new=[r for r in qualified(reports['osm']) if r['company_id'] not in o_q]
combined_new=[r for r in qualified(reports['both']) if r['company_id'] not in o_q]
add(f'OSM-only yielded {len(osm_new)} qualified legal-company identities absent from the Overture-only qualified output. Combined yielded {len(combined_new)} such identities. These are output comparisons, not proof those companies are absent from Overture’s full dataset. Combining sources under the same website budget can displace candidates; it does not guarantee a larger qualified count.\n')
regional=json.loads((DATA/'regional-overlap.json').read_text(encoding='utf-8'))
larger=regional['summary']
add('### Larger discovery-only overlap check\n')
add('To test whether the increment was merely an artefact of Overture’s 50-record cutoff, a separate discovery-only query used the same pinned release, Berlin polygon and profile with a 1,000-record source ceiling. No company websites were requested. The ceiling was not reached. This examines the adapter’s regional category matches, not all German companies or every potentially relevant Overture category.\n')
assert not larger['metrics']['candidate_limit_reached']
table(['Regional measurement','Observed'],[[k,v] for k,v in larger.items() if k!='metrics'])
add(f'OSM therefore adds **{larger["additional_osm_domains"]} usable canonical website domains absent even from the larger {larger["overture_candidates"]}-candidate Overture regional query**. There are {larger["osm_groups_with_usable_unseen_domains"]} OSM candidate groups with usable URLs and no known website-domain overlap in that query. Names/locations remain provisional until qualification; neither a new domain nor an unmerged brand proves a distinct legal entity. Shared-domain records that fail independent identity checks are retained separately, rather than counted as domain increments.\n')
add('Larger Overture query resource measurements:\n\n```json\n'+json.dumps(larger['metrics'],indent=2)+'\n```\n')

add('## Pinned source data and resource measurements\n')
for s,p in reports.items():
    add(f'### {s}\n')
    add(f'Run status: `{p["run"]["status"]}`. Started {p["run"].get("started")}; finished {p["run"].get("finished")}. Actual transport attempts {p["run"]["counters"].get("requests",0)}; successful pages {p["run"]["counters"].get("pages",0)}.\n')
    add('```json\n'+json.dumps(p['run']['dataset'].get('source_metrics',{}),ensure_ascii=False,indent=2)+'\n```\n')
add('Geofabrik import is a separate administrator operation. The Berlin PBF was downloaded once from its public official host; subsequent research uses the local pinned file and records its SHA-256, source data timestamp and object versions. The download was 99,884,745 bytes (below the 256 MiB cap). “Latest” redirected on the same approved HTTPS host to the dated extract. There were no Overpass/Nominatim requests. Overture cache metrics report the original extract-creation transfer when `cache_hit` is true; they are not newly transferred bytes.\n')
prior={s:json.loads((DATA/'before-field-fixes'/f'{s}.json').read_text(encoding='utf-8')) for s in reports}
controls=json.loads((DATA/'field-controls.json').read_text(encoding='utf-8'))
all_experiments=list(prior.values())+list(reports.values())+[controls]
add('An initial three-mode comparison was followed by a source-evidence audit, two metadata fixes and a final repeat with the same limits. Initial reports remain in `data/coverage-validation/before-field-fixes/`. A separate three-site CSV field-control run supplied only names and URLs. Across all six discovery runs plus that control, actual website attempts were '+str(sum(p['run']['counters'].get('websites_attempted',0) for p in all_experiments))+', transport attempts '+str(sum(p['run']['counters'].get('requests',0) for p in all_experiments))+', and successful pages '+str(sum(p['run']['counters'].get('pages',0) for p in all_experiments))+'. The final comparison table above uses the corrected extractor only; its per-mode processing and crawl caps did not increase.\n')

add('## Previous 30 unattempted candidates and seven failed attempts\n')
add('Historical run `a851af04-56cd-4ba9-b3cf-df434d9f3d41` is unchanged. Classification is derived from each retained raw record and crawl manifest, not inferred from its final review label. The mutually exclusive primary causes are **15 missing websites, 13 website-attempt limit, two source-closed listings with websites**. Four of the missing-site records also report permanent closure. There were zero URL rejections, dedup skips, geography/profile-filter skips or other causes among these 30. Seven actual attempts failed: one DNS error and six robots redirect loops.\n')
audit=[];causes=collections.Counter();new_by_sid={sid:r for r in reports['overture']['rows'] for sid in r['data']['candidate_ids']}
old_attempts=set();new_attempts={sid for c in reports['overture']['candidates'] if c.get('crawl',{}).get('attempted') for sid in c['source_ids']}
for c in old['candidates']:
    raw=c['raw'];d=c['results'][0];crawl=d['crawl'];url=(raw.get('websites') or [None])[0]
    if url and not crawl.get('skip_reason'):old_attempts.add(raw['source_id'])
    if not url:reason='Missing website'; detail='Source supplied no URL.'
    elif crawl.get('skip_reason')=='website_limit':reason='Run budget';detail='20-website attempt ceiling reached.'
    elif crawl.get('skip_reason')=='source_closed':reason='Filtering: source closed';detail='Overture permanently_closed; website withheld.'
    elif not crawl.get('page_count'):
        reason='Attempt failed'; detail='; '.join(crawl.get('errors',[]))
    else:continue
    causes[reason]+=1
    if not url and raw.get('operating_status')=='permanently_closed':detail+=' Also source-closed.'
    now=new_by_sid[raw['source_id']]
    audit.append([raw['name'],raw['source_id'],url or 'No URL',reason,detail,crawl.get('requests',0),f'{now["data"]["crawl"].get("page_count",0)} pages; {now["outcome"]}'])
assert len(audit)==37 and causes=={'Missing website':15,'Run budget':13,'Filtering: source closed':2,'Attempt failed':7}
assert old_attempts==new_attempts,'Website-attempt cohort changed; revise comparison claims.'
table(['Candidate','Overture ID','Website','Primary cause','Exact saved detail','Old transport attempts','New Overture observation'],audit)
add('The same 20 source IDs were attempted before and after the transport fix. All six former robots-loop sites now return company pages; Lingo IT still fails DNS. The previous TLS transport inherited HTTPConnection’s port-80 default and automatically emitted `Host: hostname:443`; some canonical-host servers repeatedly redirected to the identical URL. Explicitly retaining the original canonical hostname in Host fixes this while preserving checked-IP binding, TLS SNI/certificate checks and all robots restrictions. BNC now qualifies. Aspeo returns a homepage but its bounded `/impressum` attempt is 404; access alone does not establish legal identity.\n')

add('## Current processing decisions and exact classification reasons\n')
for s,p in reports.items():
    add(f'### {s}\n')
    table(['Candidate processing decision','Count'],sorted(collections.Counter(c['processing_decision'] for c in p['candidates']).items()))
    table(['Exact reason on processed company snapshots','Count'],sorted(collections.Counter(reason for r in p['rows'] for reason in r['data'].get('reasons',[])).items()))
    failures=[r for r in p['rows'] if r['data']['crawl'].get('attempted') and not r['data']['crawl'].get('page_count')]
    if failures:table(['Attempted candidate without pages','Website','Actual saved errors'],[[r['data']['trading_name'],r['data']['website'],'; '.join(r['data']['crawl'].get('errors',[]))] for r in failures])
    partial=[r for r in p['rows'] if r['data']['crawl'].get('page_count') and r['data']['crawl'].get('errors')]
    if partial:table(['Partial crawl','Website','Actual saved errors'],[[r['data']['trading_name'],r['data']['website'],'; '.join(r['data']['crawl']['errors'])] for r in partial])

add('## Verified extraction examples and field availability\n')
examples={}
for s,p in reports.items():
    for r in qualified(p):examples.setdefault(r['company_id'],(s,r['data']))
table(['Observed in','Published legal name','Form','Court / type / number','Management from company evidence','Company email / phone','Legal notice'],[
    [s,d['legal_name'],d['legal_form'],' / '.join(str(d.get(k) or 'Unknown') for k in ('register_court','register_type','register_number')),
     '; '.join(r['name']+' — '+r['title'] for r in d['roles']),'; '.join(c['kind']+': '+c['value'] for c in d['contacts']),', '.join(d.get('legal_notice_urls',[]))]
    for s,d in examples.values()])
fields={'Legal name':lambda d:d.get('legal_name'),'Legal form':lambda d:d.get('legal_form'),'Registered address':lambda d:d.get('registered_address'),
        'Register court':lambda d:d.get('register_court'),'Register type':lambda d:d.get('register_type'),'Register number':lambda d:d.get('register_number'),
        'Legal notice':lambda d:d.get('legal_notice_urls'),'Management / representative':lambda d:d.get('roles'),
        'Email':lambda d:any(c['kind']=='email' for c in d['contacts']),'Phone':lambda d:any(c['kind']=='phone' for c in d['contacts']),
        'Direct person email':lambda d:any(r.get('email') for r in d['roles']),'Direct person phone':lambda d:any(r.get('phone') for r in d['roles']),
        'Published owner':lambda d:any('inhaber' in r.get('title','').lower() or 'gesellschafter' in r.get('title','').lower() for r in d['roles'])}
availability=[]
for s,p in reports.items():
    for label,fn in fields.items():
        all_rows=p['rows'];qs=qualified(p)
        present=sum(bool(fn(r['data'])) for r in all_rows);qpresent=sum(bool(fn(r['data'])) for r in qs)
        availability.append([s,label,f'{present}/{len(all_rows)}',f'{100*(1-present/len(all_rows)):.1f}%',f'{qpresent}/{len(qs)}',f'{100*(1-qpresent/len(qs)):.1f}%' if qs else 'N/A'])
table(['Mode','Field','Present / all processed','Missing (all)','Present / qualified','Missing (qualified)'],availability)
add('Roles retain their actual published titles and person/organisation association. Generic company contact details are not assigned to a manager. Missing ownership, direct contacts and register facts stay unknown. Manual Handelsregister checks remain optional; no automated lookup was made. Company-site data may be incomplete or stale.\n')

add('## Implementation and source limitations\n')
add('The initial new-source audit found ONE’s customer testimonial being misread as an additional supplier manager, and an inline “Anbieter” label included in BEDEROV’s legal name. Extractor `2026-10-30.1` requires explicit first-party person-card context on management pages for non-legal role claims, and separates marked-up provider labels from names. Legal-notice management remains authoritative company-site evidence, not registry verification. Cache reuse now also retains newly contributing map provenance without changing website-evidence dates. Final real discovery runs use these metadata fixes.\n')
add(f'The dedicated field-control run `{controls["run"]["id"]}` fetched all three sites through normal authenticated CSV research: {controls["run"]["counters"].get("qualified",0)} qualified, {controls["run"]["counters"].get("needs_review",0)} review. It was a field-attribution check, not an independent Berlin office-discovery test. No mapped office coordinates were injected; missing company-published Berlin-office evidence correctly remains a review reason even when an OSM discovery run can use an actual mapped office.\n')
table(['Field-control company','Actual management output','Exact qualification reasons'],[[r['data']['legal_name'],'; '.join(x['name']+' — '+x['title'] for x in r['data']['roles']),'; '.join(r['data']['reasons'])] for r in controls['rows']])
add('- Added a separate Geofabrik PBF adapter; Overture remains available. Nodes, ways and multipolygon relations carry mapped-location evidence; non-area relation types are unsupported. No guessed domains or harvested source contacts are injected.\n- OSM maps `office=it` as a broad IT-office discovery hint and consulting offices with explicit IT context as stronger matches. Business/management and marketing mappings are implemented; unsupported custom/industrial mappings fail with a specific message. Website consulting evidence and allowed legal form are still required.\n- Added stable prioritisation by operating-state risk, syntactically usable URL, explicit profile clues, source confidence and source ID. Missing websites remain in the candidate audit/counts. Both combines independently bounded source pools, deduplicates before applying the processing cap and records deferred candidates.\n- Deduplication requires complete matching register identity where available; otherwise exact normalised company name plus canonical domain and corroborating address or mapped distance ≤100 m. Conflicting known register identities remain separate. Every member must agree with every other member, preventing transitive bridges. Source IDs, per-source records, locations, timestamps and licence notices survive merges and suppression. Names with differing legal forms are not collapsed. This intentionally under-merges some brands, renamed firms and distant offices.\n- Fixed the HTTPS Host header and added a regression that reproduces canonical redirect behaviour. No robots or access restrictions were bypassed.\n- Added Overture/OpenStreetMap/Both filters, available-local-region notices, specific URL/processing reasons, an authenticated paginated candidate audit and a literal-text XLSX Discovery candidates sheet. Existing evidence, login/CSRF, optional manual checks, suppression and Excel workflow remain in place.\n- Only Berlin was imported and validated here. Other regional IDs can be imported explicitly if within the 256 MiB/300-second download budget. Large states need smaller official extracts; lack of imported coverage gives an actionable error. The app does not pretend one Berlin file covers Germany. OSM-only research uses local data and stored profile mappings without requiring an Overture release/taxonomy request.\n- Community tagging is incomplete, uneven and often broad: an IT office may be a software vendor rather than a consulting firm. Missing office/website/name tags, stale offices, unsupported relation geometries, aliases and unvisited service/legal pages limit recall. Neither a mapped office nor an Overture status is authoritative registry status.\n')
add('## Attribution and reuse\n')
add('The UI credits **© OpenStreetMap contributors · ODbL** with a copyright link. OSM records retain their ODbL notice, object URL/version/update time and Geofabrik extract URL/SHA-256; XLSX includes attribution, a direct licence link and machine-readable discovery rows, including deferred records. Overture provider-specific notices and BKG attribution remain separate.\n')
add('OSM data is licensed under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Preserve attribution and licence notices when redistributing. Public use of a derivative database carries share-alike and access obligations, including an appropriate machine-readable database or alteration file under sections 4.4–4.6. Keep OSM-derived discovery data identifiable; an internal-only use does not itself require publishing the private database. Exported spreadsheets can contain database contents: do not assume a spreadsheet is exempt as a Produced Work or that adding attribution alone satisfies every distribution obligation. Before external distribution, supply the applicable ODbL-derived database/alterations and retain other source notices. No external publication was performed. See [OSM copyright](https://www.openstreetmap.org/copyright) and [OSMF attribution guidance](https://osmfoundation.org/wiki/Licence/Attribution_Guidelines).\n')
add('Source/mapping references: [Geofabrik Berlin download](https://download.geofabrik.de/europe/germany/berlin.html), [regional index](https://download.geofabrik.de/index-v1.json), [pyosmium geometry support](https://docs.osmcode.org/pyosmium/latest/user_manual/03-Working-with-Geometries/), [`office=it`](https://wiki.openstreetmap.org/wiki/Tag:office%3Dit), [`office=consulting`](https://wiki.openstreetmap.org/wiki/Tag:office%3Dconsulting).\n')

add('## Tests and reproducibility\n')
tests=json.loads((DATA/'test-outcomes.json').read_text())
for key,value in tests.items():add(f'- **{key}:** {value}')
add()
ns={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
for s in reports:
    with zipfile.ZipFile(DATA/f'{s}.xlsx') as z:
        assert z.testzip() is None
        sheets=ET.fromstring(z.read('xl/workbook.xml'))
        names=[n.attrib['name'] for n in sheets.findall('x:sheets/x:sheet',ns)]
        assert 'Discovery candidates' in names and 'Licences and notices' in names
        assert all(b'<f>' not in z.read(n) for n in z.namelist() if n.startswith('xl/worksheets/'))
        if s in ('osm','both'):assert b'ODbL' in z.read('xl/sharedStrings.xml')
        add(f'- {s} XLSX: authenticated HTTP {reports[s]["workbook"]["status"]}; {reports[s]["workbook"]["bytes"]:,} bytes; ZIP CRC valid; {len(names)} sheets; no formula elements; discovery and licence sheets present.')
add('\nCommands executed (PowerShell from repository root):\n')
add('```powershell\ndocker compose build api worker migrate web\ndocker compose up -d\ndocker compose run --rm --no-deps api python -m app.osm_discovery import berlin\n./scripts/validate-backend.ps1\n./scripts/validate-browser.ps1 -Port 3101\n./scripts/validate-coverage.ps1\n./scripts/validate-coverage.ps1 -FieldControls\n# from apps/web:\ncorepack pnpm typecheck\ncorepack pnpm build\n# after reports and test outcomes are saved:\n.venv/Scripts/python.exe scripts/generate-coverage-report.py\n```\n')
add('Real API reports, all paginated candidates/results, XLSX downloads and test logs are in ignored `data/coverage-validation/` and `data/coverage-*.log`; they contain no login credentials. `scripts/validate-coverage.ps1 -Resume` reopens saved run IDs instead of starting duplicate crawls. The browser worker uses explicit offline fixtures in the separate companyscout-test project; normal research uses the unmodified production worker. Previous discovery/control snapshots remain unchanged.\n')
(ROOT/'docs/COVERAGE_VALIDATION.md').write_text('\n'.join(lines),encoding='utf-8')
print(json.dumps({'qualified':q,'old_audit_rows':len(audit),'source_modes':list(reports),'report':'docs/COVERAGE_VALIDATION.md'}))
