# Actual validation — 2026-10-29

The later [discovery diagnosis and controlled validation](DISCOVERY_VALIDATION.md) supplements this original milestone report with candidate-level causes, extraction repairs, real-company controls and the controlled city reruns. The original zero-result smoke snapshots below remain unchanged.

## Verified environment and commands

For the current suite, use the fresh isolated PowerShell7 runner documented in README: `pwsh -File scripts/validate-backend.ps1` (optionally `-TestSubnet` with an inspected unused private `/28`). It mounts backend source and `scripts` read-only, including the national-controller/manual-audit fixtures, and stops services without deleting volumes. Logs record the retained test project for later explicit operator cleanup. The commands and counts below describe the original October29 milestone; they are not current full-suite results or permission to run tests against an existing research database.

Python 3.12.13, Node 24.15.0, Nuxt 4.6.3, Vue 3.5.44, pnpm 10.32.1. Docker Desktop Linux containers. The application stack uses PostgreSQL 17.11, Valkey 8.1.11, RQ 3.0.0 and redis-py 8.1.0 together.

Executed:

```powershell
# Frontend (from apps/web)
corepack pnpm install --frozen-lockfile
corepack pnpm typecheck
corepack pnpm build
corepack pnpm exec playwright install chromium

# Backend, real PostgreSQL + Valkey. The test owns a unique queue.
docker compose run --rm --no-deps -e RUN_INTEGRATION=1 -v "${PWD}/services/backend:/app:ro" api python -m pytest -q -p no:cacheprovider

# Explicit fixture browser environment, isolated database/volumes/project
./scripts/validate-browser.ps1 -Port 3101

# Explicit real-data smoke; no fixture transport
./scripts/validate-live.ps1
```

Nuxt production build and TypeScript check passed. The backend suite passed **32 tests**, including a real RQ process that dequeued JSON jobs from Valkey, persisted PostgreSQL snapshots and generated an XLSX. Tests cover legal forms and role distinctions, generic versus person-specific contact association, missing website evidence, profile exclusions, identity mismatches/shared domains, real Parquet v2 parsing with missing optional fields, source timestamps, spatial row-group pruning, CRS/union/boundary cases, SSRF URL/DNS/numeric connection binding and redirect restrictions, robots failures, literal spreadsheet cells and leading zeroes, session/CSRF/authenticated downloads, manual audit recording, suppression/invalidation/regeneration, frozen snapshots after current-company changes, process cancellation and stale heartbeat detection, resume/checkpoints and multiple offices without duplicate legal-company results. The frozen initial Alembic revision was also applied to an empty isolated PostgreSQL schema, compared against the application metadata, and downgraded successfully.

One upstream warning remains: FastAPI's Starlette TestClient currently deprecates its httpx test transport in favour of httpx2. Runtime httpx use is unaffected. No tests depend on fabricated “live” records.

The Playwright Chromium browser test passed. It signed in, selected real UI filters, submitted a run, observed progress, opened the qualified fixture preview, inspected evidence, recorded a manual audit entry and downloaded an XLSX with a valid ZIP header. It also captured desktop/mobile pages and verified the mobile page had no horizontal overflow or browser exceptions. That run used an explicitly labelled OFFLINE TEST fixture worker on the separate `companyscout-test` stack. Production has no flag to allow private-network crawling or inject fixture results. Browser screenshots are local ignored artifacts under `apps/web/test-results/`.

## Real geography import

The importer fetched the current BKG product-page link and imported **10,955** state/municipality records, including 16 states. Product date: **01.01.2026**. Declared source CRS: **EPSG:25832**, transformed to WGS84. Archive SHA256: `6b096eb4862b4eafda9294e425fb5a6d0e7773eb5815a4d4edc78b639ec2728f`. Text administrative IDs, district/state disambiguation, multipolygon geometry, GF=4 selection and attribution are stored. The live GeoPackage includes view and non-spatial table names that overlap base layer suffixes; the importer now selects physical polygon layers explicitly. Re-import replaces the current catalog while run configuration retains its original polygon/source snapshot.

## Strictly bounded live Overture smoke

Run ID: `4447bf62-c80c-46a8-a1f3-ef98599f7d65`. Small Berlin Mitte diagnostic polygon: west 13.36, south 52.49, east 13.43, north 52.55. Release resolved through official STAC: **2026-10-21.0**. All four validated consulting profiles selected; seven legal forms allowed. Limits: **10 candidates, five website attempts, three pages per website**.

| Observation | Actual result |
|---|---:|
| Candidates discovered / processed | 10 / 10 |
| Website attempts | 5 |
| Websites returning pages | 3 |
| Failed website attempts | 2 |
| Candidates without supplied website | 5 |
| Pages collected | 9 |
| Qualifying legal companies | **0** |
| Needs review | 9 |
| Excluded (source reports permanently closed) | 1 |
| STAC assets / overlapping row groups | 1 / 1 |
| Parquet bytes downloaded | 4,544,744 |
| Parquet Range requests | 6 |
| Discovery duration | 3.25 seconds |
| Export | HTTP 200, 27,177 bytes, valid ZIP/XLSX header |

The downloaded live workbook was also opened and checked for ZIP CRC integrity, all six worksheet XML files, and absence of spreadsheet formulas: Companies 0 rows, Contacts 8, Sources 40, Run details 10, Licences and notices 27, Needs review 9 (excluding headers).

Three sites returned three pages each; one site failed robots redirects and one connection failed because the selected IP was unreachable. The transport now prefers a validated IPv4 answer when available; it still validates every answer and never relaxes public-network restrictions. The byte/request totals above are the originally observed run. Failed-connection request counting was subsequently corrected, so the original 18-request aggregate undercounts one failed connection attempt; it is not reported as an exact total.

The query was investigated because it produced no qualifying companies. Saved records' primary taxonomy keys were `business_consulting`, `it_consultant` and `b2b_marketing_consultant`, with correct v2 hierarchies, so this was not a successful-empty schema failure. Discovery returned real records; some were weak/noisy categories (including a trampoline-directory business), half had no supplied website, and the fetched websites lacked sufficient selected consulting-service/legal-identity evidence. A brand/operator mismatch remained reviewable rather than being accepted. The sample therefore demonstrates bounded discovery/crawling/export and **does not demonstrate strong qualifying-company yield**. Broader region/profile research may have different coverage; no claim of completeness is made.

The live test exposed “Amtsgericht Berlin, AG …” being parsed as an AG company name on one review record. The parser now excludes register-court/register-number lines from legal identity extraction and has a regression test. The original historical smoke snapshot/workbook is retained as collected; it was a review record, not a qualified company. The live crawl was not expanded beyond its five-site limit to manufacture a positive result. Ignored local reports: `data/live-smoke.json` and `data/live-smoke.xlsx`.

## Remaining limits

- Deterministic extraction is conservative and cannot establish every legal identity, person role, ownership relationship or direct contact from arbitrary layouts. Missing/ambiguous facts stay unknown/reviewable. Parsing is not independent verification; reviewers must inspect evidence.
- JavaScript rendering is disabled. CAPTCHA, login barriers, robots restrictions, cross-site redirects and network failures remain unavailable/review cases.
- Imported CSV coordinates alone do not establish a physical office. Published office locality/region or address corroboration is required; duplicate locality names without disambiguating region remain reviewable.
- Generalised VG250 boundaries and incomplete/noisy Overture categories limit precision and coverage. No automatic registry verification, deliverability validation or marketing-consent inference exists.
- This is a tested local implementation, not a production-readiness certification. No public deployment, long-duration load test, penetration test or external backup/restore drill was performed. Backup/restore procedures are documented for the operator.

## Re-run safely

The normal stack is currently on **http://localhost:3100** because another local application used port 3000. `.env` contains the selected `WEB_PORT`. Create your own persistent login with `docker compose exec api python -m app.cli create-admin --username admin`; automated validation used random, non-default passwords held only during the validation process.

The browser-test script creates a separate `companyscout-test` project on port 3101 with its own volumes and fixture worker. Stop it afterwards with `docker compose -p companyscout-test -f docker-compose.yml -f infra/compose.test.yml stop`. Do not start that fixture worker in the normal application project. Stop the normal worker before running an infrastructure test against its queue if adapting tests; the supplied integration test uses a unique queue name to avoid consuming live work.
