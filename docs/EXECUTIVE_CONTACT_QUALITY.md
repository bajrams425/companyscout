# Executive-contact quality validation

Validated **20 November 2026**. Contact/extractor version **2026-11-20.5**, exporter **2026-11-20.3**.

## Outcome

The fixed sample contains **60 distinct historically qualified companies**, 20 each from Berlin, Hannover and Hamburg. Current retained evidence plus 12 bounded follow-ups yields **46 supported executives/upper managers at 26 companies**. Four executives have publicly attributed individual work emails, two have generated **unverified** suggestions, and 40 have neither. General company email is available in 53 records, separately from individual attribution.

On **identical 62 captured HTML pages**, the preserved original runtime recovered 5 of 14 independently identified upper-management roles; the final implementation recovers 14 of 14. This is a controlled, in-sample parsing result, not complete website or market coverage. The review found no wrong association among the five final published personal-email claims, including one procurator who is not counted as upper management. Low individual-email availability remains the main limitation.

**Functional acceptance: PASS. Coverage/accuracy: limited, with explicit human-review cases.** Two fresh companies correctly need review for contradictory published contacts. A separate retained-evidence check found an unsupported historical legal-entity attribution (Gothaer/TK-Konzept). Historical qualification is not a new accuracy certification. Missing historical management and owner fields remain documented below.

**No real emails were sent.** The live application remains at **http://localhost:3100**, mailbox disconnected, sender paused, emergency stop enabled, outbound/automatic/mailbox-access installation locks false and prospect sending disabled. No Microsoft authentication, consent, mailbox probing or registry harvesting was performed.

## Sample protocol recorded before completeness inspection

The protocol was written before contact fields were read and the selection frozen at `2026-11-20T11:00:36.391979Z`. Eligibility: unsuppressed companies with a qualified snapshot in a completed/completed-with-warnings Overture, OpenStreetMap or Both run, exact single municipality, municipality geography mode. CSV/direct controls and interrupted runs were excluded. All profiles and allowed legal forms in eligible runs remained eligible. No contact, manager, email, website-access or earlier accuracy result determined eligibility.

For each city/company ID, use the latest **eligible qualified** snapshot by source-run creation time, then snapshot ID. This is not necessarily the latest snapshot of any outcome. Sort by `SHA256("CompanyScout executive quality 2026-11-20 v1|" + city + "|" + company_id)`. Take 20 per city in fixed Berlin/Hannover/Hamburg order, skipping an already selected company ID. Pools contained 65/86/29 eligible companies respectively. No replacement or eligibility revision was needed. Two selected companies overlap the earlier ten-company executive sample; overlap did not influence selection.

The manual subset was fixed at five per city by `SHA256("CompanyScout executive manual audit v1|" + city + "|" + company_id)` within the selected 60. Sources were read before comparing machine claims. All 15 stayed in the subset, including excerpt-only and ambiguous cases. The 12 follow-ups were the first four per city by the frozen company hash among manual-subset cases lacking relevant retained original HTML. They were selected for **source gaps**, not email completeness, before network access; there were no replacement sites.

Reproduction material is in `data/executive-contact-quality-20261120/`:

- `selection.json`: all selected/company/snapshot/run IDs, full original filters, eligible pools, manual subset and limits. Logical selected-array SHA-256: `1aee4c8ec3b4fd409d5734d32c85746fce658ca1cb771ee8ded050c0f27d8713`. Whole-file SHA-256: `920aa0f05b1351c75f784d729ebb783cdc07213266a8a52684ca87c9cd21288d`.
- `frozen-data.json`: unchanged original snapshots; SHA-256 `207f83c9819a369a7dcf104c22a209ee5b06a76574e39d18340d8fb37ed6ffd0`. `baseline-contacts.json` preserves the original reader output.
- `manual-source-facts.json`: independent facts, exact URLs/dates/contexts and original HTML hashes, locked before machine results; SHA-256 `888800c0b4c38f69e4e7395b6917e529675b929b9f5be73b46dd64137a8929d2`.
- `followup-selection.json`, `capture-results.json`, `captures/`: prospective follow-up list, actual resource/accounting records and original captures.
- `current-cohort-contacts.json`, `company-completeness.csv`, `cohort-current-data.json`: every company's actual people, full published titles, evidence URLs/dates, individual-email classifications, generic mailboxes, conflicts and source layer. The appendix gives a compact company-by-company view.

Source runs span IT consulting, Marketing consulting, Marketing agencies & services and the two historical validation profiles. Original municipality geometries, category configurations and legal forms were retained per company during extraction; they were never replaced with a permissive union filter. The source-run table below identifies the actual searches. No new discovery provider or discovery query was introduced.

## Definitions and denominators

An executive/upper manager requires a dated target-company role proof in the executive, managing-director, managing-partner, board-member or senior-management categories. Exact published wording remains visible. Representative-only labels, standalone procuration, standalone ownership, ordinary functions and foreign-company client testimonials do not establish upper management. A managing director is not automatically an owner.

Published individual work email requires a literal complete address, named-person association, compatible legal-company evidence, source URL and collection date. A generic mailbox, same domain, a generated pattern or a source URL alone does not satisfy this. No DNS/domain test was used as mailbox verification. Generated suggestions retain the observed naming pattern and named supporting examples, but remain unverified and ineligible for sending. Unknown individual email and unsupported provenance remain empty.

For comparable before/after management counts, the same proof-based role definition is applied to both readers. The raw old reader labelled 38 people as management; two netzkonzept Radke & Wunsch people have unresolved person/company attribution and are excluded from the comparable 36. Their published labels remain visible rather than being promoted to established executive associations.

| Measure | Original retained reader, same role scope | New reader, same retained evidence | Current cohort: 48 retained + 12 fresh |
|---|---:|---:|---:|
| Companies evaluated | 60 | 60 | 60 |
| Companies with supported executives | 21 (35.0%) | 21 (35.0%) | 26 (43.33%) |
| Named executives/upper managers | 36 | 36 | 46 |
| Executives with published individual work email | 3 (8.33%) | 3 (8.33%) | 4 (8.70%) |
| Executives with generated unverified suggestions | 2 (5.56%) | 2 (5.56%) | 2 (4.35%) |
| Executives with neither publication nor suggestion | 31 (86.11%) | 31 (86.11%) | 40 (86.96%) |
| Executives without a published individual work email | 33 (91.67%) | 33 (91.67%) | 42 (91.30%) |
| Records with general company email | 53 (88.33%) | 53 (88.33%) | 53 (88.33%) |
| All named people, including other published roles | 64 | 64 | 73 |
| All people with published individual email | 3 | 3 | 5 |

Person percentages use the executive denominator in that column, not all companies. Company percentages use all 60 selected companies. General-email counts measure availability; they do not certify all 53 legal-entity associations. In particular, the historical TK-Konzept/Gothaer record needs review.

Missing-field rates in the current cohort: **34/60 companies (56.67%)** lack a supported executive; **7/60 (11.67%)** lack a general company email; **42/46 executives (91.30%)** lack a published individual work email. A generated suggestion does not reduce that last missing-publication rate.

| City | Companies | With executives | Named executives | Published individual | Generated unverified | Neither | General-email companies |
|---|---:|---:|---:|---:|---:|---:|---:|
| Berlin | 20 | 6 | 9 | 1 | 0 | 8 | 18 |
| Hannover | 20 | 9 | 12 | 0 | 0 | 12 | 19 |
| Hamburg | 20 | 11 | 25 | 3 | 2 | 20 | 16 |
| Total | 60 | 26 | 46 | 4 | 2 | 40 | 53 |

The frozen 60 were historically qualified. Reprocessing the 12 current captures through their original production filters yields 10 qualified and 2 review; the 48 unchanged historical records remain historical qualifications. Thus the audit projection has **58 pipeline-qualified, 2 review, 0 excluded**. No company was replaced to improve percentages. These are pipeline classifications, not an independent certification of all 58 identities.

## Bounded collection and resources

Caps: 12 sites, one site at a time, eight successful pages and 30 requests per site, maximum 360 requests; existing robots.txt, same-site/SSRF, crawl depth, delays and timeout policies. Each crawler container had one CPU, 768 MiB RAM, 128 PIDs, a read-only root, bounded temporary storage, no database/Valkey connection and no mailbox-secret mount. The production per-company 160-second crawl deadline remained; the wrapper ceiling was 180 seconds.

Actual: **12 attempted/accessed sites, 62 HTML pages, 95 requests, 144.05 seconds wrapper elapsed** (143.86 seconds summed site timings), 14.80 CPU seconds, maximum recorded child RSS 145.48 MiB, 11,817,924 crawler-recorded response bytes. Zero recorded access errors or blocked requests; no restriction was bypassed. No PDF or vCard was encountered. PDF/vCard fixes below are regression-tested, not claimed as observed live yield.

Berlin: RA-MICRO, REB, vluit and Alice&Bob. Hannover: mark_ad, Rock-u-online, sensdesign and Concept Art. Hamburg: Kompaneers, valantic, AB IN DIE CLOUD and Con-Solutions. Original captured HTML, URLs, dates, request counts and hashes were preserved. All parser iterations reused those same pages offline; no second crawl or discovery scan was needed.

## Independent review and controlled code comparison

The source-first manual subset covers 15 companies. Twelve have fresh original pages; MINDEIGHT and adconcept have retained excerpts, while Bechtle has partial AG/group/Berlin originals without the selected Hamburg-location page. Excerpt absence is not evidence of website-wide absence.

| Source comparison | Supported returned named-role claims | Upper roles recovered from the 14 reviewed fresh-source roles | Supported published personal-email claims |
|---|---:|---:|---:|
| Preserved original runtime, same 62 pages | 11/11 | 5/14 (35.71%) | 1/1 |
| Final runtime, same 62 pages | 19/19 | 14/14 | 2/2 |
| Final hybrid manual subset, 12 fresh + 3 retained | 20/20 conditional source support | 14, plus documented retained omissions | 2/2 |

The old image reports contact `2026-11-20.1` and extractor `2026-11-10.5`; the final runtime reports both `.5` for 20 November. `manual-code-effect-comparison.json/.md` verifies identical company IDs, captures and 62 ordered page URL/date pairs. This isolates the **nine additional source-supported management roles** from collection effects. The overall 36-to-46 comparison combines code and the bounded follow-up and must not be described as code-only gain.

All 19 fresh names and complete published title combinations were checked against the locked source facts: no unsupported role promotion and no wrong named-person email association found. The two personal publications are Philipp Reitberger (managing director) and Nicole Behrends (procuration/sales); only Philipp counts in the executive numerator. There were no claimed personal telephone numbers in this fresh subset. The hybrid twentieth claim is an older representative-only record.

A **separate risk-based supplement** checked the other three cohort public executive emails: Bodo Forstmann and Daniel Dede for Eraneos Germany GmbH, and Claudia Schulze for Eraneos Analytics GmbH. Exact named mailto cards plus distinct legal blocks/register identifiers support all three associations. Original corroborating pages are dated 1 November, while the retained operational proofs are dated 30 October; these dates were not substituted. Ralph Erhard's suggestion uses the two Germany examples; Dr. Johannes Wagner's uses the single Analytics example and remains low-evidence/unverified. No shared-domain merge was used to transfer examples between the GmbHs.

Consequently **5/5 final published personal-email claims reviewed have source support**, four for executives and one for procuration. This is source attribution, not deliverability, consent, registry or current employment verification. The supplement does not enlarge the reproducible random 15-company denominator.

The observed conditional supported-claim ratio is 20/20 in the manual subset. It is **not a population accuracy estimate of 100%**: the sample is small, sources are sometimes partial, multiple people cluster within companies, and the reviewed pages informed the fixes. The 14/14 result is an in-sample diagnostic, not held-out validation. Unreturned fields and the identity defect below prevent a completeness/accuracy success claim for all 60 companies.

## Defects fixed and evidence boundaries

1. Legal blocks were sometimes truncated by repeated footer aliases or a street containing `Amtsgerichtsplatz`. Equivalent punctuation/spacing names now preserve the fuller registered block, while contradictory registration identifiers still force review. No company-specific name, domain or identifier is in production rules.
2. Adjacent staff-card SPANs, collective management labels after multiple names, academic prefixes, Unicode names and name particles caused missed roles. General DOM/role parsing now recovers explicit combined titles, CISO/Chief Information Security Officer and IT-Leitung. Client testimonials, historical offices, unnamed-role grids and foreign/group staff remain excluded or uncertain.
3. Explicit insurer, regulator/chamber and website-provider sections could leak addresses/contacts into operator facts. They are scoped separately. Rock-u's old Munich insurer address is no longer promoted; AB IN DIE CLOUD's chamber address is withheld. Unknown company address/court fields are not fabricated.
4. PDF proximity could attach a neighbouring person's mailbox to another executive. Record-boundary parsing and explicit attribution scope prevent this; unsupported old PDF proximity claims become review. Independent valid HTML/vCard proof still works. vCard ORG units and structured/escaped names are preserved, and conflicting/foreign organisations are not silently merged.
5. Standalone procuration and representative labels do not establish upper management. Former-role detection and proof-specific metrics now agree across dashboard, suggestions and XLSX. Email/phone uncertainty does not erase an independently supported role; legal/person/role uncertainty still prevents management counting or generation.
6. An unsupported operational `published` label could disagree with the dashboard and exported Generate flag. Export now uses the same canonical evidence and association rules, with the actual selected proof URL/date. A URL-only manual publication label still requires real named evidence. Pattern targets never receive a fabricated publication URL.
7. Legacy Companies-sheet management summaries used broad title regexes. They now use canonical dated role proofs. The explicit managing-director column requires an actual Geschäftsführer/Managing Director title; CEO is kept separate. Explicit ownership remains separately sourced.
8. Contradictory visible/tel-link numbers and provider support hotlines were being presented as company numbers. Valid literal numbers survive; malformed targets remain disputed evidence. Cross-page own/provider disagreement retains both source URLs and withholds the shared line as an ordinary company phone. The original encoded `published_uri_value` is preserved during deduplication. Final fresh review accepts 13/13 source-supported company phone values, no provider/malformed values.
9. Browser testing reproduced a late-response race reopening a contact dialog after Close. A request-generation/identity guard prevents stale updates. The regression deliberately holds a response until after close, rather than relying on timing.

RA-MICRO's visible company email versus mailto target and provider/shared phone, plus Alice&Bob's malformed telephone targets, yield **10 per-page conflict occurrences in 3 issue/value groups across 2 companies**. There are also two withheld-person-phone conflicts in the fresh review. Repeated appearances are not counted as additional companies. Two older netzkonzept attribution conflicts remain visible, producing four people with attribution conflicts across the full cohort.

RA-MICRO and Rock-u change identity hashes after corrected extraction. The isolated audit links them only with explicit same legal name/registration/site or same punctuation-normalized legal name, retained legal-notice URL and site, with no contradictory available identifiers and a visible review flag. A matching fallback source hash alone cannot override a changed name, legal form, site or registration. Original snapshots are untouched; unknown fields are never filled to preserve a hash.

Audit-tool corrections are separate from production defects: snapshot `candidate_ids` are source IDs, so the supplemental resolver now matches original-run source IDs (all 60 resolved; five have multiple matching source records). An initial derived host source pack used the wrong Windows encoding; it was preserved, regenerated with explicit UTF-8 from untouched originals, and corrected before the source-fact lock. Frozen original data and selection hashes never changed. An initial runtime probe missing `/app` on its Python path failed before any database action and was corrected.

## Remaining source and extraction limitations

- **Missing individual email is usually real lack of attributable evidence in the captured pages.** General inboxes, switchboards and “contact” buttons do not become personal addresses. Unlabelled team names, first-name-only cards and generic functions cannot establish exact executive roles. Public patterns do not establish mailbox existence.
- Original snapshots often retain narrow excerpts rather than full management pages. Re-reading those records alone did not improve the comparable 36-executive baseline. Newly supported page types require a permitted new capture; this audit did not silently rewrite old snapshots.
- Six independently identifiable retained-only upper roles remain unpromoted: MINDEIGHT's Matthias Seidl appears in an excerpt, adconcept's Thorsten Herwig has a comma-postfixed director role not recovered by the immutable reader, and four Bechtle AG board members appear in an older AG legal notice. The Bechtle AG evidence does not establish the selected Hamburg GmbH/office relationship.
- vluit's published standalone owner Ulrich v. Lützau remains omitted. Ownership is not counted as upper management merely to inflate recall. Exact ownership percentages are unknown.
- valantic's GmbH legal directors have source support, but Hamburg operating subsidiaries and foreign group rosters must not be treated as the same legal entity. AB IN DIE CLOUD's legal/footer postcodes disagree. mark_ad remains a shorter published alias rather than the complete formal name. Rock-u's duplicated Registergericht label still leaves its extracted court blank. These remain review/normalization work.
- **Historical unsupported operator identity:** the frozen `Gothaer Allgemeine Versicherung AG` record (`dc87b391-ef4a-473a-a1a9-3f0d35b7ad29`, tk-konzept.de) has retained operator/contact text naming TK-Konzept / Mathias Zejewski. The isolated Gothaer string does not prove website operation. Mistaking an insurer for the operator is strongly indicated, but the complete old heading is not retained. The actual operator legal form is unknown. No manager or personal email was attributed in this record. It requires human/source revalidation; its historical classification was not silently rewritten. See `supplemental-identity-audit.json/.md`.
- The XLSX is a source-dated audit export, **not a certified list of 58 independently correct legal entities or permission to contact them**. Its default qualified sheet follows pipeline snapshots, including unchanged historical data; this report supplies the independent exceptions.
- Companies-sheet rows can be tall because long retained fields wrap. Native Excel rendering exposed this existing presentation limitation; contact accuracy work did not redesign that worksheet or truncate cell values.
- No complete German/company/website coverage, independent register verification, email deliverability or marketing permission is claimed. No paid crawler benchmark was run.

## Actual application workflow, XLSX and dashboard

To preserve operational data, the 60-company acceptance workflow used a **fresh isolated database**, genuine frozen/current pipeline outputs, original company IDs and explicit source-layer/identity-review metadata. It did not copy manual source-fact annotations into extracted fields. Each fresh company was qualified with its own original profiles/legal forms/geography. The aggregate run is explicitly an audit projection, not a new discovery run. The production 64 research runs and 17 operational contacts were not synchronized or replaced.

The real authenticated application performed contact sync, existing Generate actions for eligible unresolved management, RQ export and authenticated XLSX download (HTTP 200). Audit run ID: **`febfc6c0-f1a6-42c7-972c-ea0bc8fdf989`**, inside the isolated database only.

Dashboard: 60 research companies; 45 with recorded named contacts; 73 people; 26 companies with supported executives; five published individual emails; two generated suggestions; 66 missing individual emails. Its “companies without suitable individual emails” is **41 of the 45 recorded-contact companies**, not 41 of 60. Across all 60, 56 have no published individual email. Dashboard email totals include procuration; the executive-only numerator is four.

The actual workbook contains 13 worksheets. `Companies` and `Unternehmen` contain **58 pipeline-qualified records only**. `Kontakte` contains 69 named people belonging to those records: **4 Generate=false, 2 Generate=true, 63 blank**. Review company people remain in review/source/legacy audit coverage, not the default qualified company/contact sheets. This explains why dashboard totals (all selected companies) differ. Generate is immediately after E-Mail/Email. Person source URLs, collection dates, roles, pattern examples, email status, sent count, Do not contact and Reason are preserved. Registry-verified addresses, personal phone numbers, salutations and unknown individual emails are not inferred.

Read-only parity verification passed **2,036 checks, zero failures**, including exact IDs/titles, real named publication proofs/dates, same-entity pattern support, qualified-only company scope, safety and dashboard counts. Native Excel opened all 13 sheets read-only without errors, confirmed filters/frozen panes and Generate adjacency, produced local rendered previews and preserved the original SHA-256. The final download is **338,499 bytes**, SHA-256 **`f7cceda35602474f7c71cc1a9c819b2ee778e041dd6e85c8a9e2d6db328659da`**.

Deliverable: [CompanyScout-Executive-Contact-Audit-60.xlsx](../outputs/executive-contact-quality-20261120/CompanyScout-Executive-Contact-Audit-60.xlsx). [Company completeness CSV](../outputs/executive-contact-quality-20261120/company-completeness.csv). These are verified local files; the isolated test server is stopped. There is no claim of a permanent production download URL for this isolated run.

## Tests, operational preservation and rollout

| Check actually executed | Actual outcome |
|---|---|
| Isolated full backend: `RUN_INTEGRATION=1 python -m pytest -q -p no:cacheprovider --durations=8` via `data/executive-contact-quality-20261120/run-backend.ps1` | **501 passed**, zero failures/skips, 62.11 seconds; one existing Starlette/httpx deprecation warning |
| Network-disabled helper suite: `python -m pytest -q -p no:cacheprovider /scripts/tests` | **31 passed**, 1.08 seconds, including six audit identity-continuity controls |
| Focused extraction/document/quality/release controls | **231 passed**, 6.64 seconds |
| Focused export/dashboard/contact controls | **101 passed**, 19 integration cases skipped in this focused invocation; those cases are covered by the full integration-enabled suite |
| Frontend: `corepack pnpm typecheck`; `corepack pnpm build` in `apps/web` | Both passed; production build 10.4 seconds |
| Exact final-source Playwright suite via `scripts/validate-email-dashboard-browser.ps1` | **11 passed**, 1.2 minutes; dedicated final UI image, isolated fictional fixtures, provider refusal stubs |
| Real bounded company collection + offline same-page old/new extraction + 60-company actual API/RQ/XLSX integration | Passed with the source limitations and outcomes above; zero real sends |
| Strict XLSX/dashboard verifier | **2,036 checks passed** |
| Native Excel read-only opening/render/unchanged-byte checks | **13 sheets**, zero opening/render errors; SHA unchanged |
| Live post-rollout authenticated probe and preservation hashes | Login/health HTTP 200, 64 research runs accessible, 17 existing contacts; all 17 original data-table hashes, 54 old XLSX hashes and 18 cache manifests preserved |

Initial failures were retained rather than hidden: the first browser run found the dialog race (10 pass/1 fail), and an intermediate backend run found dropped encoded-tel provenance (499 pass/1 fail). Both were fixed and the final full suites rerun successfully. Docker's accumulated retained test networks exhausted its default pools; no pruning was performed. Small checked private /28 ranges were assigned only to generated isolated test overrides. Docker Desktop required a web-only host-access bridge for browser navigation; API/worker/database stayed on an internal network, with no mailbox secrets and hard provider refusal. Host HTTP was preflighted before the successful final 11-test suite. Production network/configuration was unchanged.

The API/worker images were rebuilt from cached pinned dependencies; no dependency upgrade/reinstall occurred. All 35 backend app-file hashes match the tested source and live API. Final frontend image: `companyscout-executive-quality-web:202611201150`, SHA-256 `f98b6ccc7dfec88d60261ca531e4b5b5f09b3a3e36d3633f8e88fefb6720f849`. Before restarting only API/worker/web, live queued/started/scheduled jobs, active research and executable outbox were all zero. Database/Valkey were not restarted. No migration, reseed, resource pruning or volume deletion occurred. Isolated test projects were stopped and their volumes retained.

Live safeguards after rollout: mailbox disconnected; sender paused; emergency stop on; outbound, automatic, mailbox-access and prospect flags false; no configured active mailbox secrets or mail-secret mounts. The original authorized test contact remains sent_count=3, unsubscribed/Do not contact with its original stop timestamp and reply event. All three original messages and 30 history events are unchanged. Existing accounts/settings/research/contacts/blacklists/suppressions/counters/exports remain intact. Local `.env`, mail Compose override and mailbox setup configuration hashes are unchanged. The absence of local active credentials is not a claim that Microsoft tenant consent or remote sessions were revoked. No mailbox reconnection or sending is authorized by this validation.

Detailed logs, actual API responses, source hashes, safety proofs, native renders and the before/after table/file manifests are retained under `data/executive-contact-quality-20261120/`. Website/network work is complete; re-running the offline readers must not be confused with authorization for new crawling or sending.

## Company-by-company completeness appendix

All 60 selected records remain visible. **M** denotes the reproducible manual subset. Counts are executives only; other named roles and general inboxes stay separate. “Neither” means no published personal email and no supported generated suggestion. The pipeline column does not certify historical identity accuracy; human findings are separate. Full IDs, individual titles, URLs, dates and source conflicts are in the linked audit JSON/CSV.

| City / company | Manual | Executives | Published | Generated | Neither | General email | Pipeline | Human/source limit |
|---|---|---:|---:|---:|---:|---|---|---|
| Berlin / RA-MICRO Berlin-Brandenburg GmbH | M | 2 | 0 | 0 | 2 | yes | needs_review | Published contact contradiction; see sources |
| Berlin / ITfinity GmbH |  | 0 | 0 | 0 | 0 | no | qualified |  |
| Berlin / ITEBV GmbH |  | 0 | 0 | 0 | 0 | yes | qualified |  |
| Berlin / ICT Berlin GmbH |  | 2 | 0 | 0 | 2 | yes | qualified |  |
| Berlin / Gothaer Allgemeine Versicherung AG |  | 0 | 0 | 0 | 0 | yes | qualified | Unsupported historical operator identity; human review |
| Berlin / GOHA Systems GmbH |  | 0 | 0 | 0 | 0 | yes | qualified |  |
| Berlin / Loyal Team GmbH |  | 0 | 0 | 0 | 0 | no | qualified |  |
| Berlin / REB Reitberger EDV-Beratung GmbH | M | 1 | 1 | 0 | 0 | yes | qualified |  |
| Berlin / Dietrich Datentechnik e.K. |  | 1 | 0 | 0 | 1 | yes | qualified |  |
| Berlin / vluit e.K. | M | 0 | 0 | 0 | 0 | yes | qualified | Published standalone owner not recovered |
| Berlin / ONE Business & Technology GmbH |  | 0 | 0 | 0 | 0 | yes | qualified |  |
| Berlin / AlphaInsights GmbH |  | 0 | 0 | 0 | 0 | yes | qualified |  |
| Berlin / AMC World Technologies GmbH |  | 0 | 0 | 0 | 0 | yes | qualified |  |
| Berlin / Alice&Bob.Company GmbH | M | 0 | 0 | 0 | 0 | yes | needs_review | Published contact contradiction; see sources |
| Berlin / Leicht Digital GmbH |  | 2 | 0 | 0 | 2 | yes | qualified |  |
| Berlin / Uckert Technology Service GmbH |  | 1 | 0 | 0 | 1 | yes | qualified |  |
| Berlin / MINDEIGHT GmbH | M | 0 | 0 | 0 | 0 | yes | qualified | Retained executive omitted |
| Berlin / senByte UG (haftungsbeschränkt) |  | 0 | 0 | 0 | 0 | yes | qualified |  |
| Berlin / BLISSE Systemhaus GmbH |  | 0 | 0 | 0 | 0 | yes | qualified |  |
| Berlin / TECHWARE UG (haftungsbeschränkt) |  | 0 | 0 | 0 | 0 | yes | qualified |  |
| Hannover / WebExperten Online-Marketing GmbH |  | 1 | 0 | 0 | 1 | yes | qualified |  |
| Hannover / creo-media GmbH |  | 0 | 0 | 0 | 0 | yes | qualified |  |
| Hannover / Team ATW Werbeagentur GmbH |  | 0 | 0 | 0 | 0 | yes | qualified |  |
| Hannover / HUisHU. Digitale Kreativagentur GmbH |  | 2 | 0 | 0 | 2 | yes | qualified |  |
| Hannover / Metrik GmbH |  | 1 | 0 | 0 | 1 | yes | qualified |  |
| Hannover / tecmax GmbH |  | 0 | 0 | 0 | 0 | yes | qualified |  |
| Hannover / Bluhm Webservices GmbH |  | 0 | 0 | 0 | 0 | yes | qualified |  |
| Hannover / The Lucky Bunch Media Lab GmbH |  | 0 | 0 | 0 | 0 | yes | qualified |  |
| Hannover / Content-Erfolg GmbH |  | 1 | 0 | 0 | 1 | yes | qualified |  |
| Hannover / styles.werbeteam GmbH |  | 0 | 0 | 0 | 0 | yes | qualified |  |
| Hannover / mark_ad GmbH | M | 1 | 0 | 0 | 1 | yes | qualified |  |
| Hannover / Adstronauts GmbH |  | 0 | 0 | 0 | 0 | yes | qualified |  |
| Hannover / Rock-u-online GmbH | M | 0 | 0 | 0 | 0 | yes | qualified | Identity continuity review |
| Hannover / creanovo – motion & media design GmbH |  | 1 | 0 | 0 | 1 | yes | qualified |  |
| Hannover / sensdesign GmbH | M | 1 | 0 | 0 | 1 | yes | qualified |  |
| Hannover / klartxt GmbH |  | 3 | 0 | 0 | 3 | yes | qualified |  |
| Hannover / Concept Art GmbH | M | 0 | 0 | 0 | 0 | yes | qualified |  |
| Hannover / adconcept werbung & kommunikation gmbh | M | 0 | 0 | 0 | 0 | yes | qualified | Retained director title not promoted |
| Hannover / Primiere Agentur für Kommunikation GmbH |  | 1 | 0 | 0 | 1 | no | qualified |  |
| Hannover / testimonials.de GmbH |  | 0 | 0 | 0 | 0 | yes | qualified |  |
| Hamburg / HiBit Computer GmbH |  | 1 | 0 | 0 | 1 | no | qualified |  |
| Hamburg / netzkonzept Radke & Wunsch GmbH & Co.KG |  | 0 | 0 | 0 | 0 | yes | qualified |  |
| Hamburg / Kompaneers GmbH | M | 2 | 0 | 0 | 2 | yes | qualified |  |
| Hamburg / valantic GmbH | M | 3 | 0 | 0 | 3 | yes | qualified | Group/Hamburg legal-entity relationship needs review |
| Hamburg / netReLetion IT sales and integration GmbH |  | 0 | 0 | 0 | 0 | no | qualified |  |
| Hamburg / delphi Business Information Consultants GmbH |  | 2 | 0 | 0 | 2 | yes | qualified |  |
| Hamburg / 00 sbt solutions GmbH |  | 1 | 0 | 0 | 1 | yes | qualified |  |
| Hamburg / AB IN DIE CLOUD GmbH | M | 2 | 0 | 0 | 2 | yes | qualified |  |
| Hamburg / IT-Nunweiler GmbH |  | 0 | 0 | 0 | 0 | yes | qualified |  |
| Hamburg / XAAS GmbH & Co. KG |  | 0 | 0 | 0 | 0 | yes | qualified |  |
| Hamburg / Mittermeier & Ungelenk GmbH |  | 2 | 0 | 0 | 2 | yes | qualified |  |
| Hamburg / Inveos GmbH |  | 3 | 0 | 0 | 3 | yes | qualified |  |
| Hamburg / Con-Solutions GmbH | M | 2 | 0 | 0 | 2 | yes | qualified |  |
| Hamburg / TCO Global GmbH |  | 0 | 0 | 0 | 0 | yes | qualified |  |
| Hamburg / InnovaSys GmbH |  | 0 | 0 | 0 | 0 | yes | qualified |  |
| Hamburg / Eraneos Germany GmbH |  | 5 | 2 | 1 | 2 | no | qualified |  |
| Hamburg / pollmer siemers GmbH |  | 0 | 0 | 0 | 0 | yes | qualified |  |
| Hamburg / OESTMANN GmbH |  | 0 | 0 | 0 | 0 | yes | qualified |  |
| Hamburg / Bechtle AG | M | 0 | 0 | 0 | 0 | yes | qualified | AG/local GmbH scope unresolved; retained omissions |
| Hamburg / Eraneos Analytics GmbH |  | 2 | 1 | 1 | 0 | no | qualified |  |

## Selected source runs and filters

Every selected source run used its stored legal-form allowlist: GmbH, UG (haftungsbeschränkt), AG, OHG, KG, GmbH & Co. KG and e.K. Full geometries and taxonomy/profile configurations are frozen in selection.json. These historical profile names are reproduced as stored, including validation profiles; no UI profile was silently broadened.

| Run ID | Selected | Source | Municipality | Stored profiles |
|---|---:|---|---|---|
| 16df207a-5350-424e-a4d3-2dfc2ed53896 | 13 | both | municipality:110000000000 | IT consulting |
| 2935c30b-ea2d-4ae0-8e49-2fd5802d5657 | 2 | overture | municipality:032410001001 | IT consulting; Marketing consulting |
| 5ff97d69-b295-4399-9a89-89dc0d448b7a | 2 | both | municipality:032410001001 | Marketing agencies & services |
| 93c101c5-a347-454b-8315-375bb4e1a90b | 13 | both | municipality:032410001001 | Marketing agencies & services |
| b96ee598-87dc-41ed-915a-45142faa94e7 | 1 | overture | municipality:032410001001 | Validation · Marketing agencies; Validation · Process automation |
| bc07f1a2-d40d-4854-8884-52cdcf8b87d5 | 2 | both | municipality:032410001001 | Marketing agencies & services |
| dd7e3ea0-f1b5-48f6-814d-d03110505f80 | 6 | both | municipality:110000000000 | IT consulting |
| e375d782-3397-401b-a7ca-d355460b300e | 1 | both | municipality:110000000000 | IT consulting |
| eb1b2a39-3752-4db6-9000-a097cf5d5877 | 1 | both | municipality:020000000000 | IT consulting |
| edc4846c-96f1-4081-92fa-2b890d2c144e | 19 | both | municipality:020000000000 | IT consulting |
