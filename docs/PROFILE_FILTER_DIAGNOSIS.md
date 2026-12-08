# Profile-filter diagnosis and sidebar cleanup

Validated **2026-11-03, Europe/Berlin**. The initial diagnosis used read-only database transactions. No company website crawl, new research run, registry request or qualification/extraction result was created during this task. A subsequent bounded **Overture discovery-only** query verified the new ordinary filters against the published provider data. Existing evidence and saved searches were preserved.

## Exact root cause

The missing record is excluded by the **taxonomy gate before prioritisation or crawling**. The normal Marketing consulting profile searches only `b2b_marketing_consultant`; adding IT consulting adds only `it_consultant`. The company has `marketing_agency`, with no supplied alternate categories and no selected consulting key in its hierarchy. Its website and known service evidence cannot override that discovery filter. Inclusion keywords influence priority and later website matching; they do not widen the Overture category query.

| Saved Overture field | Actual value |
| --- | --- |
| Record ID | 8639ff9a-f514-4a95-84f3-1b14e32ace98 |
| Published map name | PolePosition Solutions GmbH |
| Primary taxonomy | marketing_agency |
| Alternate taxonomy | null (none supplied) |
| Hierarchy | services_and_business, professional_service, marketing_agency |
| Basic category | professional_service |
| Coordinates (longitude, latitude) | [9.733230590820312, 52.41639709472656] |
| Mapped address | [{'freeform': 'Vahrenwalder Str. 269 A', 'locality': 'Hannover', 'postcode': '30179', 'region': None, 'country': 'DE'}] |
| Candidate website | ['https://polepositionsolutions.de/'] |
| Published Overture release | 2026-10-21.0 |

The map name/category is discovery evidence, not independently verified legal identity or proof of a particular service. The website was present in the saved record; it was not rejected during discovery.

| Comparison | Earlier successful discovery | New user run |
| --- | --- | --- |
| Run ID | d326669a-dca5-4331-87be-3d3e243bf530 | 2935c30b-ea2d-4ae0-8e49-2fd5802d5657 |
| Geography | ['municipality:032410001001'] | ['municipality:032410001001'] |
| Geometry SHA-256 | 505bcde1a56d5c2cd14d36d7b2b8b98e25c745a05955d56c17dc766a32e3c2b6 | 505bcde1a56d5c2cd14d36d7b2b8b98e25c745a05955d56c17dc766a32e3c2b6 |
| Overture release | 2026-10-21.0 | 2026-10-21.0 |
| Profile category union | ['advertising_agency', 'automation_service', 'b2b_marketing_consultant', 'internet_marketing_service', 'it_consultant', 'marketing_agency'] | ['b2b_marketing_consultant', 'it_consultant'] |
| Record-category intersection | ['marketing_agency'] | [] |
| Point inside polygon | True | True |
| Candidate ceiling | 1000 | 1000 |
| Source cap reached | False | False |
| Overture source matches | 874 | 91 |

The user run retains all **91** matches, attempts **67** websites and records **11 qualified / 75 review / 5 excluded**, as reported. It has a 1000-candidate ceiling, no source-cap omission and no unprocessed candidates. Therefore neither the candidate budget nor geography nor release explains this omission. Its 91 stored candidate IDs were reproduced **exactly** by applying the production SQL to the complete cached Overture regional pool. PolePosition is absent before Excel export, so this is not an XLSX omission or extraction failure.

The earlier ranks 119 (frozen pool) and 218 (larger Both pool) came from wider validation category sets. They cannot be compared as if the company had entered this 91-record narrow pool. Increasing a website budget or continuing this completed run will not discover records outside its saved category filter. A new search with the intended profile is required.

## Profile design and implemented changes

Both existing consulting profiles retain their exact IDs, keywords, exclusions, categories and source references. The existing validation profiles also remain unchanged. No existing selection was broadened or renamed. Two separately selectable ordinary profiles were added, unchecked by default; the seed operation is idempotent and leaves user-edited profiles untouched.

| Profile | Exact Overture category keys | Meaning |
| --- | --- | --- |
| IT consulting | ['it_consultant'] | Existing IT category; unchanged |
| Marketing consulting | ['b2b_marketing_consultant'] | Existing B2B consulting category; does not add agency categories |
| Validation · Marketing agencies | ['marketing_agency', 'advertising_agency', 'internet_marketing_service', 'b2b_marketing_consultant'] | Existing wider validation coverage; explicitly marked as a validation profile |
| Validation · Process automation | ['automation_service', 'it_consultant'] | Existing automation plus IT coverage; not marketing-agency coverage |
| Marketing agencies & services | ['marketing_agency', 'advertising_agency', 'internet_marketing_service', 'b2b_marketing_consultant'] | New opt-in marketing/advertising/online-service and B2B-consulting coverage |
| Process automation & IT consulting | ['automation_service', 'it_consultant'] | New opt-in automation and IT coverage, explicit in its name |

The new agency profile includes published-service terms such as Marketingagentur, Werbeagentur, marketing agency, advertising agency, Online-Marketing, marketing consulting and SEO. The automation/IT choice includes process/workflow automation and IT consulting terms. These are visible, editable rules for the new profiles; they were not injected into old profiles or existing run snapshots. Genuine agency categories are useful general discovery coverage, rather than a company-name exception. No ranking, legal-form, qualification, contact, conflict-resolution or robots rule changed.

The Nuxt research form and profile-management view now show readable category labels **and every exact key**. Scope notes distinguish B2B consulting from agency searches, and legacy validation choices are marked. The profile editor explains the OR semantics across primary, alternate and hierarchy categories. A generic note explains the separate candidate and website budgets. OSM still uses its existing coarser office-tag mappings for those profile keys; website evidence is required regardless of discovery source.

## Verification without company crawling

The offline replay reads all **874 real Overture source records** retained by the earlier uncapped Hannover discovery. It extracts the SQL predicate from the production adapter, applies the same polygon and selected keys, and uses the current generic priority/deduplication functions. The local OSM comparison uses all 125 saved real OSM records and the existing tag-mapping function. No target record is inserted and no artificial company or extracted fields are created. Raw Overture ranks below are before deduplication and cached hints; they are not promises of a future final crawl order.

| Profile selection | Overture matches | PolePosition eligible | Source rank | In Overture source cap 200 | Both rank with cap 1000 |
| --- | --- | --- | --- | --- | --- |
| Marketing consulting | 26 | False | None | False | None |
| IT consulting + Marketing consulting | 91 | False | None | False | None |
| Marketing agencies & services | 803 | True | 185 | True | 185 |
| IT consulting + Marketing agencies & services | 868 | True | 210 | False | 210 |
| Process automation & IT consulting | 71 | False | None | False | None |
| Marketing agencies & services + Process automation & IT consulting | 874 | True | 211 | False | 211 |
| Validation · Marketing agencies | 803 | True | 184 | True | 183 |
| Validation · Process automation | 71 | False | None | False | None |

Marketing agencies alone includes the record within the 200-record Overture cap; the combined-source replay also retains it in its processed prefix. **IT consulting + Marketing agencies & services moves it to source rank 210, so a 200-record source cap can omit it.** That is a separate cap effect for the wider new selection, not the cause of the original 91-record omission. The UI now explains this general behaviour without selecting a larger budget automatically.

The subsequent real provider check used the **production Overture discovery module**, the newly saved ordinary IT + agency profiles, the same Hannover municipality and pinned release, and a 1,000-candidate ceiling. It returned **868** records and included the saved target ID at source rank **210**. No research run or company snapshot was created. Provider cache hit: **False**; **13,468,380 bytes**, **34** Range requests, **8** bounded row groups; **12.16 seconds** wall time and **300.4 MiB** sampled child peak. Existing 256 MiB / 300-second / 1,536 MiB source limits remained in effect. Company website attempts: **0**.

## Which ordinary filters to use

For a **new** Hannover municipality search, select **Marketing agencies & services** with **Overture** or **Both**. To also include IT consultancies, select **IT consulting + Marketing agencies & services** and set **Maximum candidates to 1,000** so the wider source pool is retained. The website-attempt budget can remain smaller; retained but unprocessed candidates stay visible in Discovery candidates and can be continued normally. Profile selection, source retention, crawl selection and qualification are separate decisions.

Marketing consulting alone, IT consulting + Marketing consulting, and either automation/IT profile alone still correctly exclude this saved marketing-agency record. No broadening is implied by adding more crawl attempts. Selecting Both does not widen Overture’s selected category union; the pinned OSM data did not supply this company either. Dataset coverage and tags can change in other releases, so the result is tied to the verified snapshot, not a guarantee of complete company coverage.

The last observed primary-site crawl in the previous validation failed closed on its cross-domain robots.txt redirect. This task did not revisit the website or revalidate that access restriction. Finding a map candidate does not guarantee a qualified Companies row. The prior related-domain identity conflicts and optional manual-register workflow remain unchanged; no independent registry verification is claimed.

## Decorative section removal

Removed the complete shared `<div class="source-note">` from the actual Vue application, including “Evidence, at every step.”, “Public sources. Published facts.”, “Unknown stays unknown.” and its green dot. Removed its padding, margins and two decorative borders from CSS. No fixed-height placeholder remains; the account area retains the existing bottom alignment and mobile behaviour. The shared sidebar covers New research, Run history, research results and Business profiles, so all instances are removed. Other status dots, the evidence/source panels and mandatory source/licence attribution remain intact.

## Data preservation and tests

| Invariant / test | Actual outcome |
| --- | --- |
| Saved run configs, datasets, counters and statuses | SHA-256 unchanged for all three diagnosed historical runs |
| Candidate facts/order/decisions and result evidence | Candidate and snapshot SHA-256 unchanged for all three runs |
| Research database row counts | {'research_runs': 55, 'discovery_candidates': 11749, 'run_result_snapshots': 7076, 'companies': 2051} |
| Original six saved profiles | IDs and complete configs unchanged; two ordinary profiles appended |
| Backend | 142 passed, one upstream Starlette/httpx deprecation warning; scripts/validate-backend.ps1 |
| Frontend typecheck | Passed; apps/web: corepack pnpm typecheck |
| Frontend production build | Passed; apps/web: corepack pnpm build |
| Browser workflows | 4 passed: auth/research/evidence/XLSX, specific review reasons, continuation, profile coverage and sidebar removal |
| Responsive checks | No horizontal overflow at 390px; desktop/mobile screenshots inspected/retained in apps/web/test-results |
| Provider discovery-only check | PASS: target returned under ordinary IT + agency profiles; zero company website attempts |
| Application | Running at http://localhost:3100; database and existing research data retained |

The new regression cases exercise the real Parquet/DuckDB adapter with fictional offline categories: narrow profiles reject an agency, the explicit agency profile includes it, a genuine alternate-category match works, automation alone does not manufacture a marketing match, and an outside-polygon point is rejected. A PostgreSQL integration test verifies idempotent seeding, preservation of user edits and frozen run profiles. Browser tests check exact keys, opt-in selection, removal on every navigation view, retained sign-out and evidence functionality, and mobile layout.

Artifacts: `data/filter-diagnosis/before.json`, `after.json`, `integrity-verification.json`, `coverage-replay.json`, `live-discovery-only.json`; logs `data/filter-backend-tests.log`, `filter-typecheck.log`, `filter-web-build.log`, `filter-browser-tests.log`. Reproduce the read-only audit with `scripts/audit-profile-filters.py`, source replay with `scripts/verify-saved-profile-coverage.py`, and the bounded provider-only check with `scripts/validate-profile-discovery-only.py`. The last script contacts only trusted discovery data hosts, not company websites. The project remains free and self-hosted; no paid API, external AI service, new provider or automated register harvesting was introduced.
