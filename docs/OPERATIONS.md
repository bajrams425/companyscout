# Operations

## Development

```powershell
cd apps/web
corepack pnpm install --frozen-lockfile
corepack pnpm typecheck
corepack pnpm build
```

For a separate frontend dev server, set `BACKEND_URL` to a fixed, trusted API origin before launching Nuxt; Compose keeps the API private. Never accept an upstream URL from browser input. The normal path is the all-container stack.

Admin: `docker compose exec api python -m app.cli create-admin --username yourname`. Password entered interactively, minimum 12 characters. Profiles: `docker compose exec api python -m app.cli seed-profiles`. Geography: `docker compose exec api python -m app.cli bootstrap-geography`. Bootstrap is repeatable and records the official download version, retrieval and SHA256. Before importing a changed product schema, review its official documentation.

Schema: `docker compose run --rm migrate`. The initial Alembic revision creates all declared tables. Add explicit forward migrations when changing deployed schema; do not rely on API startup creating tables.

Inspect `docker compose ps`, `docker compose logs --tail 100 worker api` and the run's exact-configuration panel. Company requests are not logged with contact evidence. Errors are stored in run history. The RQ transport can be reconciled after restart with `docker compose exec api python -m app.cli recover`. Worker startup automatically reconciles saved queued jobs and marks heartbeats older than 90 seconds interrupted. Resume increments the job generation and processes pending candidates only. Cancellation remains “Stopping crawler” until the process is terminated; a queued run cancels immediately.

## Limits and retention

Environment settings supported by the backend: `DISCOVERY_BYTES`, `DISCOVERY_SECONDS`, `DISCOVERY_MEMORY_MB`, `RUN_SECONDS`, `REQUEST_BUDGET`, `COMPANY_SECONDS`, `CACHE_DAYS`, `EXPORT_DAYS`, `OVERTURE_RELEASE`, `CRAWLER_USER_AGENT`. Pass overrides explicitly to both API and worker in a local Compose override. Run-level validated limits are persisted with the exact filters. One worker initially; do not scale workers for throughput without reviewing host-wide rate limits.

`docker compose exec api python -m app.cli cleanup` removes expired regional extracts (14 days), exports (30 days) and sessions. This is an explicit operator retention action: worker startup does not run it. Review the organisation's retention policy and backup needs before scheduling it; no host schedule is installed by this project. Do not invoke cleanup during a preserve-all benchmark. Full HTML exists only in transient crawler output and is removed when the candidate/run process finishes. Persistent company evidence remains until your organisation's retention decision or suppression. Backups need a corresponding retention policy.

Removing a company redacts all its snapshots and raw candidate payloads, records HMAC suppression identifiers, and invalidates server exports. Contact removal redacts current/historical contact values and supporting contexts; fresh data passes the same suppression filter. Extract caches are invalidated as they may include provider contacts. HMAC identifiers prevent accidental reintroduction without retaining deleted raw contact values. Suppression actions are authenticated and have actor/timestamp records. Export regeneration receives a new manifest version. Already downloaded files cannot be revoked. Rotating `SESSION_SECRET` without migrating suppression identifiers would break matching; retain it securely.

## Registry state meanings

- `not_checked`: no registry check performed.
- `details_not_found_on_website`: site examined without published register details; no registry search is implied.
- `published_on_website`: register details extracted from the company's own publication.
- `manually_verified`: authenticated actor recorded one specific checked claim with server timestamp, official URL/document reference and notes; displayed separately from frozen source evidence.
- `conflicting`: recorded conflict; earlier verification audit is retained. Later identity evidence is compared with the checked identity.

Manual checks distinguish identity/registration, status and management. The crawler never writes manual checks or sets manually verified. Do not extend the manual portal link into registry automation.

## Back up and restore

Use `docker compose exec -T db pg_dump -U companyscout -d companyscout -Fc` to produce a custom PostgreSQL backup. With PowerShell, prefer a binary-safe process redirection or write within the container then `docker compose cp db:/tmp/backup.dump ./backup.dump`; older PowerShell text redirection corrupts binary output. Back up the `research_data` volume and encrypted `.env` separately. Valkey is queue transport and uses AOF; PostgreSQL is the research record. Stop worker/API before a coordinated restore. Restore into an empty database with `pg_restore --clean --if-exists`, then run migrations and `app.cli recover`. Test restores before relying on backups.

## Optional TLS, no deployment performed

For later internal server access, place a TLS reverse proxy in front of Nuxt, restrict audience with your network controls, set `APP_ORIGIN` to the exact HTTPS origin, and `COOKIE_SECURE=true` for API/worker. Keep PostgreSQL, Valkey and API private. Configure request body limits and forwarded headers at the proxy; the API does not trust arbitrary client forwarding headers for login throttling. No public server or hosting account is created here.

## Troubleshooting

Missing areas: run bootstrap-geography; do not replace it with external autocomplete. Invalid taxonomy: load official keys and update the saved profile. STAC release unavailable: resume from stored candidates when complete, or create a new run on an available release; no date guessing. Discovery budget exceeded: choose a smaller area, inspect observed metrics, and adjust the administrator's budget intentionally. Blocked/robots/JavaScript websites: keep review status and source explanation; no CAPTCHA or identity rotation. Queue offline: run saved but enqueue failed; restore Valkey and resume. Export unavailable after suppression/expiry: regenerate from run detail; protected endpoints never serve invalidated files.
