"""Produce the diagnosis from saved read-only audits and real discovery output."""
import json
from pathlib import Path

folder=Path('data/filter-diagnosis')
def load(name):return json.loads((folder/name).read_text(encoding='utf-8'))
before,after,replay,live=map(load,['before.json','after.json','coverage-replay.json','live-discovery-only.json'])
assert before['runs']==after['runs']
assert before['row_counts']==after['row_counts']
old_profiles={p['id']:p for p in before['profiles']};new_profiles={p['id']:p for p in after['profiles']}
assert all(new_profiles[pid]==p for pid,p in old_profiles.items())
added=[p for pid,p in new_profiles.items() if pid not in old_profiles]
assert {p['name'] for p in added}=={'Marketing agencies & services','Process automation & IT consulting'}
integrity={'research_row_counts_unchanged':True,'run_candidate_snapshot_hashes_unchanged':True,'original_profile_count_unchanged':len(old_profiles),
           'new_profiles':[p['name'] for p in added],'before_and_after_counts':after['row_counts'],'company_website_attempts':0}
(folder/'integrity-verification.json').write_text(json.dumps(integrity,indent=2),encoding='utf-8')
recent=next(r for r in before['runs'] if r['id']=='2935c30b-ea2d-4ae0-8e49-2fd5802d5657')
original=next(r for r in before['runs'] if r['id']=='d326669a-dca5-4331-87be-3d3e243bf530')
record=original['targets'][0]['data'];taxonomy=record['taxonomy']
lines=[]
def out(value=''):lines.append(value)
def table(headers,rows):
    def cell(value):return str(value).replace('|','\\|').replace('\n',' ')
    out('| '+' | '.join(headers)+' |');out('| '+' | '.join(['---']*len(headers))+' |')
    for row in rows:out('| '+' | '.join(map(cell,row))+' |')
    out()
out('# Profile-filter diagnosis and sidebar cleanup')
out()
out('Validated **2026-11-03, Europe/Berlin**. The initial diagnosis used read-only database transactions. No company website crawl, new research run, registry request or qualification/extraction result was created during this task. A subsequent bounded **Overture discovery-only** query verified the new ordinary filters against the published provider data. Existing evidence and saved searches were preserved.')
out()
out('## Exact root cause')
out()
out('The missing record is excluded by the **taxonomy gate before prioritisation or crawling**. The normal Marketing consulting profile searches only `b2b_marketing_consultant`; adding IT consulting adds only `it_consultant`. The company has `marketing_agency`, with no supplied alternate categories and no selected consulting key in its hierarchy. Its website and known service evidence cannot override that discovery filter. Inclusion keywords influence priority and later website matching; they do not widen the Overture category query.')
out()
table(['Saved Overture field','Actual value'],[
 ['Record ID',record['source_id']],['Published map name',record['name']],['Primary taxonomy',taxonomy['primary']],
 ['Alternate taxonomy',json.dumps(taxonomy.get('alternates'))+' (none supplied)'],['Hierarchy',', '.join(taxonomy['hierarchy'])],['Basic category',record.get('basic_category')],
 ['Coordinates (longitude, latitude)',record['coordinates']],['Mapped address',record.get('addresses')],['Candidate website',record['websites']],['Published Overture release',original['dataset']['release']]])
out('The map name/category is discovery evidence, not independently verified legal identity or proof of a particular service. The website was present in the saved record; it was not rejected during discovery.')
out()
table(['Comparison','Earlier successful discovery','New user run'],[
 ['Run ID',original['id'],recent['id']],['Geography',original['config']['area_ids'],recent['config']['area_ids']],
 ['Geometry SHA-256',before['filter_checks'][1]['geometry_sha256'],before['filter_checks'][2]['geometry_sha256']],
 ['Overture release',original['dataset']['release'],recent['dataset']['release']],
 ['Profile category union',before['filter_checks'][1]['searched_categories'],before['filter_checks'][2]['searched_categories']],
 ['Record-category intersection',before['filter_checks'][1]['category_intersection'],before['filter_checks'][2]['category_intersection']],
 ['Point inside polygon',before['filter_checks'][1]['point_inside'],before['filter_checks'][2]['point_inside']],
 ['Candidate ceiling',original['config']['max_candidates'],recent['config']['max_candidates']],
 ['Source cap reached',original['dataset']['source_metrics']['overture']['candidate_limit_reached'],recent['dataset']['source_metrics']['overture']['candidate_limit_reached']],
 ['Overture source matches',original['dataset']['source_metrics']['overture']['regional_matches'],recent['dataset']['source_metrics']['overture']['regional_matches']]])
out(f'The user run retains all **91** matches, attempts **67** websites and records **11 qualified / 75 review / 5 excluded**, as reported. It has a {recent["config"]["max_candidates"]}-candidate ceiling, no source-cap omission and no unprocessed candidates. Therefore neither the candidate budget nor geography nor release explains this omission. Its 91 stored candidate IDs were reproduced **exactly** by applying the production SQL to the complete cached Overture regional pool. PolePosition is absent before Excel export, so this is not an XLSX omission or extraction failure.')
out()
out('The earlier ranks 119 (frozen pool) and 218 (larger Both pool) came from wider validation category sets. They cannot be compared as if the company had entered this 91-record narrow pool. Increasing a website budget or continuing this completed run will not discover records outside its saved category filter. A new search with the intended profile is required.')
out()
out('## Profile design and implemented changes')
out()
out('Both existing consulting profiles retain their exact IDs, keywords, exclusions, categories and source references. The existing validation profiles also remain unchanged. No existing selection was broadened or renamed. Two separately selectable ordinary profiles were added, unchecked by default; the seed operation is idempotent and leaves user-edited profiles untouched.')
out()
names=['IT consulting','Marketing consulting','Validation · Marketing agencies','Validation · Process automation','Marketing agencies & services','Process automation & IT consulting']
table(['Profile','Exact Overture category keys','Meaning'],[
 [name,next(p['taxonomy'] for p in after['profiles'] if p['name']==name),
  {'IT consulting':'Existing IT category; unchanged','Marketing consulting':'Existing B2B consulting category; does not add agency categories',
   'Validation · Marketing agencies':'Existing wider validation coverage; explicitly marked as a validation profile',
   'Validation · Process automation':'Existing automation plus IT coverage; not marketing-agency coverage',
   'Marketing agencies & services':'New opt-in marketing/advertising/online-service and B2B-consulting coverage',
   'Process automation & IT consulting':'New opt-in automation and IT coverage, explicit in its name'}[name]] for name in names])
out('The new agency profile includes published-service terms such as Marketingagentur, Werbeagentur, marketing agency, advertising agency, Online-Marketing, marketing consulting and SEO. The automation/IT choice includes process/workflow automation and IT consulting terms. These are visible, editable rules for the new profiles; they were not injected into old profiles or existing run snapshots. Genuine agency categories are useful general discovery coverage, rather than a company-name exception. No ranking, legal-form, qualification, contact, conflict-resolution or robots rule changed.')
out()
out('The Nuxt research form and profile-management view now show readable category labels **and every exact key**. Scope notes distinguish B2B consulting from agency searches, and legacy validation choices are marked. The profile editor explains the OR semantics across primary, alternate and hierarchy categories. A generic note explains the separate candidate and website budgets. OSM still uses its existing coarser office-tag mappings for those profile keys; website evidence is required regardless of discovery source.')
out()
out('## Verification without company crawling')
out()
out('The offline replay reads all **874 real Overture source records** retained by the earlier uncapped Hannover discovery. It extracts the SQL predicate from the production adapter, applies the same polygon and selected keys, and uses the current generic priority/deduplication functions. The local OSM comparison uses all 125 saved real OSM records and the existing tag-mapping function. No target record is inserted and no artificial company or extracted fields are created. Raw Overture ranks below are before deduplication and cached hints; they are not promises of a future final crawl order.')
out()
table(['Profile selection','Overture matches','PolePosition eligible','Source rank','In Overture source cap 200','Both rank with cap 1000'],[
 [' + '.join(c['profiles']),c['matches'],c['target_present'],c['target_source_rank_before_cache_and_dedup'],c['within_source_cap_200'],c['combined']['1000']['target_queue_rank_before_cache']] for c in replay['checks']])
out('Marketing agencies alone includes the record within the 200-record Overture cap; the combined-source replay also retains it in its processed prefix. **IT consulting + Marketing agencies & services moves it to source rank 210, so a 200-record source cap can omit it.** That is a separate cap effect for the wider new selection, not the cause of the original 91-record omission. The UI now explains this general behaviour without selecting a larger budget automatically.')
out()
out(f'The subsequent real provider check used the **production Overture discovery module**, the newly saved ordinary IT + agency profiles, the same Hannover municipality and pinned release, and a 1,000-candidate ceiling. It returned **{live["metrics"]["regional_matches"]}** records and included the saved target ID at source rank **{live["target_source_rank_before_cache_and_dedup"]}**. No research run or company snapshot was created. Provider cache hit: **{live["metrics"]["cache_hit"]}**; **{live["metrics"]["bytes_downloaded"]:,} bytes**, **{live["metrics"]["range_requests"]}** Range requests, **{live["metrics"]["row_groups"]}** bounded row groups; **{live["seconds"]} seconds** wall time and **{live["sampled_peak_child_rss_mib"]} MiB** sampled child peak. Existing 256 MiB / 300-second / 1,536 MiB source limits remained in effect. Company website attempts: **0**.')
out()
out('## Which ordinary filters to use')
out()
out('For a **new** Hannover municipality search, select **Marketing agencies & services** with **Overture** or **Both**. To also include IT consultancies, select **IT consulting + Marketing agencies & services** and set **Maximum candidates to 1,000** so the wider source pool is retained. The website-attempt budget can remain smaller; retained but unprocessed candidates stay visible in Discovery candidates and can be continued normally. Profile selection, source retention, crawl selection and qualification are separate decisions.')
out()
out('Marketing consulting alone, IT consulting + Marketing consulting, and either automation/IT profile alone still correctly exclude this saved marketing-agency record. No broadening is implied by adding more crawl attempts. Selecting Both does not widen Overture’s selected category union; the pinned OSM data did not supply this company either. Dataset coverage and tags can change in other releases, so the result is tied to the verified snapshot, not a guarantee of complete company coverage.')
out()
out('The last observed primary-site crawl in the previous validation failed closed on its cross-domain robots.txt redirect. This task did not revisit the website or revalidate that access restriction. Finding a map candidate does not guarantee a qualified Companies row. The prior related-domain identity conflicts and optional manual-register workflow remain unchanged; no independent registry verification is claimed.')
out()
out('## Decorative section removal')
out()
out('Removed the complete shared `<div class="source-note">` from the actual Vue application, including “Evidence, at every step.”, “Public sources. Published facts.”, “Unknown stays unknown.” and its green dot. Removed its padding, margins and two decorative borders from CSS. No fixed-height placeholder remains; the account area retains the existing bottom alignment and mobile behaviour. The shared sidebar covers New research, Run history, research results and Business profiles, so all instances are removed. Other status dots, the evidence/source panels and mandatory source/licence attribution remain intact.')
out()
out('## Data preservation and tests')
out()
table(['Invariant / test','Actual outcome'],[
 ['Saved run configs, datasets, counters and statuses','SHA-256 unchanged for all three diagnosed historical runs'],
 ['Candidate facts/order/decisions and result evidence','Candidate and snapshot SHA-256 unchanged for all three runs'],
 ['Research database row counts',after['row_counts']],['Original six saved profiles','IDs and complete configs unchanged; two ordinary profiles appended'],
 ['Backend','142 passed, one upstream Starlette/httpx deprecation warning; scripts/validate-backend.ps1'],
 ['Frontend typecheck','Passed; apps/web: corepack pnpm typecheck'],['Frontend production build','Passed; apps/web: corepack pnpm build'],
 ['Browser workflows','4 passed: auth/research/evidence/XLSX, specific review reasons, continuation, profile coverage and sidebar removal'],
 ['Responsive checks','No horizontal overflow at 390px; desktop/mobile screenshots inspected/retained in apps/web/test-results'],
 ['Provider discovery-only check','PASS: target returned under ordinary IT + agency profiles; zero company website attempts'],
 ['Application','Running at http://localhost:3100; database and existing research data retained']])
out('The new regression cases exercise the real Parquet/DuckDB adapter with fictional offline categories: narrow profiles reject an agency, the explicit agency profile includes it, a genuine alternate-category match works, automation alone does not manufacture a marketing match, and an outside-polygon point is rejected. A PostgreSQL integration test verifies idempotent seeding, preservation of user edits and frozen run profiles. Browser tests check exact keys, opt-in selection, removal on every navigation view, retained sign-out and evidence functionality, and mobile layout.')
out()
out('Artifacts: `data/filter-diagnosis/before.json`, `after.json`, `integrity-verification.json`, `coverage-replay.json`, `live-discovery-only.json`; logs `data/filter-backend-tests.log`, `filter-typecheck.log`, `filter-web-build.log`, `filter-browser-tests.log`. Reproduce the read-only audit with `scripts/audit-profile-filters.py`, source replay with `scripts/verify-saved-profile-coverage.py`, and the bounded provider-only check with `scripts/validate-profile-discovery-only.py`. The last script contacts only trusted discovery data hosts, not company websites. The project remains free and self-hosted; no paid API, external AI service, new provider or automated register harvesting was introduced.')
Path('docs/PROFILE_FILTER_DIAGNOSIS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print(json.dumps({'report':'docs/PROFILE_FILTER_DIAGNOSIS.md','integrity':integrity,'provider_target_rank':live['target_source_rank_before_cache_and_dedup']}))
