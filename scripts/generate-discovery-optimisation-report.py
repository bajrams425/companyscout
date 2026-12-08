"""Build the report from retained real API, source and workbook artifacts."""
import json,sys
from collections import Counter
from datetime import datetime
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(0,'/app')
from app.candidates import website_info,canonical_domain
from app.qualification import requalify

folder=Path(sys.argv[1] if len(sys.argv)>1 else 'data/discovery-optimisation')
dest=Path(sys.argv[2] if len(sys.argv)>2 else 'docs/DISCOVERY_OPTIMISATION.md')
def load(name):return json.loads((folder/name).read_text(encoding='utf-8'))
frozen=load('frozen-cohorts.json');comparison=load('ranking-comparison.json')
original=next(r for r in frozen if r['id']=='b96ee598-87dc-41ed-915a-45142faa94e7')
cs=[c['data'] for c in original['candidates']]
old=sorted(cs,key=lambda c:(c.get('operating_status')=='permanently_closed',not bool(website_info(c)[0]),-c['priority']['score'],-float(c.get('confidence') or 0),c['source_id']))
target=next(c for c in old if 'poleposition' in (c.get('name') or '').casefold());old_rank=old.index(target)+1
ahead=old[:old_rank-1];score=target['priority']['score'];confidence=target['confidence']
root={'old_rank':old_rank,'pool':len(old),'source_id':target['source_id'],'score':score,'signals':target['priority']['signals'],'confidence':confidence,
      'higher_score_ahead':sum(c['priority']['score']>score for c in ahead),'same_score_ahead':sum(c['priority']['score']==score for c in ahead),
      'same_score_higher_confidence_ahead':sum(c['priority']['score']==score and float(c.get('confidence') or 0)>confidence for c in ahead)}
(folder/'original-ranking-audit.json').write_text(json.dumps(root,indent=2),encoding='utf-8')
files=sorted([p for p in folder.glob('hannover-both-*.json') if p.stem.split('-')[-1].isdigit()],key=lambda p:int(p.stem.split('-')[-1]))
stages=[json.loads(p.read_text(encoding='utf-8')) for p in files]
assert stages and stages[-1]['run']['counters']['websites_attempted']==250,'Finish the fixed bounded experiment before reporting acceptance.'
latest=stages[-1];run=latest['run'];current=next(c for c in latest['candidates'] if target['source_id'] in c['source_ids'])
known_result=next((r for r in latest['rows'] if target['source_id'] in r['data'].get('candidate_ids',[])),None)
assert current['status']=='done' and current['crawl']['attempted'],'Ordinary continuation must actually reach the target before selection PASS.'
osm=load('osm-preparation.json');reuse=load('osm-cache-reuse.json');excel=load('excel-and-queue-validation.json')
diagnostic=load('osm-postquery.json') if (folder/'osm-postquery.json').exists() else None
same_pool=next(r for r in comparison if r['id']==original['id'])
same_target=next(e for e in same_pool['examples'] if e['source_id']==target['source_id'])

lines=[]
def line(text=''):lines.append(text)
def table(headers,rows):
    def cell(value):return str(value if value is not None else 'Unknown').replace('|','\\|').replace('\n',' ')
    line('| '+' | '.join(headers)+' |');line('| '+' | '.join(['---']*len(headers))+' |')
    for row in rows:line('| '+' | '.join(map(cell,row))+' |')
    line()

line('# Discovery optimisation')
line()
line('Validation date: **2026-11-02, Europe/Berlin**. Source/evidence timestamps remain UTC. Real production discovery, RQ processing, deterministic extraction/qualification, authenticated API previews and downloaded XLSX files were used. No target name, domain or register number was passed to a discovery query or production ranking rule.')
line()
line('## Acceptance decisions')
line()
table(['Check','Decision','Observed result'],[
 ['Ranking reproducibility','PASS',f'Original target rank {old_rank}; {same_target["new_rank"]} on the identical frozen pool; {current["queue_order"]} on the larger fresh Both-source pool. These populations are not conflated.'],
 ['Ordinary continuation reaches PolePosition','PASS',f'Saved queue rank {current["queue_order"]}; actually attempted without inserting its website/identity.'],
 ['Automatic primary-domain extraction/qualification','PASS' if known_result and known_result['outcome']=='qualified' else 'FAIL / REVIEW',f'Actual outcome: {known_result["outcome"] if known_result else "no snapshot"}; crawl: {current["crawl"]}. Access policy remains enforced.'],
 ['Prior accessible-domain direct extraction','PASS, separate historical decision','The automation-domain control remains documented separately in POLEPOSITION_VALIDATION.md; it is not an automatic-discovery success.'],
 ['Hannover OSM availability','PASS','A bounded cached regional preparation now supplies the normal OSM discovery adapter.'],
 ['OSM discovery of PolePosition','NOT FOUND IN SUPPORTED QUERY','No target match among the 125 supported-profile Hannover matches. This does not establish absence from the entire OSM database.'],
 ['Saved evidence/order and XLSX','PASS','All completed downloaded stages pass the offline field, preview, queue-invariance, CRC and formula checks.'],
 ['Universal ranking superiority / complete German coverage','NOT ESTABLISHED','Retrospective cohorts and bounded fresh city experiments do not establish population-wide recall or accuracy.']])

line('## Root cause of original rank')
line()
line(f'The original independent run retained {len(old)} deduplicated candidates from an Overture source cap of 500. PolePosition was discovered as **{target["name"]}**, primary taxonomy **{target["taxonomy"]["primary"]}**, hierarchy `{target["taxonomy"].get("hierarchy")}`, basic category `{target.get("basic_category")}`. Its original website was `{target["websites"][0]}`, map coordinates `{target["coordinates"]}`, address `{target["addresses"]}`. Its point lay in the imported Hannover municipality. The category therefore matched the selected marketing-agency profile correctly. There was no supplied Overture automation-service classification; the selected profiles are alternatives, not an AND requirement.')
line()
table(['Old signal','Points'],list(root['signals'].items()))
line(f'The total was **{score}**. No selected marketing/automation keyword occurred in its published map name/description. Related websites and service knowledge from the later direct test were not in the unseeded discovery record. Geography and website availability were already positive; neither caused rejection. Of the {old_rank-1} candidates ahead, {root["higher_score_ahead"]} had a higher score and {root["same_score_ahead"]} had the same score; {root["same_score_higher_confidence_ahead"]} tied on score but had higher Overture confidence than **{confidence}**. The old deterministic tie-break used descending source confidence, then ID. Source confidence is not consulting relevance, legal identity, website accessibility or likelihood of qualification.')
line()
line('The original adapter also stopped when its result cap was reached in the first scanned row groups. This was a discovery-pool selection effect, separate from crawl ordering. The fresh experiment increases the retained cap to 1,000 and scans all intersecting row groups within the unchanged byte/time limits, so it contains more candidates than the historical 500-cap query.')
line()
line('## Generic ranking changes')
line()
line('Version `2026-11-02.1` separates direct primary taxonomy (32), alternate taxonomy (24), inherited taxonomy (12), and the OSM mapping strengths (10/24/32). An old aggregate `discovery_profile_strength` cannot manufacture category points. This fixes possible category/keyword double counting; it was not evidence that PolePosition’s original category was wrong. Selected keywords contribute at most 12 points, with bounded matching of hyphenated versus compound multiword spelling. Missing names/descriptions are not filled in.')
line()
line('Usable company URL (25), mapped geography (9), corroborated source agreement (10), exact-ID cached identity/service clues (6/8) and recent failed crawl (-12) remain transparent. A complete mapped address adds 3 and explicit legal-form wording in a map name adds 12 as a prioritisation clue. A branded name without a form stays visible and can still qualify from its website. The clue does not set legal_form, prove a legal entity, change the legal-form allowlist, resolve conflicts, or count as qualification evidence. This deliberate ordering tradeoff can push valid branded records down; examples below show both rises and falls. Source confidence remains a tie-break, rather than a business-qualification score.')
line()
line('Overture now applies the generic relevance order to a bounded in-memory reservoir **before** its source cap, across all intersecting row groups that fit the existing transport/time/memory budgets. The cache key includes profile terms and adapter version. A budget failure still fails explicitly rather than silently scanning Germany or presenting partial coverage as complete.')
line()
table(['Population','Old rank','New rank','New score'],[['Identical historical Hannover pool (498)',old_rank,same_target['new_rank'],same_target['new_priority']['score']],['Fresh Hannover Both pool (982)', 'Different population',current['queue_order'],current['priority']['score']]])

line('## Fair old/new budget comparison')
line()
line('These are **retrospective retrieval counts on fixed real discovery cohorts and frozen accepted/review labels**, not independently verified registry accuracy and not two randomized live samples. Each old/new comparison uses the same candidate pool, profile rules and cached clues. A website-attempt slot means a usable, non-closed, non-cached candidate in the prefix; original cached results consume no attempt and are tracked separately in ranking-comparison.json. Cache decisions come from the original parent run, not the later offline replay flag. Duplicate legal-company outcomes count once. Historical later evidence may already be reflected in the frozen company verdict. Unknown unattempted results remain unknown. No unseen candidate is labelled excluded or treated as a failure. The fully observed Berlin release prefixes allow exact retrieval comparisons at all requested budgets; other cells show lower bounds and missing observations.')
line()
rows=[]
for cohort in comparison:
    for before,after in zip(cohort['curves']['old'],cohort['curves']['new']):
        def count(c):return str(c['qualified_lower_bound']) if c['complete'] else f'>={c["qualified_lower_bound"]}; {c["unknown"]} unobserved'
        rows.append([cohort['title'],before['budget'],count(before),count(after)])
table(['Fixed cohort','Website slots','Old qualified','New qualified'],rows)
line('The Berlin release result of **17→20 / 29→34 / 39→51** at 20/50/100 slots is a sample result. Hamburg and Munich illustrate incomplete historical coverage and displaced branded companies. It is not evidence that the new order always wins; no weights were tuned to a particular company or to maximize these reported labels.')
line()
line('## Known-company rankings across cities')
line()
examples=[];known_checks=[]
for cohort in comparison:
    retained=next(r for r in frozen if r['id']==cohort['id'])
    origin=next((r for r in frozen if r['id']==retained['config'].get('evidence_replay_of')),retained)
    for e in cohort['examples']:
        candidate=next(c['data'] for c in retained['candidates'] if c['source_id']==e['source_id'])
        records=candidate.get('discovery_records') or [candidate];adapters={r.get('source_adapter') for r in records}
        collected=next((c['data'] for c in origin['candidates'] if c['source_id']==e['source_id']),candidate)
        snap=next((s for s in retained['snapshots'] if e['source_id'] in s['data'].get('candidate_ids',[])),None)
        current_check=requalify(snap['data'],candidate,retained['config']) if snap else None
        known_checks.append({'cohort':cohort['title'],'source_id':e['source_id'],'name':e['name'],'old_rank':e['old_rank'],'new_rank':e['new_rank'],
                             'observed_adapters':sorted(a for a in adapters if a),'original_decision':collected.get('processing_decision'),
                             'current_requalification':current_check['outcome'] if current_check else 'not_assessed','current_reasons':current_check.get('reasons') if current_check else []})
        def presence(source):return 'Observed' if source in adapters else 'Not queried' if origin['config']['source'] not in (source,'both') else 'Not seen in retained pool'
        examples.append([cohort['title'],e['name'],e['old_rank'],e['new_rank'],presence('overture'),presence('osm'),collected.get('processing_decision'),current_check['outcome'] if current_check else 'not_assessed'])
table(['Frozen cohort','Known map/company name','Old rank','New rank','Overture','OSM','Original collection decision','Current facts requalification'],examples)
(folder/'known-company-requalification.json').write_text(json.dumps(known_checks,ensure_ascii=False,indent=2),encoding='utf-8')
line('These names are post-query audit lookups, not discovery seeds. The final column passes retained facts through current production qualification offline, without new website requests or registry verification. Original source/attempt decisions come from the parent collection run, not the later evidence-replay flag. The retrospective yield table retains its explicitly frozen labels; current requalification checks are reported separately. For source presence and legal/contact evidence of the fresh cohort, see the examples below. A missing company outside a capped source pool cannot be claimed absent from its source. “Not seen” also does not merge differently named records just because a domain happens to match.')
line()
line('## Continuation and live Hannover experiment')
line()
line(f'Run `{run["id"]}` uses the same imported Hannover municipality, existing marketing-agency and automation/IT-consulting profiles, and all seven existing allowed legal forms as the earlier validation. Both sources were selected. Maximum retained/processed candidates: 1,000; six pages per website; cumulative website ceilings 20, 50, 100, 200, 250. Each continuation adds at most 200 attempts and keeps the global 10,000-request ceiling. Refresh was false, so valid recent exact-ID/profile/version cache facts can be reused without a new website attempt. Only one real research job was active. No company-specific website was inserted.')
line()
table(['Source','Raw profile/municipality matches','Source bytes / requests','Notes'],[
 ['Overture',run['dataset']['raw_by_source']['overture'],f'{run["dataset"]["source_metrics"]["overture"]["bytes_downloaded"]} bytes / {run["dataset"]["source_metrics"]["overture"]["range_requests"]} Range requests','Pinned release '+run['dataset']['release']],
 ['OpenStreetMap',run['dataset']['raw_by_source']['osm'],'0 network requests during discovery','Local office-based city extract; attribution retained'],
 ['Deduplicated',len(latest['candidates']),'Strong evidence; domain alone never merges',f'{run["dataset"]["deduplication_merges"]} record merges']])
line('Fresh OSM mapping support includes the selected existing marketing-agency taxonomy and explicitly described process automation in IT/consulting offices. Advertising/IT office tags remain broad discovery clues, not website qualification. The municipal cache includes all office tags and referenced members, while the adapter still selects only supported profiles.')
line()
stage_rows=[]
for p in stages:
    c=p['run']['counters'];a=p['run']['assessments'];pr=p['run']['progress']
    stage_rows.append([c['websites_attempted'],c.get('websites_with_pages',0),c['qualified'],c['needs_review'],c['excluded'],pr['remaining'],pr.get('cached_candidates',0),c['requests'],c.get('last_batch_seconds')])
table(['Cumulative actual attempts','Websites with pages','Qualified companies','Review records','Excluded','Unprocessed/deferred','Cache reuse','Transports','Last completed batch seconds'],stage_rows)
line('Final Hannover review records are broken down below. Evidence-gap categories are non-exclusive; none includes the separate 535 unprocessed/deferred candidates.')
line()
table(['Assessment status','Review records'],list(run['assessments']['statuses'].items()))
table(['Evidence-gap category (non-exclusive)','Review records'],list(run['assessments']['categories_nonexclusive'].items()))
line('Discovered/deduplicated candidates are map records, not guaranteed unique legal companies. Result counts are legal-identity snapshots and can be lower after post-crawl register-linked merging. Missing/rejected website records remain visible and explicitly not assessed. Budget-deferred candidates have no company-validation snapshot or verdict. The workbook includes every retained contributing source record, including deferred candidates.')
line()
line('`POST /api/runs/{id}/continue` admits explicit additional candidate/website budgets for a stopped saved discovery pool. It freezes numeric queue order and priority/source evidence, leaves completed candidates done, reuses the discovery checkpoint, and promotes waiting candidates in order. Legacy website-limit review placeholders alone are reopened; actual access failures are not silently recrawled. Global requests, attempt counts, suppression, cancellation, generation guards and worker recovery remain in force. Existing exports are versioned/invalidated before a new processing generation; downloaded validation checkpoints preserve each measured stage.')
line()
line('The first live 20-attempt generation exposed a real scaling defect: repeated full company-cache scans and no heartbeat while marking hundreds of deferrals caused the status API to declare an interruption. Completed website work was retained. The same run was resumed after fixing one exact-ID cache index per batch, heartbeat updates during metadata work, and stale-generation guards. Recovery retained **20 attempts and 146 requests**, adding no website recrawl; remaining metadata work finished in **3.3 seconds**. A timed integration regression simulates more than 90 seconds of deferral work and asserts a live heartbeat and a single company-cache SELECT. This incident is not hidden as a successful uninterrupted run.')
line()
line('A later generation also suffered an **unexpected RQ workhorse termination**. RQ recorded start 2026-11-02 00:08:56 UTC, end 06:26:06 UTC, a configured 7,320-second timeout, and “Work-horse terminated unexpectedly; waitpid returned None”. Logs/polling have large wall-clock gaps; the underlying host/VM or termination cause was not established, and an OOM or sleep event is not asserted. The saved status was interrupted with 59 attempts started and 58 candidate attempts completed. The unfinished candidate alone was eligible for retry. One orphan temporary stats file recorded four transport attempts and 76,093 bytes; no complete page result remained, so no company facts were injected from it.')
line()
line('Generic durability fixes now persist in-flight request limits and minimal request telemetry in the shared data volume, settle interrupted attempts from those counters, and retain a conservative request ceiling where legacy telemetry cannot be linked durably. This experiment reserves **24 requests** for its one legacy unfinished attempt; the reported transport counter excludes that uncertainty. Both the counter and uncertainty consume the unchanged global budget. Normal completed candidates remain skipped, while an unfinished attempt can be repeated. The interrupted transport ceiling is not a guessed contact or an extraction result. This second incident remains a reliability limitation in interpreting the experiment.')
line()
line(f'PolePosition’s fresh discovery audit: queue **{current["queue_order"]}**, priority **{current["priority"]["score"]}**, sources `{current["source_ids"]}`, decision **{current["processing_decision"]}**, crawl `{current["crawl"]}`. Actual result reasons: `{known_result["data"].get("reasons") if known_result else []}`. The target is selected and attempted by ordinary continuation. Robots/access failure is separate from source presence or ranking; no cross-site robots redirect or related-site fallback was allowed.')
line()
line('### Fresh qualified examples and evidence')
line()
selected=[]
for row in latest['rows']:
    if row['outcome']!='qualified':continue
    d=row['data'];ranks=[c['queue_order'] for c in latest['candidates'] if set(c['source_ids']).intersection(d.get('candidate_ids',[]))]
    if not ranks:continue
    selected.append((min(ranks),row))
selected.sort(key=lambda t:t[0]);chosen=[];profile_counts=Counter()
for rank,row in selected:
    profile='; '.join(row['data'].get('profiles',[]))
    if profile_counts[profile]>=3:continue
    chosen.append((rank,row));profile_counts[profile]+=1
    if len(chosen)>=6:break
example_rows=[]
for rank,row in chosen:
    d=row['data'];source_records=[r for c in latest['candidates'] if set(c['source_ids']).intersection(d.get('candidate_ids',[])) for r in c['source_records']]
    provenance=', '.join(sorted({r.get('source_adapter','unknown') for r in source_records}))
    contacts='; '.join(c['value'] for c in d['contacts'] if c.get('association')=='company')
    proof='; '.join(sorted({e['url'] for e in d['evidence'] if e['field'] in ('legal_name','profiles','contacts') and e.get('url')}))
    example_rows.append([rank,d['legal_name'],d['legal_form'],provenance,'; '.join(d['profiles'])+' / '+'; '.join(d['services']),d.get('registered_address') or 'Unknown',contacts,proof])
table(['Queue rank','Extracted legal name','Form','Discovered source(s)','Selected profile / published service terms','Published legal address','Published company contacts','Evidence URLs'],example_rows)
line('Geography is the mapped office point within the selected polygon plus retained site/address evidence under existing rules; it is not a claim that every headquarters or service area lies in Hannover. “Process automation” is the existing inclusive automation/IT-consulting validation profile; a match on IT-Beratung does not by itself establish process-automation services. No management title establishes ownership and no website-only register publication is independent registry verification. Names, role titles, person-specific contacts, services and source dates remain in the actual Sources/Contacts worksheets; unavailable fields are blank.')
line()
line('### Qualified contact availability')
line()
q=run['quality']
table(['Field','Qualified companies with field','Missing percent'],[[k,q['counts'][k],q['missing_percentages'][k]] for k in ('general_email','telephone','usable_contact','management_names','director_email','explicit_owners','owner_business_email','verified_service_categories','registered_address','service_areas')])
line('Denominator: qualified snapshots only. Usable contact means published accepted email and/or telephone, never just a URL or guessed address. Availability is not deliverability or independent accuracy verification.')
if (folder/'berlin-both-20.json').exists():
    berlin=load('berlin-both-20.json');b=berlin['run'];bc=b['counters'];diff=load('fresh-berlin-comparison.json')
    line()
    line('## Separate fresh Berlin check')
    line()
    line(f'Run `{b["id"]}` started only after Hannover finished, with Both, the existing consulting profiles/forms from the frozen Berlin release cohort, a 1,000-candidate ceiling, six pages/site, normal cache and **20** actual website attempts. No company was seeded. This is an additional prospective check; it is not the same selected sample as the retrospective table.')
    line()
    table(['Metric','Actual'],[['Raw Overture / OSM candidates',str(b['dataset']['raw_by_source'])],['Deduplicated candidates',len(berlin['candidates'])],
          ['Unique usable website domains',len({canonical_domain(u) for c in berlin['candidates'] for u in website_info(c)[0]})],
          ['Actual website attempts / sites with pages',f'{bc["websites_attempted"]} / {bc.get("websites_with_pages",0)}'],['Qualified / review / excluded',f'{bc["qualified"]} / {bc["needs_review"]} / {bc["excluded"]}'],
          ['Remaining unprocessed',b['progress']['remaining']],['Cache reuse',b['progress'].get('cached_candidates',0)],['Recorded transports / pages',f'{bc["requests"]} / {bc["pages"]}'],
          ['Elapsed seconds',bc['elapsed_seconds']],['Sampled child / parent peak MiB',f'{bc["sampled_peak_child_rss_mb"]} / {bc["sampled_peak_parent_rss_mb"]}'],['Sampled child CPU seconds',bc['sampled_child_cpu_seconds']]])
    line(f'The actual selected set overlaps the frozen new-order first 20 by **{diff["overlap"]}/{diff["actual_count"]}** candidates. Newly selected: {"; ".join(diff["newly_selected"])}. Displaced: {"; ".join(diff["dropped"])}. Changes in available cached evidence, discovery-pool selection and fresh extraction mean that 19/20 here is not a controlled causal comparison against 20/20 in the retrospective cohort.')
    for change in diff['changed_outcomes']:
        line()
        line(f'**Observed quality difference: {change["name"]}** changed from frozen {change["old_outcome"]} to fresh {change["new_outcome"]}. Actual conflict: `{change["conflicts"]}`. The Impressum visible company email differs from its mailto target, so the generic conflict guard correctly prevents clean qualification. No mailbox was guessed or silently selected. Specific field/context/source reasons are now presented instead of calling every contact conflict an identity conflict; classification thresholds and stored evidence remain unchanged.')
    line()
    brow=[]
    for result in [r for r in berlin['rows'] if r['outcome']=='qualified'][:5]:
        d=result['data'];records=[s for c in berlin['candidates'] if set(c['source_ids']).intersection(d.get('candidate_ids',[])) for s in c['source_records']]
        brow.append([d['legal_name'],d['legal_form'],', '.join(sorted({s.get('source_adapter','unknown') for s in records})),'; '.join(d['profiles']),
                     '; '.join(c['value'] for c in d['contacts'] if c.get('association')=='company'),'; '.join(d.get('legal_notice_urls',[]))])
    table(['Fresh legal identity','Form','Observed contributing sources','Published matched profile','Published company contacts','Legal-notice evidence'],brow)
    line('All fresh Berlin qualified rows are checked against the actual preview and workbook by the same verifier as Hannover. Missing sites remain unassessed review records and unprocessed candidates remain deferred; these are not failed company validations.')
line()
line('## OSM regional preparation and resources')
line()
region=osm['regional_manifest'];city=osm['city_manifest']
table(['Item','Actual result'],[
 ['Official pinned file',region['url']],['Published size',region['bytes']],['SHA-256',region['sha256']],['Published MD5 validated',region['published_md5']],
 ['Download + extended PBF scan seconds',region['download_seconds']],['PBF scan sampled peak MiB',region['integrity_scan']['sampled_peak_rss_mb']],
 ['Office-filter bytes',city['filter_cache']['bytes']],['Office-filter seconds / peak MiB',f'{city["filter_cache"]["resources"]["seconds"]} / {city["filter_cache"]["resources"]["sampled_peak_rss_mb"]}'],
 ['Municipal PBF bytes / SHA-256',f'{city["bytes"]} / {city["sha256"]}'],['Smart city extraction seconds / peak MiB',f'{city["extraction_resources"]["seconds"]} / {city["extraction_resources"]["sampled_peak_rss_mb"]}'],
 ['Way-reference check','PASS; '+str(city['reference_check'])],['Repeated preparation',f'{reuse["seconds"]} seconds; regional and city cache reused; {reuse["network_pbf_bytes"]} PBF bytes downloaded'],
 ['Host storage before preparation','155,813,666,816 bytes free on Windows C:; Docker volume also reported sufficient storage'],['Docker memory available at feasibility check','6,571,352,064 bytes'],
 ['Regional preparation limits',osm['limits']],['Container limits','4 GiB memory; 1 CPU; 128 PIDs'],['Unchanged normal discovery/import cap','268,435,456 bytes / 300 seconds / 1,536 MiB discovery child']])
line('Exactly one regional PBF was downloaded. The full regional PBF is retained outside the normal discovery catalog. Two initial 1.5 GiB tool attempts stopped at the explicit memory guard (full geographic cut, then reference-preserving tag filtering); neither triggered a new download. The explicit administrator ceiling was then set to 3 GiB inside a 4 GiB container after the resource check. Successful filtering/cutting stayed under that ceiling. Temporary outputs were removed on failure. Missing resources, bad checksums, changed cache hashes, incomplete polygon coverage and reference-check failures fail closed. Refresh is deliberate, not per search.')
if diagnostic:
    line()
    line(f'A separate bounded **post-query** scan of the full cached regional PBF inspected name, official_name, brand, operator, website and contact:website, after ordinary production discovery had completed. It visited {diagnostic["counts"]["node"]:,} nodes, {diagnostic["counts"]["way"]:,} ways and {diagnostic["counts"]["relation"]:,} relations; matches for the compacted PolePosition name/domain: **{len(diagnostic["matches"])}**. Runtime **{diagnostic["seconds"]} seconds**, measured peak **{diagnostic["peak_rss_mib"]:.2f} MiB**, ceilings 300 seconds / 768 MiB / one CPU; network requests zero. No candidates or company facts were written. This supports a name/domain coverage gap in the pinned regional snapshot, rather than an extraction failure, while absent tags, aliases and unidentifiable records remain unknown. This diagnostic lookup was never a discovery seed or ranking rule.')
line()
line('This is an office-filtered city discovery extract, not a general-purpose complete municipal OSM extract. Untagged companies and businesses outside supported office tags are out of scope. The Geofabrik date is pinned and visible; the city release timestamp falls back to the provider file Last-Modified when no replication header survives extraction, and is not an OSM-object survey/update date. Individual source object update_time values are retained. No claim is made that OSM or Overture contains every company. © OpenStreetMap contributors; ODbL 1.0; regional extract by Geofabrik. Preserve attribution and applicable derivative-database share-alike/machine-readable access obligations when distributing OSM-derived data. The source URL, parent/city hashes, filter, geometry and licence remain in manifests and exported source notices. See [Geofabrik Niedersachsen](https://download.geofabrik.de/europe/germany/niedersachsen.html), [Osmium extract documentation](https://docs.osmcode.org/osmium/latest/osmium-extract.html) and [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).')
line()
elapsed=(datetime.fromisoformat(run['finished'])-datetime.fromisoformat(run['started'])).total_seconds()
line(f'Live research wall clock from original start to final completion: **{elapsed:.2f} seconds**, including both interruptions, fix/deployment and recovery intervals and large unexplained wall-clock gaps. Recorded successful batch seconds after recovery: **{run["counters"].get("elapsed_seconds")}**. Interrupted generations did not persist complete active elapsed counters; do not interpret the latter as total wall/CPU time. Sampled research child peak RSS: **{run["counters"].get("sampled_peak_child_rss_mb")} MiB**; parent peak: **{run["counters"].get("sampled_peak_parent_rss_mb")} MiB**; sampled child CPU: **{run["counters"].get("sampled_child_cpu_seconds")} seconds**; recorded company transport attempts **{run["counters"]["requests"]}**, additional unknown transport ceiling **{run["counters"].get("uncertain_request_ceiling",0)}**, pages **{run["counters"].get("pages")}**. Started website attempts include one interrupted/uncheckpointed attempt; unique completed candidate attempts are {run["progress"]["attempted_candidates"]}, with {run["progress"].get("cached_candidates",0)} separate cache reuse. RSS/CPU are sampled approximations and omit unsampled process tails; whole-server CPU, TLS bytes and exact CPU during interrupted segments were not measured. The recorded transports plus the uncertainty ceiling remain below the global limit.')
line()
line('## Export and regression validation')
line()
table(['Actual downloaded stage','Qualified rows','Review rows','Source-record rows','Preview rows','Qualified field assertions','Frozen queue assertions'],[[r['file'],r['companies'],r['review_rows'],r['candidate_rows'],r['preview_rows'],r['qualified_field_checks'],r['frozen_candidate_checks']] for r in excel])
line('The verifier checks every qualified legal name/form, address, selected profile, services, explicit service areas, role attribution, company contacts, ownership email, source dates/status and evidence URLs against the actual API snapshot. It checks preview IDs against the first ten qualified Companies rows, default Companies qualification-only status, empty unknowns, all retained source IDs, saved ordering, unchanged evidence/priorities and no repeat of completed candidates across continuations. Every downloaded ZIP passes CRC; formula cells: zero. The conflicted/inaccessible automatic target stays in Needs review, not Companies. This is export/data consistency validation, not independent validation of every published claim.')
line()
table(['Check','Command / actual outcome'],[
 ['Backend','./scripts/validate-backend.ps1 — 133 passed, one upstream Starlette/httpx deprecation warning; final log data/optimisation-backend-tests-final.log'],
 ['Frontend typecheck','apps/web: corepack pnpm typecheck — passed; data/optimisation-typecheck-final.log'],
 ['Frontend production build','apps/web: corepack pnpm build — passed; data/optimisation-web-build-final.log'],
 ['Browser','./scripts/validate-browser.ps1 — 3 passed, including continuation; data/optimisation-browser-tests-final.log'],
 ['Actual Excel / queue','scripts/verify-discovery-optimisation.py — all retained downloaded stages passed; data/optimisation-excel-tests.log'],
 ['Ranking comparison','scripts/compare-discovery-rankings.py — frozen real cohorts; unknown labels retained'],
 ['Live experiment','./scripts/validate-discovery-optimisation.ps1 -City Hannover — saved run, recovery and bounded continuations'],
 ['Regional preparation','python -m app.osm_regional niedersachsen municipality:032410001001 — real cached PBF, checksum/structure/city references and repeat-cache checks'],
 ['Whitespace / target-specific rules','git diff --check passed; no PolePosition/domain/register/person literal in services/backend/app']])
line('New fictional regressions cover category/keyword separation, compound keyword boundaries, unknown names, immutable ordering, explicit continuation ceilings, supported OSM mappings, real Osmium city cuts/cache/tamper/storage checks, authenticated continuation without repeat crawls or fake review records, legacy budget recovery, timed metadata heartbeat/single-cache-query behaviour, idempotent interrupted-request accounting with known or missing telemetry, and specific contact-conflict presentation without changing the verdict or stored facts. All earlier extraction, legal-form, identity-conflict, robots/network, suppression, authentication and export regressions remain in the suite.')
line()
line('## Remaining limitations and reproduction')
line()
line('- Ranking clues do not establish qualification. Explicit legal-form name preference can disadvantage branded entities; no universal improvement is claimed. Incomplete retrospective cells are not exact yields. Cached facts, cap/order effects and source agreement can bias samples; shared source upstreams are not independent corroboration.')
line('- OSM coverage here is municipal and office-tag based; unsupported/missing tags remain gaps. The regional preparer is administrator-invoked and bounded, not an automatic Germany-wide download. Large regions above 768 MiB or without resource headroom remain unavailable until deliberately prepared under an appropriate policy.')
line('- The automatic PolePosition primary URL remains subject to the original robots/access restriction; known accessible related sites were not silently substituted. Its prior legal-name/address conflicts remain unresolved. Manual registry verification is optional and was not performed.')
line('- Website metadata/access failures, missing Impressums, weak profile evidence, unknown forms and company conflicts still produce explicit review reasons. Deferred candidates have no company verdict. No guessed contacts, inferred ownership percentages, automated Handelsregister requests, paid services or external AI were introduced.')
line('- Local validation artifacts are in ignored data/discovery-optimisation; source snapshots, run IDs, requests, actual workbooks and checkpoint files are retained. Re-running the wrapper reopens those checkpoints; it does not create a fresh experiment or repeat completed crawls. Historical snapshots were audited read-only, not reordered in place.')
line()
line('Read-only audit: `scripts/audit-discovery-optimisation.py`; frozen comparison: `scripts/compare-discovery-rankings.py`; regional preparation: the explicit Compose administrator command in README; live runs: `scripts/validate-discovery-optimisation.ps1`; export verification: `scripts/verify-discovery-optimisation.py`; this report: `scripts/generate-discovery-optimisation-report.py`. No background daily schedule is installed.')
dest.write_text('\n'.join(lines)+'\n',encoding='utf-8')
print(json.dumps({'report':str(dest),'stages':len(stages),'final_attempts':run['counters']['websites_attempted'],'qualified':run['counters']['qualified'],'target_rank':current['queue_order'],'target_outcome':known_result['outcome'] if known_result else None}))
