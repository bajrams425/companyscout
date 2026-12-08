# Nationwide benchmark — 20 November 2026

This was a real, bounded research experiment through CompanyScout's existing discovery, crawler, qualification and authenticated Excel-export workflows. It was not a simulated 22,413-company benchmark. The user imposed a **maximum two-hour live-research window**, including time already elapsed. The national volume and paid-provider replacement objectives were not achieved. The final release decision is recorded in [FINAL_RELEASE_ACCEPTANCE.md](FINAL_RELEASE_ACCEPTANCE.md).

No real email was sent. Microsoft remained disconnected; the sender remained paused with emergency stop and all server-side delivery/access flags disabled. The original three accepted test messages, counters, unsubscribe and blacklist records were preserved. No provider connection, mailbox verification, SMTP probing or registry harvesting was performed.

## Execution and counting method

The live window started at **15:18:35.881864 UTC** and expired at **17:18:35.881864 UTC** (16:18–18:18 Berlin). The deadline guard used the existing authenticated cancellation endpoint at 17:18:26.390348 UTC. Every selected live run was terminal by 17:18:28.564572 UTC; the latest retained successful page was collected at 17:18:21.233814 UTC. The STOP reason and controller cursor remain retained. No additional live crawling or source downloads were performed after the cutoff.

The experiment ran in a separate Compose project, `companyscout-national-20261120`, restored from a consistency-checked private backup. Original research data was mounted read-only; the original application's database, cache and export files were not used as writable benchmark storage. Authentication, CSRF, production extraction/qualification and the real RQ export queue were used. No candidate identities, contacts, examples or extraction outcomes were manually injected.

Before corrective code changes, the original 43 Run rows, 8,123 Candidate rows and 990 Snapshot rows were frozen with hashes. The 994 completed candidate decisions produced 990 snapshots because four candidates merged into already retained legal-company results within a run. Immutable originals and linked correction IDs are delivered separately. Re-extraction of retained pages, requalification of structured historical facts and contact-pattern evaluation happened offline after the live window; they are not additional company investigations or additional fresh crawls. Original source dates remain distinct from new processing dates.

### A–N results and denominators

| Metric | Actual result | Scope |
|---|---:|---|
| A1 Observed matching raw source hits | 34,776 | Non-deduplicated hits observed across the bounded queries |
| A2 Retained raw source records | 8,149 | 26,627 further source observations omitted by the source cap; their fields are unknown |
| B Deduplicated retained candidate/place groups | 8,123 | Not proven distinct legal entities |
| C Selected processing pool / candidates actually selected for website attempts | 8,123 / 269 | Independent website budgets left most candidates deferred |
| Unique usable primary candidate website hosts | 6,890 | First usable URL per candidate, canonical host; not company ownership proof |
| D Unique website hosts attempted | 256 | 269 distinct candidate attempts including the recovered incomplete attempt |
| E Hosts yielding permitted retained pages | 184 | 71.88% of attempted hosts; includes nonqualifying/placeholder/directory pages |
| F Strict distinct corroborated companies investigated | **103** | 0.46% of 22,413; broader page-backed company observations: 190 |
| G Pipeline-qualified company results | **68** | 62 also satisfy strict national-target identity/uniqueness support; six do not |
| H Needs-review results | **754** | 120 page-assessed, 75 access failed, 544 no website and 15 rejected URL |
| I Excluded results | **168** | 166 source-reported permanently closed, two excluded after page assessment |
| J Deferred/pending candidates | **7,129** | 7,065 deferred + 64 pending at cancellation; not failed company validations |
| K Identified own-company decision-makers | **75** | 54 P1, four P2, 17 P3; all 75 are also profile-relevant in this cohort |
| L People with published individual work email | **20/75 (26.67%)** | One covered person counted once |
| M People with generated, unverified suggestion | **0/75 (0%)** | Actual pattern capability was exercised; unsupported results withheld |
| N No individual work email / uncertain association | **55/75 (73.33%) / 0** | Generic company addresses remain separate |

The corrected dataset contains 990 company observations/reporting groups, with 68 qualified, 754 review and 168 excluded. Original live snapshots were 74/748/168; their source evidence and original classifications remain preserved. These counts are not added to the corrections. Of the 168 exclusions, 94 were classified from closed-source metadata while having no website and 72 were explicitly source-excluded. “Permanently closed” is a map-source signal, not independent registry status. The 190 page-assessed observations comprise 68 qualified, 120 review and two excluded. Review reasons are nonexclusive: 143 results lack selected-profile evidence, 141 lack an established allowed legal form, 101 lack a fetched legal notice, 100 lack corroborated candidate identity and 24 have identity conflicts. Access failures include 25 cross-site robots redirects refused, 15 DNS failures, five robots HTML/login responses, five cross-site redirects refused and three timeouts; remaining exact errors are retained individually.

The strict 100-company Stage A volume was observed (final corrected F=103), but the controller did not formally complete its distributed round/quality gate before cutoff. Stages B=500, C=2,000 and D=22,413 were not executed. All 16 states have strict investigations; 38 of the 43 selected municipalities have at least one strict investigation and all 43 have page-backed observations. This is geographic breadth within a small sample, not national company coverage.

An investigation for the 22,413 target requires actual website evidence evaluating company identity, industry and location, explicit legal name/form and a conservatively corroborated identity. Complete register court/type/number, or full legal name plus domain and published address, supports grouping. Conflicting identities remain unresolved. A domain alone, a map location, a failed fetch, a completed metadata decision, a deferred candidate or an inferred contact does not satisfy this denominator.

Pipeline-qualified observations are reported as accepted pipeline outcomes; the stricter identity-supported target count and its qualified subset are separate. Mixed reporting groups include unresolved Company-ID groups and are not all independently proven unique legal companies. Person coverage uses the chosen assessed-evidence-preferred observation per reporting group, avoiding repeated offices and multiple addresses inflating a person's covered count.

The primary email metric is **identified P1/P2/P3 people with at least one explicitly attributed published individual work email / all identified P1/P2/P3 people evaluated in pipeline-qualified company observations**. The profile-relevant subset is reported separately. Company-level email, generic company email, generated suggestions, uncertain associations and missing individual email are separate classes. Generated suggestions are never verified mailboxes. Neither a publication nor a domain/MX check establishes deliverability.

## Geographic and business-profile selection

The selection was frozen before new candidate/contact-completeness inspection. Seed: `CompanyScout national geography 2026-11-20 v1`. The stored BKG frame contained 10,939 municipalities in all 16 states. The initial 43 municipalities comprised a declared major, secondary and smaller municipality in each territorial state, with explicit city-state exceptions; 10,896 remaining municipalities were placed in a deterministic, contact-blind state reserve order. Berlin, Hamburg, München and Hannover were included without reallocating failed small-town batches to those four cities.

Population and settlement-type fields were not retained by the historical BKG import. These are qualitative predeclared strata, not statistically verified population bands or a probability-representative German company sample. Each municipality initially received five website attempts; a second geographically distributed continuation round began but did not finish. Ordered ranking, source caps, unequal local candidate availability and the partial second round affect every comparison.

| Existing user-facing profile | Actual Overture taxonomy keys |
|---|---|
| Business & management consulting | `business_consulting` |
| IT consulting | `it_consultant` |
| Marketing consulting | `b2b_marketing_consultant` |
| Marketing agencies & services | `marketing_agency`, `advertising_agency`, `internet_marketing_service`, `b2b_marketing_consultant` |
| Process automation & IT consulting | `automation_service`, `it_consultant` |
| Industrial & engineering consulting | `manufacturing_and_industrial_consultant` |

The existing allowlist was GmbH, UG (haftungsbeschränkt), AG, OHG, KG, GmbH & Co. KG and e.K. Missing legal form remained reviewable. No profile was silently broadened. The existing management profile's Personalvermittlung exclusion is applied by the current multi-profile qualification rules and can exclude mixed-service businesses; that selection limitation was preserved. Profile memberships overlap and cannot be added as unique companies. Employee count/company size stays unknown without evidence.

Actual state/municipality observations, selected IDs, geometry hashes, legal-form counts, profile memberships, source modes and field completeness are included in the machine-readable package and analysis files. Municipal source-hit counts and legal-company grouping counts have different denominators.

## Sources and national feasibility

The current official Overture metadata preflight validated release **2026-11-18.0**, Places v2 columns and all configured profile taxonomy keys against the official taxonomy CSV dated 2026-10-21.0. Actual regional queries then validated nested Parquet structure and spatial filtering. No global Overture dataset was downloaded. Parquet range transfers totalled **402,295,735 bytes**; this counter excludes separately bounded STAC/taxonomy metadata and is not presented as all network traffic.

Overture was the live baseline for all six profiles. OSM's existing adapter supports only five of those profiles; industrial/engineering consulting is not mapped. Cached Geofabrik data covered only **4/43** chosen municipality geometries: Berlin, Hamburg, München and Hannover. The other 39 were visibly unavailable. A national “Both” run would therefore be misleading. The historical Niedersachsen parent was 509,241,627 bytes; the existing municipal Hannover cut was 155,798 bytes. Earlier retained preparation measurements reached about 2.58 GiB RSS for extraction and 2.11 GiB for the office filter, so simultaneous all-Germany preparation was not justified on this memory-constrained host. No new regional PBF was downloaded or national OSM coverage asserted.

A separate **offline cached-source supplement**, after the live cutoff, read the existing Hannover municipal cut through the actual OSM adapter with the five supported profiles. It returned 149 candidates: 115 with usable URLs, 34 without, and 112 unique usable hosts. Of those hosts, 22 overlapped the 458 hosts in Hannover's retained Overture pool; 90 were additional to that capped pool. This does not establish absence from the entire Overture release, legal-company uniqueness, qualification or contact coverage. The different source dates and the Overture-only industrial profile further prevent an identical-population comparison. These candidates received **zero website attempts and zero investigation credit**.

The same supplementary probe applied an additional 1,536 MiB **virtual address-space** limit. Berlin, Hamburg and Oberbayern/München reads stopped with bounded mmap allocation errors. Production discovery limits RSS instead; these stricter-probe failures do **not** demonstrate ordinary production OSM failure or physical-RAM exhaustion. Their source-overlap measurements remain inconclusive. No limit was raised and no large scan was retried. The cumulative process RSS maximum across all four reads was 403.04 MiB, not a separate Hannover peak. Exact metadata/results are in `cached-osm-supplement.json`.

Overture attribution/licensing is retained per source record and in each workbook's source sheet; see <https://docs.overturemaps.org/attribution/>. Cached OSM data remains attributed **© OpenStreetMap contributors; ODbL 1.0; regional extract by Geofabrik**, with <https://opendatacommons.org/licenses/odbl/1-0/> and original extract hashes/URLs. ODbL attribution and applicable database reuse/share-alike obligations remain applicable to derived OSM databases. BKG administrative boundaries retain their stored data-licence Germany attribution. Packaging does not remove these notices or confer rights to unrelated source webpages.

## Resource limits, interruption and continuation

One worker and conservative per-host scheduling were retained. Company limits were eight pages, at most 30 actual HTTP requests, 160 seconds, 512 MiB crawler memory, one active request per host and at least the configured 1.5-second host delay (robots crawl delays can require more). Discovery limits were 256 MiB transferred per operation, 300 seconds and 1,536 MiB. The worker was capped at one CPU/2 GiB; its API at one CPU/768 MiB, database 512 MiB, Valkey 128 MiB and web 256 MiB. Source pools were capped at 500 candidates per municipality; ordinary per-run API ceilings and continuation limits remained intact.

Expansion budgets additionally capped 60,000 website attempts, 1.8 million company HTTP requests, 16 GiB Parquet range bytes, 4 GiB source cache, 8 GiB generated exports, 2 GiB retained captures and 300 MiB child temporary files. These were ceilings, not targets or evidence of achievable throughput. Resource monitoring held new batches after sustained low host/guest memory, high commit or low disk; critical resource/OOM conditions would cancel safely. Offline contact/export operations also enforced a fresh 512 MiB host-memory floor and stopped rather than lowering it.

A real Windows Modern Standby event interrupted the Potsdam batch: 15:50:13.979365–16:41:32.204518 UTC, **51 minutes 18.225 seconds** inside the two-hour wall budget. The stale-heartbeat guard marked the run interrupted; ordinary authenticated Retry resumed saved candidates. Two previously completed candidate status/data hashes remained unchanged and charged attempt/request counters were not reset. No OOM kill or new container restart caused this interruption. The original 10 worker restarts were pre-job bootstrap import failures, not ten benchmark crashes. An older historical November interruption remains unproven and is not attributed to this event.

A temporary system-awake request was used after recovery and released after local validation; no permanent sleep, display, security or tenant policy was changed. The deadline was not extended by standby. The research controller's checkpoints, source caches, raw captures and cancellation state support explicit later resumption, but the expired budget and retained STOP prevent this task from starting another crawl automatically.

Within the live window, 294 monitor samples recorded a minimum 300 MiB available host RAM, maximum 82% host commit, minimum 5,234,139,136 bytes available guest RAM and minimum 168,217,432,064 bytes free host disk. No critical sample or worker OOM kill was observed. Sampled container memory peaks were worker 403.6 MiB, API 445.3 MiB, database 200.4 MiB, web 22.32 MiB and Valkey 9.69 MiB. These are sampled values, not continuous maxima. Production child accounting separately recorded maximum child RSS 304.1 MiB, parent RSS 292.6 MiB and 409.52 summed sampled child CPU seconds; that is not total system CPU time.

The two-hour window minus confirmed standby was 4,121.775 seconds; it is not CPU time or a guaranteed throughput denominator. There were 269 website-attempt events including repeats/recovered incomplete work, 1,507 observed company HTTP request attempts and 803 retained page observations. Unique attempted/accessed hosts are separately counted below. Resource and request summaries refer to original live observations only and exclude later tests/replays/exports.

## Accuracy audit, defects and corrective processing

The manual audit selected 25 cases by state/profile/status using a frozen, contact-blind protocol and reviewed retained original pages before viewing corrected extraction. It covered 12 states. A separately frozen eight-case supplement covered the other four states and was kept out of the first sample's denominator. Source-fact hashes, case IDs, original predictions, corrected predictions and transparent adjudications are retained. These are source-publication checks, not independent Handelsregister verification or proof of current mailbox ownership.

The final `.9` paired comparison matched all 33 selected original cases to exactly one corrected snapshot. The 25-case base was across 12 states; the eight additional cases covered the other four states. Both cohorts informed corrections, so final agreement is post-fix diagnostic evidence, not an untouched test set or national accuracy estimate.

| Base 25 source-reviewed cases | Original v6 | Final v9 |
|---|---:|---:|
| Qualified / review | 14 / 11 | 13 / 12 |
| Supported asserted legal names | 18/19 | 19/19 |
| Supported asserted legal forms | 19/19 | 19/19 |
| Complete person names, literal roles and company attribution supported | 30/32 | 38/38 |
| Supported relevant own-company decision-maker claims | 27/29 | 35/35 |
| Complete-name decision-maker targets captured | 27/72 (37.50%) | 35/72 (48.61%) |
| P1/P2/P3 tier agreement among supported claims | 26/27 | 34/35 |
| Supported asserted individual-email associations | 8/8 | 8/8 |
| Correct municipality decision where first-party evidence resolves it | 22/24 | 24/24 |

Six of the 25 cases lacked decidable legal name/form evidence and one lacked decidable geography; those unknowns are not counted as correct extracted fields. The remaining tier disagreement is a published department-lead title ranked P3 instead of P2; its exact title remains retained. Many source-visible management/staff names still were not captured, as the 35/72 diagnostic recall shows. At least four profile-bearing business models remained uncertain under a strict service-business interpretation; an accepted keyword/profile is not asserted as independent business-relevance accuracy.

In the separate eight-case supplement, qualified/review changed 4/4 to 3/5. Five decidable legal names/forms were source-supported. Five of six person records belonged to the intended company; the sixth was a directory publisher's director, with no decision-maker priority and unresolved company identity. Both asserted own-company decision-maker claims were supported; no individual emails were asserted. Decidable first-party geographic agreement improved 4/5 to 5/5, with three unverifiable cases retained separately. General-partner executives and bare representation are not promoted into directly proven operational authority.

The additional publication-enriched census inspected **all 22 previously asserted qualified personal-email claims**: all literal addresses/roles existed, but only 20 had supported individual attribution. Two were general/company contacts. The eight testimonial authorities were a separate export-triggered defect outside both manual cohorts. These targeted findings have their own denominators; they are not eight failures in the 25-case precision table. No representative confidence interval, independent registry check or mailbox-delivery accuracy is claimed.

Confirmed generic defects fixed during this milestone included clipped excerpt names presented as complete people, a project heading joined to an unrelated form as a false person, missed own-company management biography/academic-title variants, incorrect standalone Dienstanbieter heading claims, stale legacy person projections, regulator addresses treated as own offices, partner service areas attributed to the company and current municipal-address contradictions overridden by historical map locations. Old evidence is retained; only explicitly proven same-URL/same-date computed claims are superseded. Genuine identity/date conflicts remain reviewable.

Candidate audit metadata also incorrectly inherited a previous winning company snapshot's crawl metadata after a weaker office merged into it. The incoming post-scrub crawl/cache decision is now captured before the merge; the company winner and qualification rules are unchanged. Three integration controls reproduce and prevent the defect. Preflight of all 268 retained benchmark captures found **zero historical page-count mismatches**, so the four actual snapshot merges are not misreported as four corrupt records.

The geographic supplement found another material false positive: a repeated own-operator legal block caused an earlier published address to be dropped when the register container was narrowed. A generic same-operator/address-bound fix now retains that own address; the actual Adler retained-source control changes Weimar qualification to geographic review for its published Großneuhausen address. A separate false mismatch, Landau versus the official Landau in der Pfalz name, is accepted only when the published full street/house/postcode agrees with the source address and its point is inside the stored selected polygon. Different houses, streets, postcodes, outside points and CSV-only assertions remain negative controls. No city/company identity is hardcoded into production rules.

The real post-generation XLSX queue also exposed a psycopg `DuplicatePreparedStatement` failure: forked RQ workhorses inherited a PostgreSQL pool warmed by parent recovery queries. A generic registered child-only `engine.dispose(close=False)` clears the child pool while preserving the parent connection. Focused tests execute two sequential actual RQ XLSX jobs from a warmed/prepared parent and verify distinct parent/child PostgreSQL PIDs and a still-usable unchanged parent. Failed jobs and the first successful older workbook were preserved; final exports were regenerated only after this fix.

Native workbook inspection then triggered a separate source check: eight people quoted in explicitly marked customer testimonials belonged to other published employers, but had been classified as the agency's own decision-makers. A generic DOM/source-scoped affiliation guard now preserves names, exact quoted roles, other-employer evidence, URL/date and historical contacts while withholding own-company authority. It also protects merged evidence, cached contacts and the pattern helper. Independent own-company role evidence from a different source stays eligible.

A census of all 22 previously asserted qualified personal-email claims found 20 supported named-card associations and two company/general addresses, not personal addresses. Generic company/legal-contact scope guards correct those two without a lexical address blacklist or rejecting genuinely named cards that also serve company contact duties. Read-only dashboard/export guards prevent historical published/generated Address records from silently restoring those individual-email claims. Raw address history and counters remain unchanged. Final CONTACT/EXTRACTOR/EXPORT versions are **`2026-11-20.9`**; role ranking stays `2026-11-20.2`. Earlier 83-person/22-personal-email `.8` totals are diagnostic archives and are not final acceptance figures.

The final correction workflow created linked new runs from hash-verified retained raw captures through the same production extraction/finalization/persistence code. Structured-only fallbacks are explicitly labelled requalified, not re-extracted. It preserved original Run/Candidate/Snapshot hashes, checkpoint bytes and collection dates, and trapped external HTTP/mailbox paths. No manual source labels were written into production results.

## Contact availability and missingness

Among the 68 qualified company results:

| Field | Present | Missing | Missing percentage |
|---|---:|---:|---:|
| Legal name and legal form | 68 | 0 | 0% |
| Complete register court/type/number | 51 | 17 | 25.00% |
| Published company-level email | 63 | 5 | 7.35% |
| General company telephone | 60 | 8 | 11.76% |
| Identified own-company decision-maker | 39 | 29 | 42.65% |
| At least one published individual work email | 6 | 62 | 91.18% |
| Generated suggestion | 0 | 68 | 100% |
| Published business-activity text | 68 | 0 | 0% |
| Explicit published geographic service area | 5 | 63 | 92.65% |
| Supported employee count/company size | 0 | 68 | 100% |

Qualified legal forms were 61 GmbH, five GmbH & Co. KG, one AG and one e.K.; the other allowed forms had no qualified result in this sample. Matched profile memberships were marketing agencies/services 55, business/management 16, process automation/IT 13, IT consulting 12, marketing consulting five and industrial/engineering one. They overlap and are not additive; the industrial result lacks the stricter identity support needed for F.

The primary and profile-relevant person denominators happen to be identical here: 75 identified people, 20 published (26.67%), zero suggestions, zero uncertain individual-email classifications and 55 without individual email (73.33%). The combined published-or-suggested metric is also 26.67%, with no generated addresses; it does not establish deliverability. Historical testimonial people remain in source/history data but are excluded from own-company decision-maker counts. The two corrected company mailboxes remain company contacts.

The pattern workflow used actual local authenticated API calls and exact previously persisted pattern-review events, never seeded examples. It finished with zero preferred suggestions. Evidence-signature request counts and role/published-email skips are operational measurements, not person coverage denominators. Final `.9` recorded 54 withheld evidence-signature results: 49 without supported named examples, two with unresolved middle/compound names and three with conflicting patterns. One was a new actual API evaluation and 53 exactly reused previously persisted actual API results. The operational pre-filter skipped 21 as already published, although the current scoped API and canonical dataset correctly have only 20 personal emails: one Company-only cached Hesse claim affected this pre-filter. Its effective contact/detail/export address is explicitly general-company, not individual. This is a remaining measurement/availability limitation; it is not a 21st covered person or proof that every missing person's generation route was exercised.

The main barriers are unpublished individual addresses, generic-only contact pages, companies publishing only legal representatives, missing/blocked company pages, source/taxonomy gaps, incomplete name/role context and ambiguous naming patterns. Conservative pattern generation requires observed named-person examples and rejects conflicting patterns or unresolved compound names. No catch-all, guessed fallback or mailbox probing was introduced. Where no supported example exists, the appropriate result remains unknown.

## Dropcontact comparison

No authorised provider company/person CSV or XLSX was supplied or found in the bounded inspected locations. The reported **44,825 companies / 59.9%** figure remains user-reported with an unconfirmed people/cohort denominator. This experiment's unmatched, prioritized sample cannot establish equivalence or replacement performance, even if any isolated percentage happens to be higher.

The offline conservative comparison utility is implemented and tested. It accepts multipart local company/person exports, retains conflicting legal identities and ambiguous people for review, distinguishes provider-reported validation from publication/delivery and requires company identity plus full person name and a corroborator for person matches. Existing per-file and total bounds remain explicit. Expected columns, commands and a bounded CSV splitter are documented in [BENCHMARK.md](BENCHMARK.md). The matched business comparison remains **pending**.

## Dashboard, Excel and test acceptance

Final runtime checks:

| Check | Actual outcome |
|---|---|
| `pwsh -File scripts/validate-backend.ps1 -SkipBuild -TestSubnet 10.253.206.160/28` | **798 passed, zero skipped**, one existing TestClient deprecation warning; 68.83 seconds. All 172 captured source hashes unchanged. |
| Nuxt frontend `pnpm typecheck` | PASS, exit 0; existing pinned dependencies, 512 MiB Node heap |
| Nuxt production `pnpm build` | PASS, exit 0; no dependency install/upgrade |
| Playwright browser workflow suite | **12/12 passed**, about 1.5 minutes; isolated offline discovery fixtures, hard provider refusal, all history explicitly simulated |
| Actual final 43-workbook structural/provenance validation | **2,690 checks passed**, zero failures |
| Complete package versus actual XLSX field/ID/status parity | **4,436 checks passed**, zero failures |
| Native Microsoft Excel 16.0 | PASS: representative actual final workbook, 13 sheets, seven qualified companies/nine contact rows, read-only/macros disabled/no link updates/no error; bytes unchanged |
| Frozen audit-comparator tools | Six offline tests passed separately, 0.09 seconds |

The frontend and 12 browser tests preceded the final backend-only affiliation/mailbox fixes; UI/types stayed unchanged. Those later runtime changes are covered by the final 798-test suite and the actual `.9` RQ/XLSX/scoped dashboard checks. Earlier focused tests overlap the full backend suite and are not added to 798. Final test containers used fresh random fixture credentials, read-only source/scripts, internal networks and all delivery gates false; stopped services/volumes were retained. The 12 simulated message rows are not production messages or research results.

The native workbook and HTML-derived desktop screenshots were visually inspected. Headers, source/status fields, separate general/person email cells, blank unknowns, `Email` then `Generate`, freezes/filters and 13 sheets were preserved. Long wrapped company provenance produces tall rows; this remains a usability limitation, not a missing-data repair.

Not every initial attempt succeeded. The retained failure evidence is part of this acceptance:

| Observed issue | Outcome |
|---|---|
| Windows standby interrupted a live workhorse | Ordinary Retry preserved finished candidates; absolute deadline unchanged. |
| Actual queued XLSX failed with duplicate PostgreSQL prepared statement | Generic fork-pool fix; real sequential-RQ regression plus final real workbook verification. |
| Contact/export postprocessing encountered host RAM below 512 MiB | Stopped with history/state preserved; resumed only after the existing floor recovered. |
| Earlier full backend harness omitted `/scripts` | 731 tests passed/37 setup errors; mount corrected, subsequent full suites passed. No failing assertion was weakened. |
| Initial fork-test helper imported unavailable `openpyxl` unnecessarily | Replaced the unused helper import with existing standard-library ZIP/XML checks; no dependency installed. |
| First offline replay lacked `PYTHONPATH=/app` | Failed before application import/database changes; explicit environment corrected. |
| First isolated frontend build lacked Corepack's cached package-manager runtime | Reused the existing pinned cache; no dependency upgrade/install. Later typecheck/build passed. |
| Three supplementary cached OSM reads failed under an additional virtual-AS cap | Retained as inconclusive bounded probes, not production RSS failures; no raised limit or extra download. |
| Two audit-only comparator files changed during the earlier `.8` full backend run | Runtime modules/backend tests were unchanged; six frozen comparator tests passed separately. The later final `.9` full suite passed with all 172 captured source hashes unchanged. |

Actual application workbooks preserve all 13 sheets, qualified-only `Companies`, exact titles, separate published/generated/missing classifications, `Generate` immediately after `Email`, evidence URLs/dates, stable source/company/person/contact IDs and operational sent-count/DNC/reason fields. Unknown values remain empty. Workbook parts are copied from authenticated RQ downloads, not manually re-authored. The outer delivery manifest hashes every delivered part; original pre-correction/pre-generation exports remain archived.

The scoped package streams 20 database rows at a time and uses a disk-backed conservative identity index; a 22,413-company monolithic workbook or operational dashboard was not load-tested. Current package guards remain 2 GiB total, 20 MiB/workbook and one million identity comparisons; the operational dashboard has explicit contact/address/message/event caps. The small real result validates this execution path, not nationwide memory scalability.

## Remaining acceptance limits

- The 22,413 distinct-investigation target and stages B/C/D were not completed within the authorised wall budget. The controller did not mark Stage A formally accepted because the distributed continuation round and quality gate had not finished at cutoff.
- Results are capped, ordered and geographically stratified observations, not complete or statistically representative coverage of German businesses. Overture is place-oriented; missing websites, outdated map identities and duplicate offices persist. OSM is locally available only in imported footprints and has narrower taxonomy support.
- Published names, roles and emails reflect retained source dates. Source-publication accuracy is not registry, employment, ownership, shareholding or deliverability verification.
- Generated suggestions remain unverified; no real delivery or bounce handling was exercised. Legacy live bounce verification remains unverified.
- Dependency findings remain documented; no vulnerability-free claim or dependency upgrade was made. See the release acceptance report and retained security audit.
- A matched Dropcontact cohort and sustained larger-scale performance run are still required before claiming paid-provider replacement or national-volume acceptance.

## Actual delivery and reproducibility

The checked output directory is `outputs/national-benchmark-20261120/`; its ZIP is `outputs/national-benchmark-20261120.zip`. Contents:

- `NATIONAL_SUMMARY.json`: original live A–E plus final corrected F–N, explicit scopes and `national_target_met=false`.
- `WORKBOOK_INDEX.csv`: all 43 actual XLSX partitions by state/municipality/run/export ID, qualified row counts, bytes and SHA-256.
- `manifest.json`: original read-only package's file/source/identity/index metrics; its replay-network fields are zero and must not replace original live attempt counts.
- `DELIVERY_MANIFEST.json`: final full delivery inventory/hashes. “Complete delivery” means every selected-run artifact was delivered, not the national investigation target was completed.
- `companies.jsonl/.csv`, `decision-makers.jsonl/.csv`, `candidates.jsonl`, `runs.jsonl`, `review-conflicts.jsonl`, `identity-index.sqlite`: complete selected-cohort records, including unknown/non-decision/review facts and stable IDs.
- `comparison-companies.csv` and `comparison-people.csv`: bounded future authorised matched-provider inputs; comparison remains pending.
- `analysis/`: exact reason/completeness JSON, municipality/state results and overlapping profile comparison CSVs.
- `original-live/`: immutable original v6 Run/Candidate/Snapshot JSONL; not additive to corrected records.
- `audit/` and `reports/`: source plans/proofs, correction mappings, manual findings, test/security/resource/export proofs and both reports. Original raw page archives remain separately under `data/national-benchmark-20261120/source-captures/` with their original hash index; the private database backup, environment files and auth sessions are not distributed.

Final current-scope API reconciliation matched **all 75 company/person pairs and all individual email values exactly**: 75 own decision-makers, 20 published, zero generated and 55 missing. The global dashboard instead has 232 operational contacts, including historical/review data outside this cohort and one historical suggestion; these are not national-cohort completeness. Both corrected general-mailbox contacts expose no current individual email while retaining general addresses and executive roles. All eight historical testimonial contacts have no authority/priority; current normal workbook contact sheets omit them and Sources preserves all 16 employer/testimonial scope proofs. Their historical contact-detail reason remains generic instead of displaying full other-employer context, a usability limitation.

The checked preview run returned seven qualified preview rows and seven full results (within the unchanged ten-result limit); its real authenticated XLSX matched their IDs and recorded hash. Large-run preview behavior is additionally covered by browser fixtures. Existing workbook bytes remain immutable. Package/export/ZIP verification is separate from source factual accuracy.

To inspect or reproduce without live crawling, use the retained `precision-v9-map.json`, frozen original source files and existing read-only comparator/package verification scripts. Do not clear the expired STOP or reset its elapsed-time budget. Further live research or reconnecting outreach requires a new explicit instruction.
