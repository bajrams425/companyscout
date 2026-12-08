# Optional offline crawler benchmark

CompanyScout runs without a paid-crawler export. This utility reads an authorised local CSV/XLSX file; it has no platform client, network requests, paid API or search scraping. No benchmark file was supplied for release acceptance, so the business comparison remains **pending**.

Run from the repository root (Python standard library only):

```powershell
python services/backend/app/benchmark.py --companyscout data/release-acceptance/full-run.xlsx --output data/release-acceptance/benchmark-pending.json
python services/backend/app/benchmark.py --companyscout data/release-acceptance/full-run.xlsx --benchmark data/authorised-crawler-export.csv --output data/benchmark-comparison.json
```

XLSX defaults to `Companies` when available, otherwise the first sheet. Select a different external sheet with `--benchmark-sheet "Export"`. CSV must be UTF-8; comma, semicolon and tab separators are detected. File size is limited to 20 MiB, expanded XLSX to 64 MiB, and input to 10,000 rows. Files are read locally, never executed; XLSX formulas are ignored and counted. Preserve the comparison JSON with the input hashes.

Common English/German headers are recognised. An optional `--mapping data/benchmark-columns.json` maps canonical external fields to exact headers:

```json
{"name":"Firmenbezeichnung","domain":"Webadresse","email":"Zentrale Mail","phone":"Rufnummer","court":"Registergericht","reg_type":"Registerart","reg_number":"Registernummer","profile":"Leistungsangebot"}
```

Strong matches require a complete matching register court/type/number, or an identical normalised full company name plus domain/address. Legal-form words are retained in full-name matching. Conflicting register numbers block a name/domain match. Shared domains alone only create review links. Ambiguous multiple matches are left unresolved. Within-file duplicate groups require pairwise agreement to prevent transitive website bridges. Missing court/type prevents a bare register number from establishing a match.

The report includes conservative overlap, unmatched groups on each side, duplicate groups, populated contact/source/date/verification fields, original reported business activities and review queues. Unmatched groups are **not proven new legal companies**. External profile text is a reported claim, not independently verified business relevance. Row counts and unique groups are both visible, so duplicates cannot inflate completeness unnoticed. Contact completeness is reported per input row and per conservative unique group; group availability means at least one contributing row publishes that field. Grouping does not resolve contradictory field values.

Matching, duplicate and business-profile accuracy remain unknown until a human checks original evidence. The report supplies `matched`, `requires_human_matching_review`, `duplicate_review` and `profile_review` records. Optionally pass `--judgments data/benchmark-judgments.json` with explicit labels:

```json
[
  {"kind":"match","left_row":2,"right_row":2,"correct":true},
  {"kind":"duplicate","side":"benchmark","first_row":2,"second_row":3,"correct":false},
  {"kind":"profile","side":"benchmark","row":2,"correct":true}
]
```

Rows are the original sheet/CSV row numbers including the header. Match labels apply to conservative automatic matches; other suspected links remain in the human review queue. Profile `correct` means the company is relevant to the chosen consulting profile after checking source evidence. Only reviewed-subset precision/relevance is calculated; recall and unreviewed accuracy remain unknown. Invalid, duplicated or unrelated label references are rejected. A machine self-comparison is a software check, never evidence that CompanyScout outperforms another crawler.

Do not publish imported third-party exports without the necessary permission. CompanyScout's source attributions and ODbL reuse notices remain in its own workbook.

## National benchmark and person comparison (20 November 2026)

No authorised Dropcontact reference was found in the inspected project, Desktop or Downloads locations. The filename/header inventory is `data/national-benchmark-20261120/reference-file-inventory.json`. The workbooks identified there are CompanyScout exports. The provider's 44,825 companies and 59.9% individual-contact figure remain user-reported, with an unconfirmed denominator. CompanyScout general-email coverage must never be compared with that person-level figure.

The offline utility now accepts multipart tables without lifting the existing 20 MiB/file,64 MiB expanded-XLSX and10,000 rows/file limits. Combined input is limited to100,000 rows per side. Indexed candidate linking replaces the company Cartesian product. A100,000 candidate/duplicate-pair cap stops ambiguous input before generating an unbounded review report. Conflicting registries still block a potential name/domain match; unrelated registries do not manufacture review links. Shared websites never establish a company match alone.

For a future authorised comparison, export two UTF-8CSV tables from the provider; do not supply API keys, passwords or tokens:

| Table | Required columns | Useful optional columns |
|---|---|---|
| Companies | `Company ID` (local provider key), `Legal name`, `Website` | `Register court`, `Register type`, `Register number`, `Address`, `Business activities`, `Source URL`, `Collected at` |
| People | `Company ID` matching the company table, `Person name` (complete name), `Published role`, `Individual email` (empty when missing) | `Provider validation`, provider's original source/date and stable person ID; `Generate` if the provider explicitly identifies an inferred suggestion |

A complete matching register court/type/number can establish company identity when the website differs. Without a registry tuple, exact normalized legal name plus domain/address is required. Keep subsidiaries and distinct legal entities as separate company IDs even when they share a website. Include people with missing emails; exporting only email-complete people makes coverage uninterpretable. Include the provider's original meaning of validation codes and the cohort/date used for59.9% separately.

Use the actual national package's `comparison-companies.csv` and `comparison-people.csv` on the CompanyScout side. These contain pipeline-qualified companies and **all identified P1/P2/P3 people**, including recognized people outside the selected functional profile; the separate relevance flag is retained. The complete JSONL files retain all outcomes and named non-decision roles, including review and missing people. A person publication requires the explicit `publicly_attributed_work_email` classification, non-generic email, HTTP evidence URL and actual email-source date. Missing date/source remains uncertain; a position/company timestamp is not substituted. Provider addresses and validation codes remain provider-reported claims, never independently verified deliverability or CompanyScout publication.

```powershell
python services/backend/app/benchmark.py --companyscout outputs/national-benchmark-20261120/comparison-companies.csv --benchmark data/authorised-provider-companies.csv --companyscout-persons outputs/national-benchmark-20261120/comparison-people.csv --benchmark-persons data/authorised-provider-people.csv --output data/national-benchmark-20261120/provider-comparison.json
```

For multipart company inputs use `--companyscout-more part2.csv part3.csv` / `--benchmark-more part2.csv part3.csv`. Person options accept one or more files. Each file must retain the same local company-ID meaning; reused IDs for different companies are rejected. Global input row numbers and per-file hashes/ranges are included in output. Person XLSX defaults to CompanyScout's `Kontakte`; use `--companyscout-person-sheet` / `--benchmark-person-sheet` as appropriate. A header mapping for external people can be passed as `--person-mapping`:

```json
{"person_name":"Full Name","title":"Job Title","individual_email":"Business Email","provider_validation":"Validation","company_id":"Organisation ID"}
```

For a 44,825-row provider CSV or a CompanyScout table above10,000 rows, first split it locally. The streaming splitter accepts up to256 MiB/100,000 rows, refuses nonempty output folders and keeps each part at most10,000 rows/20 MiB. It preserves local IDs, order and headers, records original-file/part hashes, and escapes formula-triggering literal text. It does not access the provider:

```powershell
python scripts/split-benchmark-csv.py data/authorised-provider-companies.csv --output data/provider-company-parts
python scripts/split-benchmark-csv.py data/authorised-provider-people.csv --output data/provider-person-parts
python scripts/split-benchmark-csv.py outputs/national-benchmark-20261120/comparison-companies.csv --output data/companyscout-company-parts
python scripts/split-benchmark-csv.py outputs/national-benchmark-20261120/comparison-people.csv --output data/companyscout-person-parts
$providerCompanies=@((Get-ChildItem -LiteralPath 'data/provider-company-parts' -Filter 'part-*.csv' | Sort-Object Name).FullName)
$providerPeople=@((Get-ChildItem -LiteralPath 'data/provider-person-parts' -Filter 'part-*.csv' | Sort-Object Name).FullName)
$companyscoutCompanies=@((Get-ChildItem -LiteralPath 'data/companyscout-company-parts' -Filter 'part-*.csv' | Sort-Object Name).FullName)
$companyscoutPeople=@((Get-ChildItem -LiteralPath 'data/companyscout-person-parts' -Filter 'part-*.csv' | Sort-Object Name).FullName)
$providerMore=@($providerCompanies | Select-Object -Skip 1)
$companyscoutMore=@($companyscoutCompanies | Select-Object -Skip 1)
python services/backend/app/benchmark.py --companyscout ($companyscoutCompanies[0]) --companyscout-more @companyscoutMore --benchmark ($providerCompanies[0]) --benchmark-more @providerMore --companyscout-persons @companyscoutPeople --benchmark-persons @providerPeople --output data/national-benchmark-20261120/provider-comparison.json
```

If a part exceeds 20 MiB, rerun into a new folder with `--rows 5000`. Do not independently sample away people without emails. A multi-part comparison is capped at 100,000 rows per side; larger person cohorts require declared smaller matched cohorts and cannot be silently truncated. Comparison row labels are normalized nonempty input-row indices across parts; input hashes and splitter ranges locate the original rows if source files contain blank lines.

Company matching and person matching remain separate. Individuals require an unambiguous strong company link, exact normalized full name and a corroborating identical actual role or equal non-generated reported email. No fuzzy/initial expansion occurs. Same-name rows without a corroborator, conflicting company IDs and ambiguous homonyms remain unresolved. An email used as a matching corroborator creates a selection effect: the matched-person cohort is not an unbiased sample of all provider people. Output reports the supplied cohorts, matched cohort and review queues separately; unmatched cohorts cannot demonstrate equivalent 59.9% performance. Multiple addresses for one conservatively grouped person count once. Matching accuracy stays unknown pending original-evidence review.

## Read-only national dataset packaging

Research and ordinary authenticated/RQ exports run in bounded batches. Do not create one national research run or load every national person into the operational outreach tables merely to export. After terminal research checkpoints, use the existing application's export endpoint and authenticated download once per run (at most 500 company results per partition). A workbook index identifies those actual downloads:

```json
{"workbooks":[{"run_id":"actual-run-uuid","export_id":"actual-export-uuid","path":"/downloads/actual-export.xlsx","sha256":"actual-file-sha256"}]}
```

From the backend environment connected to the authorised benchmark database:

```text
PYTHONPATH=/app python /scripts/package-national-benchmark.py --run-id ACTUAL_TERMINAL_RUN_ID --output /outputs/national-benchmark-20261120 --workbook-index /audit/authenticated-workbooks.json
```

The actual national runner contract is also accepted directly: `--checkpoint /audit/benchmark-checkpoint.json --workbook-index /audit/workbooks`. Only IDs in the checkpoint's `runs` map are selected; older generation downloads remain archived in the audit folder and the package uses the current recorded generation. Download metadata preserves run ID, generation, export ID, path, bytes, SHA-256 and HTTP 200. Interrupted/failed/cancelled checkpoints remain labelled with their actual state; a complete dataset package is not a claim that those investigations or the national target completed.

Repeat `--run-id` for each actual run in intended precedence order. The packager performs a repeatable-read/read-only database transaction. It never starts research, syncs contacts, writes database rows, generates workbooks, reconnects a mailbox or sends. Nonempty output folders are refused. Actual XLSX bytes are copied, declared run ID and qualified-only Companies checked, then hashes recorded. Missing downloads remain visibly pending. All 13 application sheets are preserved by copying, not rebuilt.

The dataset streams 20-row database batches to complete company, person, candidate, run and review/conflict JSONL; formula-safe CSV supplements company/person tables. A local SQLite index groups legal companies pairwise by complete register identity or full legal name+domain+published address, keeping claimed source-business groups distinct from corroborated companies. Original company/person/contact/snapshot/source IDs remain unchanged across parts. Original observations remain available; summary uses the latest selected assessed observation before metadata-only deferrals. This is website evidence, not independent registry verification.

The 22,413 target count requires assessed website pages and explicit legal name/form, `identity_match=true`, strong identity and no unresolved non-contact identity conflict. Raw map records, selected candidates, deferred/budget-skipped candidates, duplicate attempts and access-failure-only records cannot satisfy it. Fresh live success, fresh failed attempt, cached extraction and retained-evidence replay are separate. Run counters preserve charged attempts, while unique attempted/accessed primary domains and retained-page evidence are separate counts. Qualified identified and profile-relevant person denominators, published, generated, uncertain and missing counts are distinct.

Primary person coverage uses **all identified P1/P2/P3 people in pipeline-qualified company observations**: `qualified_identified_decision_makers`, `qualified_identified_published_individual_email_people` and `identified_published_individual_email_percent`. Corresponding `qualified_identified_generated_unverified_people`, uncertain and without-email fields give mutually exclusive classes after publication precedence. The separately reported profile-relevant subset uses `qualified_relevant_*` fields; `published_individual_email_percent` is explicitly that subset's percentage. Do not interchange denominators.

Discovery source caps also have separate scopes. **A1** is matching source hits observed by the adapter (`regional_matches` and related source metrics); **A2** is retained raw source records (`raw_candidates` / `raw_by_source`), followed by retained deduplicated candidate groups. Large-city queries can observe more matches than their retained source cap. Omitted hits have no retained website/person records: do not infer their fields or count them as investigated. The package retains exact raw dataset metrics in `runs.jsonl`. Cross-run sums of observed hits are not unique source businesses unless IDs were retained and conservatively deduplicated. Website/contact rates describe retained priority samples, not all regional companies or a probability-representative national population; the absent provider cohort remains unmatched.

Pipeline-accepted qualified results are not necessarily independently proven distinct legal companies under the stricter national-target grouping. `pipeline_qualified_snapshot_observations` preserves their real outcome; `strict_identity_supported_qualified_company_groups` is the qualified subset of the stricter target count. Unsupported identity/uniqueness rows remain accepted pipeline observations and visible review/audit limitations; neither qualification nor legal standards are loosened to align percentages. A qualified-record count may exceed the strict deduplicated identity-supported investigation count because those scopes differ.

Limits remain explicit: 1 GiB minimum free storage, 2 GiB package output, 16 MiB single serialized record, 20 MiB per workbook, 1,000,000 identity comparisons; operational dashboard reads are capped at 1,000 contacts/10,000 addresses/10,000 messages/30,000 events. A larger operational read model requires a separately reviewed scoped implementation; it is not silently loaded. Every configured sender must be paused with emergency stop and all server-side delivery/access flags false, otherwise packaging aborts. Failure preserves an `incomplete` manifest and partial files without claiming completion.

### Actual pattern-capability measurement before final exports

`scripts/national-benchmark-contacts.py` is restricted to the isolated parity-verified national benchmark clone. It is never a production script and must not run while the stage controller has an active batch. It reads only the checkpoint's actual completed run IDs and refuses altered isolation/restore proofs, enabled delivery/access flags, an unpaused/connected sender or changed three-message history.

After a terminal stage, explicitly run it inside the isolated API environment:

```text
PYTHONPATH=/app SCOUT_NATIONAL_CONTACTS_ISOLATED=1 python /scripts/national-benchmark-contacts.py --audit /audit
```

If a controlled STOP leaves the controller's `active_run`/`round_active` cursor for future resumption, do not erase that cursor. Use the explicit `--terminal-stop` option after cancellation has made **every selected database run terminal**. The tool itself acquires and holds the controller's existing exclusive nonblocking `flock`, requires the retained nonempty STOP reason, records actual terminal statuses and the original checkpoint hash/cursor, and refuses a controller still running or any queued/running database run. Partial cancelled/failed/interrupted statuses remain partial in their actual exports; they are never changed to completed. `contact-workflow-control-proof.json` retains the lock/STOP/database checks, and final checkpoint bytes must remain unchanged.

Inside Docker use `docker exec -e PYTHONPATH=/app ...` explicitly for these standalone `/scripts` entry points. A script's directory is its initial import path; a successful `--help` or pure tooling test does not prove that a later `app.*` main-path import is configured.

The tool uses the existing authenticated contact-sync and pattern-generation endpoints. It does not seed people, examples, patterns or manual results. Generation is attempted only for current qualified-company people passing the existing dated profile/role helper and lacking a published individual email. Stops, shared three-message counters, blacklists and role checks remain effective. Noneligible/all-identified people remain visible in the full data; they are not promoted into the generation cohort. All actual responses, including insufficient-evidence reasons, are retained in `contact-pattern-responses.jsonl` with a compact evidence-signature checkpoint. Identical completed requests are not repeated; interrupted requests require the exact persisted pattern-review event before recovery.

There are no dashboard/contact-detail loops or send, connection, feedback, scheduling, retry or research routes in the tool's whitelist. Original message, counter/stop, sender, suppression, blacklist and snapshot hashes are checked. API calls are one run/company/contact at a time with the live resource gate. The existing application's global operational read model still needs measured scaling review; this tool does not hide that limitation.

Only after all contact processing does the tool request real RQ exports for every current completed run, then stream authenticated downloads to immutable filenames containing run ID, generation and export ID. Earlier workbooks remain unchanged. `current-workbook-index.json` explicitly identifies the post-generation files for packaging and final structural/native QA. Pattern endpoint request counts are not person coverage; final person rates come from the resulting canonical workbook/dataset, with published, generated, uncertain and missing classes kept separate. No real mail is sent or deliverability tested.

### Hash-verified offline precision corrections

When a confirmed extractor/qualification defect requires reprocessing already captured source evidence, `scripts/replay-national-benchmark.py` accepts only the verified isolated national clone and exact reviewed extractor version. It creates new linked correction runs/candidates/snapshots through the real `extract`/qualification/`jobs.persist_result` functions. Original live rows and source dates are retained. It never inserts manually reviewed names, contacts, legal identities or outcomes.

```text
PYTHONPATH=/app SCOUT_NATIONAL_REPLAY_ISOLATED=1 python /scripts/replay-national-benchmark.py --audit /audit --terminal-stop --extractor-version 2026-11-20.7
```

Raw crawler JSON must pass path, indexed compressed/uncompressed size, SHA-256, candidate ID and generation checks. Only original DONE candidates are reprocessed. A missing raw capture uses a uniquely linked frozen structured snapshot for clearly labelled requalification, never a claim of HTML re-extraction. Unresolved linkage remains deferred without a snapshot. Ordinary production identity deduplication applies; mutable company facts update through that pipeline while original frozen run/candidate/snapshot rows remain hash-checked. All HTTP/mail transports are trapped in the replay process, with a resource gate before each company. Historical crawl statistics stay historical; new discovery, requests and website attempts are zero.

`correction-map.json` and `correction-checkpoint.json` bind original live run IDs to derived correction IDs and source/index/checkpoint hashes. Discovery/crawl statistics A–E belong to the original live IDs; current canonical F–N belong to correction IDs. Do not sum a replay as another investigated company. Full frozen original-version datasets/books and corrected datasets remain distinct. If a pre-fix candidate's crawl summary was copied from an earlier qualified office during a same-run company merge, it can be explained only with exact frozen snapshot/candidate linkage and independently hash-verified earlier raw evidence; old metadata and actual raw facts are recorded separately. Qualification always uses the current candidate's authentic raw crawl.

After correction completes, the existing actual contact/pattern workflow accepts `--checkpoint /audit/correction-checkpoint.json`. Final post-generation RQ workbooks and the package must use that explicit mapped cohort. Pre-fix archived books are not silently rewritten or claimed to reproduce the corrected read model.
