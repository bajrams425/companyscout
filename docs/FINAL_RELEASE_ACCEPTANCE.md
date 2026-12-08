# Final release acceptance — 20 November 2026

**Decision: national-scale/business acceptance is NOT MET. Do not label this delivery “CompanyScout v1.0 — Internal Research Release.”** The application remains available for bounded internal research, subject to the documented source, security and resource limits. The two-hour experiment does not prove the 22,413-company scale or equivalent paid-provider contact enrichment. No new live work is authorised by this report.

The benchmark, including scope and every counting denominator, is documented in [NATIONAL_BENCHMARK_2026.md](NATIONAL_BENCHMARK_2026.md). The user's maximum two-hour live-research window was enforced, including a confirmed 51-minute host-standby interruption. Source/candidate volume is not investigated-company volume. Stages B/C/D and the 22,413 target remain incomplete; a matched Dropcontact company/person export remains unavailable.

## Actual research and contact results

- Observed source hits: 34,776; retained raw records: 8,149; deduplicated candidate/place groups: 8,123.
- Strict actually investigated distinct companies: **103/22,413 (0.46%)**; broader page-assessed company observations: 190.
- Final results: **68 qualified, 754 review, 168 excluded**; **7,129 deferred/pending candidates**, separately counted.
- Qualified results with strict target identity/uniqueness support: 62; six additional pipeline-qualified results lack that stronger support.
- Own-company decision-makers: **75** (54 P1, four P2, 17 P3), in 39 qualified companies.
- Published individual work email: **20/75 (26.67%)**, in six qualified companies. Generated suggestions: **0/75**. No individual email: **55/75 (73.33%)**; uncertain classification: zero among these 75.
- Published general/company email: **63/68**; company telephone: **60/68**. These are separate from individual-email coverage.

The earlier `.8` figures of 83 people and 22 individual-email claims were withdrawn after the source audit found eight customer-testimonial authorities and two general-mailbox attributions. Final `.9` corrects these factual classifications; no address literal or contact history was fabricated/deleted.

Publication means a named person's email was explicitly attributed in retained public evidence with URL/date. It is not mailbox, registry, employment, ownership or delivery verification. Generated suggestions remain unverified. Generic company emails are separate. Missing values remain empty/unknown; a general inbox or website URL never fills an individual-email field.

## Functional and reliability verification

| Acceptance check | Actual result |
|---|---|
| Final standard backend, `.9` runtime | **798 passed**, no skips, one existing warning, 68.83 seconds; all 172 captured source hashes unchanged |
| Frontend typecheck and production build | PASS/exit 0, no dependency upgrade or install |
| Browser workflows on unchanged frontend | **12 passed**, about 1.5 minutes, isolated offline/simulated fixtures |
| Final real XLSX structure/provenance | **2,690 checks passed**, all 43 partitions |
| Final complete dataset/XLSX parity | **4,436 checks passed** |
| Native Microsoft Excel read-only review | PASS: 13 sheets, seven qualified companies/nine contacts in representative part, no errors/byte changes |
| Frozen manual-audit comparator | Six offline tests passed separately |

Exact final backend command: `pwsh -File scripts/validate-backend.ps1 -SkipBuild -TestSubnet 10.253.206.160/28`. Logs identify the retained project `companyscout-backend-test-1795199958845`. The browser/typecheck/build occurred before the final backend-only fixes; no frontend code/type changes followed. The final full backend and real `.9` workflows cover the later source changes. Focused test totals overlap the full suite and are not summed. Earlier `.8` suite success is not relabelled as `.9` evidence; its audit-helper drift was resolved before this final cold-source run.

Meaningful new regression coverage includes original-source partial/nonperson names, dated identity supersession, exact management roles, third-party office/service claims, current municipal address conflicts, incoming-candidate audit metadata, immutable historical exports/privacy erasure and fork-safe real RQ exports. The last defect was found by the real post-generation export workflow, not by a simulated success. A child-only `engine.dispose(close=False)` resets inherited SQLAlchemy pools after fork without closing the parent's PostgreSQL connection. Regression tests warm a real parent prepared-statement pool, execute two sequential actual RQ XLSX jobs, verify distinct backend PIDs and prove the parent remains usable.

Worker startup no longer implicitly performs age-based source/export cleanup. Explicit operator cleanup remains available. Normal retries/continuations invalidate stale downloadable export metadata without deleting existing workbook bytes; deliberate privacy erasure still removes every safely owned historical export path. Path containment and symlink/traversal checks remain in place.

The real standby interruption was recovered through ordinary authenticated Retry, preserving already completed candidates and charged attempt/request counters. The deadline guard cancelled the final active benchmark run using the existing API and retained resume cursors/STOP. No live research continued after cutoff. A temporary awake request was released after offline validation, without changing permanent host policies. This is one observed recovery, not proof against every power/network/database failure.

## Data preservation and email shutdown

Final main rollout updated only API and worker, after idle queue/outbox and fresh 512 MiB memory checks. All 37 built/running source modules matched final `.9` code. All **18 original non-session table counts/hashes, 80 original cache/export file hashes/bytes/mtimes and three local configuration hashes remained unchanged**. Original database, Valkey and web services were not recreated. The opted-out test contact retained `sent_count=3`, `reserved_count=0`, unsubscribe/DNC=true; the original accepted history remained three.

Final API image: `3505dd5dbbba46551af34be80688f84732f9d33792baaa8537be2ff7800e0583`; worker image: `ea1bdfc1fa2a1ca4d79594bdf644231e4403c1eaa87218b763e7c8868426a930`. At the postcheck, login and proxied health returned 200, unauthenticated research returned 401, no fresh main errors or active research jobs were present. The main application remains **http://localhost:3100**; the separate retained benchmark workspace is **http://localhost:3105**. Existing research records remain in the original database; benchmark corrections are linked new runs in the isolated copy, not overwritten historical runs.

The benchmark used an isolated restored database and writable isolated data volume, with original research files mounted read-only. A consistent 44,432,521-byte PostgreSQL custom-format backup was restored only into an empty isolated database; all 18 original non-session table row hashes/counts matched. Alembic remained at existing head `0003`. Backup SHA-256: `02fc1d32c3bc2999c8aa2195ffe7ebd92f3a15f38f1c831738e9f0a2f01ed8a4`. The backup is private, Git-ignored and ACL-restricted to the current user, SYSTEM and Administrators. It is deliberately excluded from the deliverable ZIP. This is not an off-device disaster-recovery or encryption-at-rest test.

All four trusted gates remain false: prospect sending, outbound delivery, automatic delivery and mailbox access. Sender pause and emergency stop remain active; no active local mailbox credentials were mounted into research or test stacks. The isolated benchmark additionally traps Graph, SMTP and IMAP provider constructors. Regression/browser sending checks use synthetic isolated fixtures, never real provider calls. Manual, automatic, scheduled and retry paths remain blocked. No mailbox connection, mail probe or real outbound message occurred during this task. Remote Microsoft token revocation was not checked and no tenant action was performed.

The historical authorised test contact remains unsubscribed/Do not contact with `sent_count=3` and `reserved_count=0`; receiving/reviewing research does not resubscribe it. Existing blacklists, suppressions, accounts, contact histories, prior exports and original research/cache files remain preserved. No production test message was inserted. Live bounce handling remains unverified.

## Source-first accuracy and unresolved quality limits

The frozen 25-case source-first sample informed the extraction fixes and is therefore an in-sample after-fix check. The separately selected eight-case geographic supplement exposed further defects and must also not be called an untouched holdout after those fixes. A deliberately publication-enriched email review, if available, has its own denominator and cannot estimate national coverage. Exact published roles remain separate from P1/P2/P3 ranking and business-profile relevance.

The final 25-case paired sample improved source-supported complete person/role/company claims from 30/32 to 38/38 and supported relevant decision-maker claims from 27/29 to 35/35. Diagnostic complete-name recall was 35/72 (48.61%), with 34/35 tier agreement; one department-lead title remains under-ranked as P3. Legal names/forms were supported in 19 decidable cases; six remained unknown. Asserted personal-email support was 8/8. Decidable geographic agreement was 24/24, plus one unverifiable case.

The separate eight-case supplement retained three qualified/five review, five supported legal name/forms, two supported own decision-makers and no asserted individual emails. A directory operator remained a non-decision-maker with unverified company association. Five decidable geographic decisions agreed with source evidence; three were unverifiable.

A separate census of all 22 previously asserted personal-email claims found 20 supported individual attributions and two company/general mailboxes. An export-triggered eight-person testimonial investigation found customer roles assigned to the agency; that company was outside both manual samples. Actual raw-source/cached-history controls correct both defects, while preserving the 20 supported named cards and historical facts. These corrections were informed by the reviewed evidence and do not constitute a fresh untouched national accuracy test. At least four reviewed business-model/profile interpretations remain uncertain; accepted profile keywords are not certified commercial relevance.

Bare legal representation, Prokurist, supervisory-board chair and Verwaltungsrat do not by themselves establish operational executive authority. Transparent policy adjudications preserve original source labels while excluding overinterpreted P1 targets from role-recall denominators. Partial names do not become complete-name targets. Unresolved directory operators, branch/head-office discrepancies, older addresses and conflicting titles remain visible. No manual review label is injected as an extracted fact.

## Security assessment and deployment boundary

Authentication/session expiry and revocation, CSRF, unauthenticated access denial, export authorisation, spreadsheet-formula injection, crawler SSRF/public-address/DNS-pinning protections, redirects, robots/access restrictions, timeouts, cancellation, source budgets, rate limiting and privacy/suppression behavior were covered by tests and source review. No access restriction, robots rule, qualification criterion or legal-form requirement was relaxed to increase results.

Dependency audit results remain open, not hidden by the passing functional suite:

- Frontend: 606 installed dependency entries inspected; 3 low and 14 moderate advisory entries, zero high/critical in that audit.
- Backend: 92 installed packages inspected against OSV; 34 records, 22 alias-deduplicated issues across five packages. Database labels included 7 high, 9 moderate, 5 low and one without severity. The documented high paths were not demonstrated reachable in this bounded application configuration; that is not proof of non-exploitability.
- No dependency upgrade, OS-image vulnerability scan, penetration test, remote token-revocation audit or public deployment acceptance was performed.

Exact package versions, advisory URLs, applicability reasoning and residual risks are retained in `security-reliability.json/.md` and `dependency-audit/`. The validated deployment is local/loopback. Remote exposure with development `COOKIE_SECURE=false` is not accepted; public TLS/cookie/secret configuration requires separate review. Private backups and local settings are not distributed with the dataset.

No database reset, reseed, volume removal, Docker prune, paid service, external AI, proxy, automated Handelsregister access or unrelated feature was introduced. Test services were stopped with volumes retained. Only necessary application API/worker services were updated; existing database, Valkey and web services remained running.

## Remaining release blockers and limits

1. The 22,413 distinct-investigation objective and larger sustained stages were not demonstrated within the authorised budget. Current streaming/partitioned exports do not establish national operational-dashboard capacity.
2. The Dropcontact comparison is pending. Its reported 59.9% denominator, cohort and validation meaning are unconfirmed. Company email completeness is not a substitute for individual-email coverage.
3. Overture place/taxonomy coverage, ranked/capped candidate selection and missing sites limit discovery. Existing OSM footprints cover only four selected municipalities and five profiles. Cached source-only candidates add no investigation credit.
4. Source-publication quality and role/geographic ambiguity remain bounded by the reviewed samples and source dates. No independent registry, ownership/shareholding, employee-size or deliverability verification is claimed.
5. The documented dependency/security findings, local deployment boundary and operational read-model caps remain. Older historical worker termination causes outside this observed standby event remain unknown.

These limits prevent final national/business release acceptance. The application and real delivered dataset remain useful for controlled internal research with human review; this is not a paid-provider replacement claim or authorisation to reconnect outreach.

## Delivered files and final status

Actual output directory: `outputs/national-benchmark-20261120/`. Actual archive: `outputs/national-benchmark-20261120.zip`. `WORKBOOK_INDEX.csv` identifies all 43 styled application workbooks; `DELIVERY_MANIFEST.json` records every delivered file hash. The source data includes complete company/person/candidate/run/review tables, original observations, correction mappings, field/profile/geographic statistics, test/resource/security evidence and both reports. Private backups, environment files and authenticated sessions are excluded.

Final real API reconciliation matches all 75 scoped company/person pairs and personal-email values exactly: 20 published, zero generated and 55 missing. The global dashboard's 232 contacts and historical suggestion have a different scope. Corrected general mailboxes remain company contacts without current individual-email flags. Historical testimonial rows remain non-decision-makers; the normal current contact workbook omits them and Sources retains their employer/quote evidence. Generic historical-detail conflict wording and one Company-cache pattern pre-filter skip remain disclosed limitations; neither inflates final coverage.

**798 backend tests, frontend typecheck/build, 12 browser workflows and all 43 final real XLSX structural/parity/native checks passed in their stated scopes. No real email was sent. CompanyScout remains running, existing data is preserved, and outreach stays disconnected/locked. National/business release acceptance remains NOT MET.**
