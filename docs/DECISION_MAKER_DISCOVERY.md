# Decision-maker discovery and individual email validation

Date: 20 November 2026. CompanyScout, local self-hosted installation.

## Acceptance and scope

Expanded P1/P2/P3 extraction, profile-aware ranking, Contacts/Emails filters and styled XLSX export are implemented and tested. The fixed 60-company audit contains 76 identified decision-makers, of whom 73 are eligible under the selected business profiles. Seven relevant people have published individual business emails; five have separately labelled unverified suggestions; 61 have neither. These results improve recognition of retained evidence, not complete company, management or mailbox coverage.

**Zero new public website requests, zero new discovery runs and zero real emails** occurred in this task. Enrichment replayed saved material through production extraction. Original research, operational contacts, counters, suppression, exports and physical caches were preserved. The updated application is running at **http://localhost:3100**. Microsoft remains disconnected, sender paused, emergency stop enabled and all delivery/access flags false.

The real application/export acceptance used an isolated database with the same selected company identities and frozen facts. It did not synchronize the 101 audit people into live Contacts or rewrite historical snapshots. Existing operational contacts retain their records; supported new extraction is available to future ordinary permitted processing, with historical evidence intact.

## Reproducible selection and source layers

Exactly the previous executive-contact audit's 60 distinct company IDs were reused: 20 Berlin, 20 Hannover and 20 Hamburg. No replacements were based on roles, emails or extraction success. Original run/snapshot IDs and filters are in [selection.json](../data/decision-maker-discovery-20261120/selection.json), [EXECUTIVE_CONTACT_QUALITY.md](EXECUTIVE_CONTACT_QUALITY.md) and the completeness CSV. Original per-company profiles were retained, rather than assigning profiles to suit extracted people.

The prospective [protocol.json](../data/decision-maker-discovery-20261120/protocol.json) fixed the sample, offline experiment and preservation rules before expanded results. Logical selection SHA-256: `1aee4c8ec3b4fd409d5734d32c85746fce658ca1cb771ee8ded050c0f27d8713`. Selection-file SHA-256: `920aa0f05b1351c75f784d729ebb783cdc07213266a8a52684ca87c9cd21288d`. Original frozen-data SHA-256: `207f83c9819a369a7dcf104c22a209ee5b06a76574e39d18340d8fb37ed6ffd0`.

Three stages are kept separate:

1. **Old accepted reader:** previous `.5` projection with 73 named records. Its executive-only metric is reported separately below. Applying the expanded definition to already-known people is retrospective; the old application did not expose P1/P2/P3 metadata.
2. **Identical primary evidence:** the same 12 saved company crawls / 62 HTML pages and 48 retained structured snapshots used by the previous audit. No pages were fetched. The new reader returns 100 named records and 72 relevant people.
3. **Additional retained originals:** a read-only inventory of all 60 companies found 11 other unique original capture sets associated with 12 records. They were copied byte-for-byte from older local source folders, not downloaded. Replay used each original candidate, profiles, geography and legal forms. Nine selected legal identities linked conservatively; three failed identity continuity and remain review. People from different identities were not assigned to them.

Final composition: 12 primary HTML replays, nine extra-original replays, three extra identity-review records and 36 structured-evidence records = all 60. There are 23 unique original capture sets across both HTML layers. Additional material includes older October/November source dates; processing does not make it current. [retained-source-composition.json](../data/decision-maker-discovery-20261120/retained-source-composition.json) and [additional-retained-assessments.json](../data/decision-maker-discovery-20261120/additional-retained-assessments.json) retain decisions.

Source-first role facts for the same 15-company manual subset were locked before expanded outputs: [manual-role-source-facts.json](../data/decision-maker-discovery-20261120/manual-role-source-facts.json), SHA-256 `a8c9a5044326941594d1936c6bf6b00aaec6a1e8db613ce45d43bba598496d25`. Prior source-fact locks were unchanged. Annotations evaluated results; they were never injected as extraction.


### Original selection and filters

The eligible population was 65 Berlin, 86 Hannover and 29 Hamburg companies. Eligibility used the latest qualified snapshot per company/city from completed or completed-with-warnings exact-single-municipality Overture/OSM/Both runs, excluding suppressed companies, CSV/direct ingestion and interrupted runs. No email, role-completeness or source-access filter was used. SHA-256 order used `CompanyScout executive quality 2026-11-20 v1|{city}|{company_id}`; cross-city duplicates were skipped in fixed Berlin/Hannover/Hamburg order. The manual subset used the separate `CompanyScout executive manual audit v1|{city}|{company_id}` hash, first five per city inside the frozen 60. The original freeze was 20 November 2026 at 11:00:36 UTC; this task reused it unchanged.

All selected source runs used municipality mode and the existing allowlist: GmbH, UG (haftungsbeschränkt), AG, OHG, KG, GmbH & Co. KG and e.K. The municipality IDs are Berlin `110000000000`, Hannover `032410001001` and Hamburg `020000000000`. Marketing consulting's retained taxonomy was `b2b_marketing_consultant`; Marketing agencies & services and its historical validation equivalent included `marketing_agency`, `advertising_agency`, `internet_marketing_service` and `b2b_marketing_consultant`. Historical Process automation used `automation_service` and `it_consultant`. These filters were not changed for this audit.

| City | Source run ID | Selected | Sources | Original profiles |
|---|---|---|---|---|
| Berlin | `16df207a-5350-424e-a4d3-2dfc2ed53896` | 13 | both | IT consulting |
| Berlin | `dd7e3ea0-f1b5-48f6-814d-d03110505f80` | 6 | both | IT consulting |
| Berlin | `e375d782-3397-401b-a7ca-d355460b300e` | 1 | both | IT consulting |
| Hannover | `2935c30b-ea2d-4ae0-8e49-2fd5802d5657` | 2 | overture | IT consulting, Marketing consulting |
| Hannover | `5ff97d69-b295-4399-9a89-89dc0d448b7a` | 2 | both | Marketing agencies & services |
| Hannover | `93c101c5-a347-454b-8315-375bb4e1a90b` | 13 | both | Marketing agencies & services |
| Hannover | `b96ee598-87dc-41ed-915a-45142faa94e7` | 1 | overture | Validation · Marketing agencies, Validation · Process automation |
| Hannover | `bc07f1a2-d40d-4854-8884-52cdcf8b87d5` | 2 | both | Marketing agencies & services |
| Hamburg | `eb1b2a39-3752-4db6-9000-a097cf5d5877` | 1 | both | IT consulting |
| Hamburg | `edc4846c-96f1-4081-92fa-2b890d2c144e` | 19 | both | IT consulting |

## Role model and configurable ranking

Actual published `title`/`titles`, URLs and dates remain distinct from derived `normalized_role`, `normalized_roles`, `role_assignments`, `role_category`, `priority` and `business_profile_relevance`. Multiple people and genuine roles per person are supported. Eligibility recomputes dated target-company proof; a cached boolean cannot authorize a person.

| Tier | Meaning | Examples |
|---|---|---|
| P1 | Executive leadership or explicit proprietor | Geschäftsführer/in, Managing Director/Partner, Vorstand, CEO/CTO/CIO/CFO/COO/CMO/CSO, explicit Owner/Inhaber |
| P2 | Published departmental leadership | German/English heads and directors of marketing, sales, IT, engineering, production, operations, digital transformation, consulting, business development |
| P3 | Published relevant management or professional function | Business Development/IT/Marketing/Sales/Engineering/Project Manager; explicit consulting, development, support, training and creative functions mapped to the profile |

P3 does not assert managerial power: `ArtDirection`, `Support & Vertrieb` and `Consulting` retain those literal functions. Tier and profile fit are separate. Assistants do not inherit executives' offices. Product/Service/Process/System Owner is not company ownership. Bare Partner/Founder does not establish Managing Partner, controlling ownership or a share percentage. Procuration/representative roles remain separate from executive offices.

Versioned defaults in [decision_roles.py](../services/backend/app/decision_roles.py) use existing taxonomies:

| Family | Taxonomy examples | Strong relevance weights |
|---|---|---|
| Marketing | `b2b_marketing_consultant`, `marketing_agency`, `advertising_agency`, `internet_marketing_service` | CMO / Head of Marketing 100; creative leadership 97; Head of Sales 90; marketing manager 85 |
| IT/software/automation | `it_consultant`, `automation_service` | CTO / CIO / Head of IT 100; digital transformation leadership 96; engineering/technical leadership 94 |
| Management consulting | `business_consulting` | Managing Partner 100; Managing Director / Head of Consulting 95; business development director 90 |
| Industrial/engineering | `manufacturing_and_industrial_consultant` | Engineering director 100; production leadership 98; operations leadership 96 |

Proved P1 remains globally eligible without a functional match (`global`, score 50). Functional matches are `high` at 85–100 or `relevant` below 85. A recognized P3 may remain `not_relevant` to selected mappings or `unknown` when specialization/evidence is insufficient. Project-role relevance requires published domain specialization; company membership alone does not establish it. Scores do not qualify companies, establish authority, verify mailboxes or grant contact permission.

The existing profile API accepts optional `decision_role_weights` in profile JSON, mapping stable role IDs to integer weights 0–100, for example:

```json
{
  "decision_role_weights": {
    "head_of_marketing": 100,
    "business_development_manager": 85,
    "marketing_specialist": 70
  }
}
```

This is additive configuration on the existing profile API, not a new editor/provider. Omission preserves custom weights; explicit null resets overrides to defaults. Zero removes that functional match, while global P1 eligibility remains. Unknown IDs, booleans, floats and out-of-range values are rejected. Malformed historic configuration fails closed to unknown relevance. Existing profile rows were not rewritten. Ranking version: `2026-11-20.1`.

## Before and after

The previous executive audit reported 26 companies with executives, 46 upper-management people, four published executive emails, two generated suggestions and 40 executives with neither. That narrower scope is not directly interchangeable with the expanded definition.

The comparable table retrospectively applies the new role definition to old known people, then separates identical-source recognition from additional retained originals:

| Measure | Old known people, new definition | New reader, same primary evidence | Final all retained layers |
|---|---:|---:|---:|
| Companies | 60 | 60 | 60 |
| All named records | 73 | 100 | 101 |
| Companies with relevant people | 26 | 28 | 27 |
| Identified P1 / P2 / P3 | 44 / 2 / 1 | 44 / 2 / 29 | 45 / 2 / 29 |
| Relevant P1 / P2 / P3 | 44 / 2 / 1 | 44 / 2 / 26 | 45 / 2 / 26 |
| Relevant people | 47 | 72 | 73 |
| Published individual emails, relevant people | 5 | 7 | 7 |
| Generated unverified suggestions, relevant people | 2 | 4 | 5 |
| Relevant people with neither | 40 | 61 | 61 |
| Companies with generic email values | 53 | 53 | 51 |

There are 31 newly returned person records: **29 recognized on identical saved pages** and two from additional older originals. Three malformed or identity-unsafe previous records are no longer returned in this canonical audit, giving net +28 (73 → 101): a flattened two-person klartxt name, a delphi legal-heading suffix and an SBT person withheld after identity continuity failed. Original live records were not deleted. Two new publication claims are literal RA-MICRO addresses; patterns are never counted as publication.

Relevant-company coverage is **27/60 (45%)**. Among 73 relevant people: publication **7/73 (9.59%)**, suggestion **5/73 (6.85%)**, neither **61/73 (83.56%)**. **66/73 (90.41%) lack a published personal email**; suggestions do not reduce missing-publication rates. Zero unresolved email candidates in this subset does not mean zero role/company uncertainty. General inbox availability is separate: 51/60 company records (85%), 59 distinct general values.

| City | Companies | Relevant companies | Named | Identified P1/P2/P3 | Relevant P1/P2/P3 | Published | Suggested | Neither | General-email companies |
|---|---:|---:|---:|---|---|---:|---:|---:|---:|
| Berlin | 20 | 7 | 22 | 9 / 1 / 3 | 9 / 1 / 3 | 4 | 2 | 7 | 17 |
| Hannover | 20 | 10 | 31 | 12 / 0 / 10 | 12 / 0 / 10 | 0 | 0 | 22 | 19 |
| Hamburg | 20 | 10 | 48 | 24 / 1 / 16 | 24 / 1 / 13 | 3 | 3 | 32 | 15 |
| Total | 60 | 27 | 101 | 45 / 2 / 29 | 45 / 2 / 26 | 7 | 5 | 61 | 51 |

Three additional recognized P3 people remain visible outside relevance: two marketing functions outside the selected IT mapping and one project function with unknown specialization. No missing-contact companies were discarded.

Final production qualification replay is **55 qualified / five needs_review / zero excluded**, not certification that all 60 historical qualified snapshots remain correct. Two existing identity/attribution cases and three extra identity-continuity failures remain review. Extra failures involve historical Gothaer/TK-Konzept operator facts, Bechtle AG versus branch/legal-entity scope, and `00 sbt solutions GmbH` versus published `sbt solutions GmbH`. Different identities are not silently merged. Qualified-company and relevant-person counts use different denominators.

### Five review records

| Selected record | Exact remaining problem |
|---|---|
| RA-MICRO Berlin Brandenburg GmbH | Conflicting company identity evidence requires review. |
| Gothaer Allgemeine Versicherung AG | The retained evidence does not establish the relationship between the discovered trading name and the published legal entity. Third-party references are not company identity evidence.; Candidate-to-website identity is insufficiently corroborated.; Allowed legal form not explicitly established from company legal identity.; Conflicting company identity evidence requires review. |
| Alice&Bob.Company GmbH | Conflicting company identity evidence requires review. |
| 00 sbt solutions GmbH | Conflicting company identity evidence requires review. |
| Bechtle AG | A group website legal notice does not establish the local branch/subsidiary legal entity; attribution requires specific company evidence.; Candidate-to-website identity is insufficiently corroborated.; Allowed legal form not explicitly established from company legal identity.; Conflicting company identity evidence requires review. |

RA-MICRO retains both email variants and a shared/provider hotline conflict. Alice&Bob has eight occurrences of the same malformed `+40` link target against visible `+49`; these are not eight independent companies. The remaining three are identity-link failures, not crawl failures.

## Generic fixes

- Expanded German/English role vocabulary and profile mappings; exact positions remain separate from normalized labels. Improved bounded person-card/CMS-span handling, separators, names and name particles support multiple genuine people.
- Extended existing bounded same-site link prioritization for departments, sales, marketing, business development, biographies, PDFs and vCards. Robots, per-host, byte, timeout and request limits remain. This offline audit is not a live event/press/PDF coverage benchmark.
- Fixed fake people from service headings, artwork/art-direction composites, postal addresses and commercial-register headings. Assistant reporting lines do not imply executive/owner offices. Same-office parenthetical representation is deduplicated only for the same person/source/date; distinct offices remain.
- Tightened target-company/person proof. Legal-notice people bridge to a first-party published contact only through the same full name, own legal role and company host. Foreign group/client staff and foreign proof identifiers cannot establish target-company employment. This generic continuity fix retains three separately corroborated Eraneos publications.
- Kept actual role/email URLs and source dates distinct. Processing has its own timestamp; undated evidence cannot acquire invented collection dates from company metadata. Human role review cannot silently replace actual title or person/company scope.
- Added observed `first_initial_last` pattern without a separator. Three literal named RA-MICRO examples support two proposals, still unverified and sending-ineligible. Pattern targets now require proved relevant P1/P2/P3. General inboxes/domain checks alone cannot generate personal suggestions.
- Extraction/contact/export version is `2026-11-20.6`, crawler `2026-11-20.2`, pattern `2026-11-20.2`. Cache freshness considers extractor/crawler versions so old role-limited facts are not treated as fresh extraction. Physical caches and frozen snapshots remain intact.

## Manual accuracy and missing data

The same 15-company subset (five/city, previous hash selection) was reviewed source-first. [manual-role-accuracy-final.md](../data/decision-maker-discovery-20261120/manual-role-accuracy-final.md) and JSON retain names, proofs, title variants and omissions. Final expanded-input SHA-256: `5dad070960e7b15eb9a5ec89259521bb102aaa1ff07e4a97ca875f1b6ec78528`.

| Measure | Observed result |
|---|---|
| Supported returned names, same 15 | 49 versus 20 previous |
| Supported names, 12 complete originals | 48 versus 19 previous |
| Newly recognized names on those originals | 29 |
| Supported relevant role claims, 15 | 42/42: 14 P1, two P2, 26 P3 |
| Bounded relevant-role recall, 12 complete originals | 41/42 (97.62%): 13 P1, two P2, 26 P3 |
| Personal-email associations checked | 4/4 correct literal publications, URLs and dates |
| Wrong returned role/seniority/email association in reviewed subset | Zero after fixes; earlier diagnostic defects fixed before final replay |

The four checked associations are Philipp Reitberger (REB) and Nicole Behrends, Jennifer Wolff and Philipp Glasing (RA-MICRO). Robert Weiss and Susann Scholz have suggestions, not published mailboxes; each has three checked pattern examples. Three Eraneos publications outside the subset have separate prior original-source corroboration and do not enlarge the manual denominator. The 29 identical-page new names are manually supported; two extra-original names do not enlarge that denominator.

One complete-original target remains a relevance gap: Dr. Tobias Schulte's `Projektmanagement` is P3, but personal evidence lacks IT specialization, so relevance is unknown, not asserted irrelevant. Six retained-only omissions remain: MINDEIGHT's Matthias Seidl and Michael Bennemann, plus four Bechtle AG board members. Partial excerpts and AG/group evidence do not prove the selected branch/legal identity. Clipped emails are not completed. Standalone owner Ulrich v. Lützau and adconcept's published director are recovered without invented personal mailboxes.

Main missing-email causes are absence of named publication, incomplete historical captures, nearby generic inboxes, group/legal-identity uncertainty, sparse card structure, unproven specialization and insufficient consistent named examples. Further permitted research might help; none was run. Accurate person extraction does not recertify historical legal/business/geographic qualification.

This is a small, clustered **in-sample diagnostic**, not a held-out benchmark: source facts informed fixes. No complete-Germany accuracy, registry verification, current-office validity, mailbox deliverability, decision authority or marketing permission is claimed. No Handelsregister or LinkedIn harvesting occurred.

### Published and generated email evidence

| Person | Company | Published position | Tier | Published email evidence / actual source date |
|---|---|---|---|---|
| Claudia Schulze | Eraneos Analytics GmbH | MANAGING DIRECTORS | P1 | https://www.eraneos.com/contact/ / 2026-11-01T21:25:53.769800+00:00 |
| Bodo Forstmann | Eraneos Germany GmbH | MANAGING DIRECTORS | P1 | https://www.eraneos.com/contact/ / 2026-11-01T21:25:53.769800+00:00 |
| Daniel Dede | Eraneos Germany GmbH | MANAGING DIRECTORS | P1 | https://www.eraneos.com/contact/ / 2026-11-01T21:25:53.769800+00:00 |
| Jennifer Wolff | RA-MICRO Berlin-Brandenburg GmbH | Support & Vertrieb | P3 | https://ra-micro.berlin/team/ / 2026-11-20T11:13:57.315699+00:00 |
| Philipp Glasing | RA-MICRO Berlin-Brandenburg GmbH | DictaNet & Dragon · Seminare | P3 | https://ra-micro.berlin/team/ / 2026-11-20T11:13:57.315699+00:00 |
| Nicole Behrends | RA-MICRO Berlin-Brandenburg GmbH | Prokuristin · Vertrieb | P3 | https://ra-micro.berlin/team/ / 2026-11-20T11:13:57.315699+00:00 |
| Philipp Reitberger | REB Reitberger EDV-Beratung GmbH | Vertreten durch (Geschäftsführer) | P1 | https://www.reb-berlin.de/ / 2026-11-20T11:14:02.710824+00:00 |

Eraneos role evidence is its separate legal notice, collected 1 November 2026 at 21:25:53.635181 UTC; contact publication was collected at 21:25:53.769800 UTC. These are source dates, not fresh verification. Nicole Behrends remains Prokuristin with published Vertrieb, not invented executive ownership; her eligible role is P3 sales. All seven literal email values and their separate proof records are in the workbook/JSON.

| Person | Company | Observed pattern | Distinct named examples | Evidence level |
|---|---|---|---|---|
| Dr. Johannes Wagner | Eraneos Analytics GmbH | first.last | 1 | low_evidence |
| Michael Martin | Eraneos Germany GmbH | first.last | 2 | consistent_examples |
| Ralph Erhard | Eraneos Germany GmbH | first.last | 2 | consistent_examples |
| Robert Weiss | RA-MICRO Berlin-Brandenburg GmbH | first_initial_last | 3 | consistent_examples |
| Susann Scholz | RA-MICRO Berlin-Brandenburg GmbH | first_initial_last | 3 | consistent_examples |

Johannes Wagner has only one observed named example and is explicitly **low_evidence**. The other patterns have two or three distinct named people. The six equivalent normalization variants are not six independent examples. All five proposals are generated_unverified, review required, Generate=true, with no target email-publication URL and sending_eligible=false. Their observed examples and dates remain in Sources, including review-company rows. The two newly returned older-original people are Martin Schössler and Michael Martin, each published as MANAGING DIRECTORS in the 1 November Eraneos Germany legal notice; they are not new crawls.

## Interface and dashboard scopes

The compact table displays actual position, normalized role, P1/P2/P3, profile relevance, personal email, tri-state Generate and evidence. Emails defaults to **published individual emails**. Generated, missing and all contacts remain available. Leadership, department, relevant manager/specialist, all-decision-maker and relevance filters plus priority/relevance sorts are implemented. Existing 56px controls and 390px mobile layout were browser-tested.

API: `role_scope=all|decision_makers|executive_leadership|department_leadership|relevant_manager`; `relevance=all|matched|high|relevant|global|not_relevant|unknown`. `matched` is high/relevant functional fit; global leaders remain separately selectable. Relevance sorting can place a strong P3 match before global P1; Priority sort is available. Neither is proof of authority.

P1/P2/P3 totals cover all proved roles (76); relevant-company/person/email metrics use the eligible subset (73). Actual isolated dashboard: 60 research companies, 45 companies with recorded people, 101 contacts, 27 relevant companies, 76 identified and 73 relevant people. Legacy executive-company count stays 26.

Emails counts: published seven / generated five / missing 89 / all 101. Relevant-only missing is 61. The existing recorded-contact-company missing metric is 41/45, not 41/60; 56/60 research companies lack a published personal email. Every sending eligibility returned false. The ten-result research preview remains.

## Actual application and XLSX

[decision-maker-application-workflow.py](../scripts/decision-maker-application-workflow.py) exercised actual Nuxt/API login/CSRF, isolated contact sync, real pattern endpoints, RQ exporter and authenticated download. Original company IDs/identity keys were retained. Isolated audit run: `e6105c04-a523-4aa9-bdec-96f74dea8156`. No manual cell/extraction backfilling repaired results.

Actual [CompanyScout-Decision-Maker-Audit-60.xlsx](../outputs/decision-maker-discovery-20261120/CompanyScout-Decision-Maker-Audit-60.xlsx): 404,343 bytes, SHA-256 `e6a71a45f10685085b797d6e5a08382e769f717f46fcc2fda335a33804d14a20`. [Completeness CSV](../outputs/decision-maker-discovery-20261120/company-decision-completeness.csv) and [manifest](../outputs/decision-maker-discovery-20261120/manifest.json) accompany it. The workbook was downloaded before stopping the isolated stack; its transient API URL is not advertised as a live production download.

All 13 sheets/styles remain. `Unternehmen`/`Companies` have **55 qualified companies only**. `Kontakte` has 95 qualified-company people: **Generate=false four / true three / empty 88**. Legacy `Contacts` has all 101 people, including review: **false seven / true five / empty 89**, plus existing non-person contact rows. Six review-company people explain the difference, including RA-MICRO's publications/proposals. Review evidence was not discarded to improve percentages.

E-Mail is immediately followed by Generate (E/F). Role/category/priority/relevance/score/profiles/reasons/flags/version complement actual position, attribution, URLs/dates, counters, Do not contact and Reason. Generic contacts stay separate; unknowns stay empty. Both Sources sheets retain full named-pattern examples/dates, including review rows, and distinguish derived classifications from publication. Human review does not overwrite published position or date.

New read-only [verify-decision-maker-export.py](../scripts/verify-decision-maker-export.py): **7,921 checks passed**, zero failures, covering frozen identities/outcomes, scope, metadata, dates/provenance, patterns, dashboard/filters, Generate, counters/suppression. The previous executive verifier is unchanged. [Parity results](../data/decision-maker-discovery-20261120/decision-export-parity.json) retain assertions.

Native Excel opened the real workbook read-only, macros disabled and external-link updates disabled. All 13 sheets opened; filter/freeze/style/Generate were checked; Contacts/role metadata/Companies were rendered and visually inspected. Zero opening/render errors, identical source SHA before/after. [Native QA](../data/decision-maker-discovery-20261120/native-qa/native-excel-qa.json) and PNGs retained. Isolated sample counters of zero do not replace the live authorized test contact's three sends/unsubscribe.

## Tests actually executed

| Validation | Actual outcome | Evidence |
|---|---|---|
| Full backend + DB integration: `RUN_INTEGRATION=1 python -m pytest -q -p no:cacheprovider --durations=8` | **652 passed**, no failures/skips, 70.64s; existing Starlette/httpx warning | `backend-full.log`, `backend-result.json`, `run-backend.ps1` |
| Offline audit helpers | **31 passed**, 1.17s | `helper-tests.log` |
| Core extraction/roles/PolePosition | **273 passed, one integration skipped**, 7.14s | `core-focused.log` |
| Export focus | **57 passed**, 3.76s | `export-focused.log` |
| Dashboard/API focus | **70 passed, 22 integration skipped**, 3.49s | `dashboard-focused.log` |
| Suggestion/role-scope focus | **60 passed, one integration skipped**, 2.49s | `suggestion-focused.log` |
| Nuxt `nuxt typecheck` / `nuxt build` (project scripts) | **Both passed**, build 15.7s | `frontend-typecheck.log`, `frontend-build.log`, `frontend-result.json` |
| Cold Playwright browser suite | **12 passed**, 1.6 minutes | `browser-final/browser.log`, results/safety/hash files/screenshots |
| Isolated API/RQ export/download | **Passed**, actual HTTP 200 XLSX, zero accepted messages | `application-observed.json`, `application-workflow.log` |
| XLSX/dashboard consistency | **7,921 passed**, zero failures | `decision-export-parity.json/.log` |
| Native read-only Excel QA | **Passed**, 13 sheets, unchanged bytes, zero errors | `native-qa/` |

Paths in this table are relative to [data/decision-maker-discovery-20261120](../data/decision-maker-discovery-20261120/). Focused counts overlap the full suite; do not add them. Focused integration skips were covered by the final integration-enabled full run.

Initial backend result was 650 passes/one failure: duplicate parenthetical representation in an existing PolePosition assertion. Code was fixed without weakening it; the original `backend-before-parenthetical-dedup.log` remains. Initial browser run was 11 passes/one test-code ReferenceError from misplaced `const anna`; placement was corrected for the final clean 12-test run. KG general-partner uncertainty remained asserted.

Regressions cover German/English titles, all tiers, multiple titles/people, assistants/functional-owner negatives, profile weights, generic proximity, foreign identities/emails, dated proofs, parenthetical offices, card boundaries, pattern collisions and export/dashboard parity. Browser/API tests use hard provider traps, no mail secrets and isolated DBs; simulated historical sends remain distinct from actual history.

## Live safety, preservation and deployment

No delivery enabled, mailbox connected or real send attempted. Before deployment there were zero queued/started/scheduled jobs, no active run and no executable outbox. Only tested API, worker and web were replaced; DB/Valkey were not restarted, migrated, reseeded or reset. Isolated stacks stopped with volumes preserved. No pruning/volume deletion.

[preservation-after.json](../data/decision-maker-discovery-20261120/preservation-after.json) verifies all 17 original table hashes: 40 users, 64 runs, 13,680 candidates, 2,326 companies, 8,610 snapshots, 73 export records, 17 operational contacts, six addresses, three messages, 30 events, one sender/campaign, eight profiles, 10,955 areas and unchanged empty blacklist/global-suppression/manual-register tables. All 54 previous XLSX hashes and 18-file cache size/mtime manifests are unchanged.

Authorized Gmail test contact remains **sent_count=3**, Do not contact/unsubscribed, with its existing stop timestamp and matching reply event. No account, setting, blacklist, suppression or counter was reset. Sender paused, emergency stop true; prospect/outbound/automatic/mailbox-access flags false; no active mailbox secrets. Settings for future explicit setup remain. Microsoft-side consent/previously issued token validity is not claimed revoked. This work authorizes no reconnection.

Live probe confirmed login HTTP 200, backend health OK, 64 runs, 17 contacts, extraction/contact/export `.6`, send history still three; temporary session removed. [deployment-verification-final.json](../data/decision-maker-discovery-20261120/deployment-verification-final.json) confirms **36/36 API and 36/36 worker source hashes** match final code, **all three local configuration hashes unchanged**, API/DB/Valkey healthy, web/worker running, login/frontend-proxied health HTTP 200 and zero error markers in inspected recent API/worker logs. Tested frontend image SHA-256: `6f1760ea8b388998519acc1ae1e77bb7e1a91ad9d5eef77964f044717b4b60a1`.

## Limitations and decision

Requested role expansion and evidence-bound interface/export acceptance **pass**. Publication coverage remains low: 90.41% of relevant people have no published individual email. Two unmatched marketing functions, one uncertain project specialization, six retained-only omitted people and five company/source review cases remain explicit. Historical snapshots are not automatically rewritten or recertified.

Source age, partial pages and group identities require cautious human review or future permitted fresh evidence. Pattern proposals are not verified mailboxes. Profile overrides use the existing API; no extra editor was added. A nonblocking research-detail reason can still display its raw underscore code, and long wrapped evidence can create tall rows. These do not change classification or locks.

The workbook is suitable for internal evidence review within these limits, not permission to contact. CompanyScout remains free/self-hosted; **all real delivery remains disabled**.

## Per-company results

Every selected company is retained below. P1/P2/P3 count identified roles; Relevant is the eligible subset. Published/Suggested/Neither use that subset. Actual people/positions/relevance/sources/dates are in [expanded-contacts-with-metrics.json](../data/decision-maker-discovery-20261120/expanded-contacts-with-metrics.json) and the real workbook. The [CSV](../outputs/decision-maker-discovery-20261120/company-decision-completeness.csv) retains original company/run/snapshot IDs and source mode.

| City | Selected company | Status | P1/P2/P3 | Relevant | Published | Suggested | Neither | General email |
|---|---|---|---|---|---|---|---|---|
| Berlin | RA-MICRO Berlin Brandenburg GmbH | needs_review | 1/1/3 | 5 | 3 | 2 | 0 | yes |
| Berlin | ITfinity GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | no |
| Berlin | ITEBV GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Berlin | ICT Berlin GmbH | qualified | 2/0/0 | 2 | 0 | 0 | 2 | yes |
| Berlin | Gothaer Allgemeine Versicherung AG | needs_review | 0/0/0 | 0 | 0 | 0 | 0 | no |
| Berlin | GOHA Systems GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Berlin | Loyal Team GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | no |
| Berlin | REB Reitberger EDV-Beratung GmbH | qualified | 1/0/0 | 1 | 1 | 0 | 0 | yes |
| Berlin | Dietrich Datentechnik e.K. | qualified | 1/0/0 | 1 | 0 | 0 | 1 | yes |
| Berlin | vluit e.K. | qualified | 1/0/0 | 1 | 0 | 0 | 1 | yes |
| Berlin | ONE Business & Technology GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Berlin | AlphaInsights GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Berlin | AMC World Technologies GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Berlin | Alice&Bob.Company GmbH | needs_review | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Berlin | Leicht Digital GmbH | qualified | 2/0/0 | 2 | 0 | 0 | 2 | yes |
| Berlin | Uckert Technology Service GmbH | qualified | 1/0/0 | 1 | 0 | 0 | 1 | yes |
| Berlin | MINDEIGHT GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Berlin | senByte UG (haftungsbeschränkt) | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Berlin | BLISSE Systemhaus GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Berlin | TECHWARE UG (haftungsbeschränkt) | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Hannover | WebExperten Online-Marketing GmbH | qualified | 1/0/0 | 1 | 0 | 0 | 1 | yes |
| Hannover | creo-media GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Hannover | Team ATW Werbeagentur GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Hannover | HUisHU. Digitale Kreativagentur GmbH | qualified | 2/0/0 | 2 | 0 | 0 | 2 | yes |
| Hannover | Metrik GmbH | qualified | 1/0/0 | 1 | 0 | 0 | 1 | yes |
| Hannover | tecmax GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Hannover | Bluhm Webservices GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Hannover | The Lucky Bunch Media Lab GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Hannover | Content-Erfolg GmbH | qualified | 1/0/0 | 1 | 0 | 0 | 1 | yes |
| Hannover | styles.werbeteam GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Hannover | mark_ad GmbH | qualified | 1/0/10 | 11 | 0 | 0 | 11 | yes |
| Hannover | Adstronauts GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Hannover | Rock-u-online GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Hannover | creanovo – motion & media design GmbH | qualified | 1/0/0 | 1 | 0 | 0 | 1 | yes |
| Hannover | sensdesign GmbH | qualified | 1/0/0 | 1 | 0 | 0 | 1 | yes |
| Hannover | klartxt GmbH | qualified | 2/0/0 | 2 | 0 | 0 | 2 | yes |
| Hannover | Concept Art GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Hannover | adconcept werbung & kommunikation gmbh | qualified | 1/0/0 | 1 | 0 | 0 | 1 | yes |
| Hannover | Primiere Agentur für Kommunikation GmbH | qualified | 1/0/0 | 1 | 0 | 0 | 1 | no |
| Hannover | testimonials.de GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Hamburg | HiBit Computer GmbH | qualified | 1/0/0 | 1 | 0 | 0 | 1 | no |
| Hamburg | netzkonzept Radke & Wunsch GmbH & Co.KG | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Hamburg | Kompaneers GmbH | qualified | 2/0/0 | 2 | 0 | 0 | 2 | yes |
| Hamburg | valantic GmbH | qualified | 3/0/0 | 3 | 0 | 0 | 3 | yes |
| Hamburg | netReLetion IT sales and integration GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | no |
| Hamburg | delphi Business Information Consultants GmbH | qualified | 1/0/0 | 1 | 0 | 0 | 1 | yes |
| Hamburg | 00 sbt solutions GmbH | needs_review | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Hamburg | AB IN DIE CLOUD GmbH | qualified | 2/0/8 | 9 | 0 | 0 | 9 | yes |
| Hamburg | IT-Nunweiler GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Hamburg | XAAS GmbH & Co. KG | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Hamburg | Mittermeier & Ungelenk GmbH | qualified | 2/0/0 | 2 | 0 | 0 | 2 | yes |
| Hamburg | Inveos GmbH | qualified | 3/0/0 | 3 | 0 | 0 | 3 | yes |
| Hamburg | Con-Solutions GmbH | qualified | 1/1/8 | 8 | 0 | 0 | 8 | yes |
| Hamburg | TCO Global GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Hamburg | InnovaSys GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Hamburg | Eraneos Germany GmbH | qualified | 7/0/0 | 7 | 2 | 2 | 3 | no |
| Hamburg | pollmer siemers GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Hamburg | OESTMANN GmbH | qualified | 0/0/0 | 0 | 0 | 0 | 0 | yes |
| Hamburg | Bechtle AG | needs_review | 0/0/0 | 0 | 0 | 0 | 0 | no |
| Hamburg | Eraneos Analytics GmbH | qualified | 2/0/0 | 2 | 1 | 1 | 0 | no |
