# CompanyScout

Local internal company research for Germany. Nuxt 4 + FastAPI + PostgreSQL + RQ/Valkey. Discovers Overture Places and locally imported OpenStreetMap regional data in selected polygons, visits public company websites with a bounded Scrapy crawl, records deterministic evidence, and exports the frozen results to XLSX. Optional reviewed outreach uses your own authenticated mailbox. No paid enrichment API, external AI service or registry scraper.

## Start on Windows / PowerShell

Requires Docker Desktop with Linux containers. Node 24.15+ LTS and pnpm 10.32.1 are needed only for frontend development/browser tests; the Compose build includes them.

```powershell
./scripts/setup.ps1
docker compose up -d --build
docker compose exec api python -m app.cli seed-profiles
docker compose exec api python -m app.cli bootstrap-geography
docker compose exec api python -m app.cli create-admin --username admin
```

Open **http://localhost:3000**. The admin command prompts for a password; there is no default login. The geography download/import may take a few minutes. Missing geography produces a setup message; the explicitly labelled small diagnostic bounding-box mode is also available.

The instance created in this workspace uses **http://localhost:3100**, recorded as `WEB_PORT=3100` in the ignored `.env`, because port 3000 was occupied by another application.

On Linux, copy `.env.example` to `.env`, set `POSTGRES_PASSWORD` and `SESSION_SECRET` to random hexadecimal values (for example `openssl rand -hex 32` and `openssl rand -hex 48`), then use the same Docker commands. Protect `.env` and retain `SESSION_SECRET` in backups: it keys suppression fingerprints. Do not regenerate it for an existing database.

Only the frontend is bound to loopback. Database, queue and API have no published ports. Nothing is pushed or published by these commands.

## Research

Choose a union of states **or** municipalities, any desired business profiles, and explicitly allowed legal forms. Named locations come from the local BKG catalog. A normal run has a 200-candidate limit, 8 pages per company, and a target of 50 qualifying legal companies. Server ceilings are 1,000 candidates and 20 pages; discovery, HTTP, process and run budgets apply independently.

Discovery uses an actually published STAC release, validates the Places v2 schema and official taxonomy, and records source/provider metadata. Candidates without websites remain review records. Office locations, registered addresses, explicit service areas and services are separate fields. A company needs credible identity, an office inside the selected geography, company-site profile evidence and a published allowed legal form to qualify. Unknown values remain unknown. Preview and Excel use identical stored snapshots; current manual register checks are a separate audit history.

The workbook opens with **Kontakte**, **Unternehmen**, **Prüfung erforderlich**, **Quellen** and **Laufdetails**, followed by the compatible legacy company, contact, evidence and licence sheets. Person-level emails require explicit public attribution; a missing personal email stays blank. All scraped values are literal text. The full download is below the ten-record preview.

See [architecture and source policy](docs/ARCHITECTURE.md), [operations](docs/OPERATIONS.md), [validation](docs/VALIDATION.md) and the [implementation checklist](docs/IMPLEMENTATION.md).

The follow-up [discovery diagnosis and controlled validation](docs/DISCOVERY_VALIDATION.md) records every original candidate, real GmbH extraction controls, the bounded Berlin IT-consulting test, field-availability rates, fixes and current limits. Reproduce the controlled runs with `./scripts/validate-discovery.ps1 -Phase control-fixed` and `./scripts/validate-discovery.ps1 -Phase overture`; these perform real website requests within the documented caps.

The [free discovery coverage comparison](docs/COVERAGE_VALIDATION.md) audits the previous 30 unattempted/seven failed websites and compares Overture, OpenStreetMap and Both for Berlin. The filters expose all three implemented sources; authorised CSV import remains available. OSM-only research does not require Overture discovery metadata. Unsupported OSM profile mappings or missing regional data produce specific errors.

Before selecting OpenStreetMap or Both, explicitly import a free regional PBF:

```powershell
docker compose run --rm --no-deps api python -m app.osm_discovery import berlin
```

The Geofabrik region ID selects an official public download; arbitrary URLs are not accepted. Imports are capped at 256 MiB/300 seconds. Berlin is validated; other small regions can be imported explicitly, while large states may exceed these bounds. Update imports deliberately to refresh their pinned timestamp/hash. No German-wide extract or discovery completeness is assumed.

Research keeps a bounded audit pool (Overture: selected discovery cap; OSM: up to 1,000 regional matches). “Maximum candidates” limits processing after conservative deduplication. Missing websites and deferred candidates stay visible in run counters, the paginated candidate audit and the XLSX Discovery candidates sheet. Domain sharing alone never merges companies. Website visits still obey their independent limit.

OSM-derived records retain **© OpenStreetMap contributors**, [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) and Geofabrik provenance. Preserve attribution and applicable share-alike/machine-readable access obligations when distributing derived databases; see the coverage report’s reuse section. This internal application does not publish data externally. Run `./scripts/validate-coverage.ps1` for a new bounded live comparison, or `-Resume` to inspect its saved run IDs without duplicate crawling.

Use `pwsh -File ./scripts/validate-backend.ps1` for backend tests. It creates a fresh PostgreSQL/Valkey project with read-only backend and `/scripts` mounts, random test secrets, delivery locks and an internal-only network. It stops the test services and preserves their volumes; logs and the isolated project name are recorded under `data/backend-tests/`. Retained test resources require explicit operator review and cleanup; the runner never prunes Docker or removes production data. If Docker's default address pools are exhausted, pass an inspected unused aligned private `/28`, for example `-TestSubnet 10.253.207.0/28`. `-SkipBuild` reuses the existing pinned backend image.

The [quality and scale validation](docs/QUALITY_AND_SCALE_VALIDATION.md) independently audits the eight historical Berlin matches and records bounded Berlin/Hamburg/Munich runs. Run details and Excel now show separate general email, telephone, management, published management email, explicit owner and company-site service-evidence metrics, plus missing-field percentages. These measure availability among qualified snapshots; they do not establish deliverability, ownership from management titles, or population-wide accuracy.

Priority combines category/keyword clues, usable company URLs, mapped geography, adapter agreement and exact-ID cached evidence. Its persisted score does not establish qualification. Legal-entity attribution checks keep insurers, Impressum providers and unresolved group subsidiaries out of qualified results. Historical snapshots remain available; a later evidence revalidation is linked explicitly.

`./scripts/validate-quality-scale.ps1` starts the three city experiments sequentially with 200 processed candidates and at most 80 website attempts per city. Hamburg and Oberbayern extracts must be imported first. The internal `-Revalidate` validation mode freezes those completed cohorts and passes only their retained snapshots through current production qualification; missing evidence fails closed and no new crawling is permitted. It creates separate audit runs and preserves original source dates/results. Use `-Revalidate -Resume` to reopen existing correction runs.

Release evidence is documented in [release acceptance](docs/RELEASE_ACCEPTANCE.md). Run details distinguish website-budget deferrals, missing/rejected sites, access failures and evidence review. A not-assessed candidate has no company-validation verdict. Contact metrics distinguish explicitly titled directors, representation/management, explicit owners and their published email addresses; management does not prove ownership. Unknown Excel fields are blank and the Companies sheet always contains qualified snapshots only.

`./scripts/validate-release.ps1` starts one real Berlin Both-source validation with at most 500 processed candidates, 200 website attempts and six pages per site, using normal cache and safety policies. It refuses an existing checkpoint or another active research job; `-Resume` reopens the saved run without starting duplicate research. Internal `-Revalidate` corrects a completed frozen cohort through production qualification with zero new requests; `-Revalidate -Resume` reopens that correction. Source snapshots and original collection dates remain intact. This is an explicit experiment, not an installed daily schedule. An [optional offline CSV/XLSX benchmark](docs/BENCHMARK.md) accepts authorised exports from another crawler without accessing that platform; absent input leaves the business comparison pending.

The [PolePosition real-company validation](docs/POLEPOSITION_VALIDATION.md) distinguishes successful extraction on an accessible related site from primary-domain access failure, contradictory cross-domain publications, Overture budget selection and the unavailable Hannover OSM extract. Generic parsing/merge fixes preserve source-specific name/address claims and contact evidence rather than silently choosing a legal entity. No company-specific production rule is used.

The subsequent [discovery optimisation](docs/DISCOVERY_OPTIMISATION.md) records the ranking audit, frozen-cohort comparisons, real continuation batches and Hannover OSM availability. Completed runs with unprocessed candidates offer **Continue saved candidates**, with an explicit additional website budget. Discovery data, ordering, completed validations, source dates and cumulative request limits are retained. Budget deferrals stay in the candidate audit instead of becoming failed company validations. Retry remains available for stopped incomplete checkpoints.

Large regions require an explicit administrator preparation step, separate from ordinary research. With at least 4 GiB free disk and sufficient memory, cache a Geofabrik regional download (768 MiB maximum) and create a municipal extract:

```powershell
docker compose -f docker-compose.yml -f infra/compose.osm.yml run --rm --no-deps -T api python -m app.osm_regional niedersachsen municipality:032410001001
```

This operation uses one CPU, a 4 GiB container, a 3 GiB Osmium process ceiling and explicit download/time/disk budgets. It validates the published checksum, SHA-256, PBF structure and city references. The regional file is cached outside the search catalog; all office-tagged records and their references are filtered before a smart municipal cut. Only the small city file is used by the supported office-based OSM profiles. Repeating the command validates and reuses both caches without downloading the PBF again; `--refresh` deliberately updates the pinned source. The normal 256 MiB discovery/import limit remains unchanged. These extracts do not contain all business types, and no complete company coverage is claimed.

`./scripts/validate-discovery-optimisation.ps1` performs the documented, sequential live Hannover experiment using saved checkpoints and cumulative budgets. It requires the read-only frozen-cohort audit artifact and the prepared city extract. It does not schedule daily crawling or use a company name/domain as a discovery filter.

The [profile-filter diagnosis](docs/PROFILE_FILTER_DIAGNOSIS.md) explains why a marketing-agency record is outside the narrow **Marketing consulting** category. **Marketing agencies & services** and **Process automation & IT consulting** are separate, explicit choices installed by the idempotent `seed-profiles` command; existing profiles and saved runs are preserved. Profile cards show readable category names and exact keys. For wider combined searches, retain a larger candidate pool while keeping a smaller website-attempt budget. Changing profiles requires a new search; continuation preserves the original discovery filters. The shared decorative sidebar note was removed without changing evidence collection or source attribution.

The [executive contacts and export validation](docs/EXECUTIVE_CONTACTS_AND_EXPORT.md) documents named leadership, exact published roles, individual email attribution, bounded PDF/vCard support and the German workbook layout. Company details separate **Decision-Makers** from general company contacts. Run metrics and optional preview filters distinguish named management, publicly attributed work emails and missing contacts without changing company qualification. Public attribution does not establish deliverability or marketing consent. Historical snapshots are presented conservatively; a fresh permitted crawl is required to collect newly supported pages.

The [60-company executive-contact quality audit](docs/EXECUTIVE_CONTACT_QUALITY.md) records a contact-blind Berlin/Hannover/Hamburg sample, source-first manual review, 12 bounded website follow-ups, identical-page old/new extraction comparisons and the real XLSX/dashboard checks. Exact roles and dated named-email proofs drive management metrics; procuration, representatives, owners, generic inboxes and unverified suggestions remain distinct. The report lists unresolved historical identity/attribution gaps rather than certifying every old qualified snapshot. Its audit workbook was generated in an isolated copy; existing research and operational contacts/counters were preserved. This installation remains mailbox-disconnected with every sending lock active.

The [60-company decision-maker discovery validation](docs/DECISION_MAKER_DISCOVERY.md) expands evidence-bound P1 leadership, P2 department heads and P3 relevant professionals, with configurable profile relevance, separate published emails and unverified suggestions, Contacts filters and the real styled XLSX. It records identical-source versus extra-retained-source results, manual accuracy limits, dashboard/export scopes and preservation checks. The mailbox remains disconnected and all delivery locked.

The [email suggestions and outreach guide](docs/EMAIL_GENERATION_AND_OUTREACH.md) documents the optional Outreach workspace. **Generate** follows E-Mail in the contact table/workbook: true means a pattern suggestion, false requires directly published association evidence, and empty means no address or unresolved/user-provided provenance. Suggestions remain separate from research facts and require attribution review and a recorded permission basis. PostgreSQL stores installation-wide accepted-send history, reservations, opt-outs and the three-message ceiling. Sending starts paused, with prospect sending disabled. Microsoft 365/GoDaddy uses interactive OAuth and encrypted local tokens; no mailbox password belongs in chat, exports or Git. Public campaigns also require a separately configured HTTPS opt-out endpoint and incoming feedback monitoring. No public deployment is performed automatically.

The workspace is now labelled **Emails**. Its [dashboard acceptance report](docs/EMAIL_DASHBOARD_ACCEPTANCE.md) covers strict published-email defaults, company/contact/email blacklists, separate production/test history, compact responsive results and future-only office hours. **This installation remains mailbox-disconnected and sending-disabled**, with sender paused, emergency stop enabled and all trusted delivery gates off. Neither the dashboard nor office-hour settings reconnects or activates delivery.

The [20 November national benchmark](docs/NATIONAL_BENCHMARK_2026.md) records the actual two-hour experiment across 43 municipalities and all 16 states, original versus corrected observations, source-first accuracy checks, resource limits and partitioned authenticated Excel exports. The [final release acceptance](docs/FINAL_RELEASE_ACCEPTANCE.md) separates functional checks from the unmet 22,413-company objective and the pending matched Dropcontact comparison. Its retained STOP/deadline must not be cleared or resumed automatically; this benchmark does not enable outreach.

The [focused email origin and quality audit](docs/EMAIL_ORIGIN_AND_QUALITY_AUDIT.md) reviews the 20 published national-cohort addresses using retained evidence, bounded public-source checks and DNS only. It distinguishes named public attribution, same-publisher corroboration, generated suggestions and provider-reported checking. No mailbox verification, SMTP probe, generation request or real email was performed; all delivery controls remain disabled.
