# Temporary mailbox disconnection

Completed **20 November 2026**, at the user's explicit request. Current UI status: **Mailbox disconnected — Sending disabled**. Application: **http://localhost:3100**. No real email was sent, no new crawl started, and no Microsoft sign-in, reconnection or provider submission was performed during this task.

The direct eight-point disconnection request governs this change. The attached broader dashboard/blacklist addendum was inspected; unrelated dashboard features were not added.

## Operational safeguards

| Control | Verified state |
| --- | --- |
| Persisted sender | `paused=true`, `emergency_stop=true`, `mailbox_disconnected=true` |
| Trusted mailbox access | `OUTREACH_MAILBOX_ACCESS_ENABLED=false` |
| Trusted outbound delivery | `OUTREACH_OUTBOUND_DELIVERY_ENABLED=false` |
| Trusted automatic delivery | `OUTREACH_AUTOMATIC_DELIVERY_ENABLED=false` |
| Prospect sending | `OUTREACH_ENABLE_PROSPECTS=false` |
| Provider connection/feedback | Unverified/disconnected; no token refresh, mailbox reads or scheduled feedback polling while disconnected |
| Executable outbox and RQ work | Zero queued/deferred/submitting/unknown messages; zero queued/started/scheduled RQ jobs at deployment |
| Live test history | Three accepted messages retained; test contact remains unsubscribed with `sent_count=3` |

The trusted controls default off in backend settings, Compose and `.env.example`; the active local `.env` explicitly sets all four flags above to false. They cannot be enabled through sender settings, request payloads or a frozen message. Missing/legacy persisted connection state fails closed. Even changing the prospect flag or clearing a pause would not bypass the provider-boundary lock. The UI has no reconnect/unlock action.

The service gate rejects manual enqueue and sender/campaign resume. Dispatch, delayed scheduling, retry delivery and worker recovery also check it. The final production `submit_message`, private Graph and SMTP submission functions check the trusted outbound gate before provider work and immediately before Graph `sendMail` or SMTP message DATA. Separate mailbox-access checks block authentication/refresh, Graph clients, SMTP/IMAP connection and feedback reads in the current disconnected state. Read-only mailbox access is a separate gate so a future expressly authorized feedback-only connection need not enable outgoing delivery.

When locked, existing queued/deferred records with no acceptance are marked cancelled and their reservations released; their frozen payload/history is retained. Stale submissions remain unknown and reserved, without automatic retry. Accepted records are untouched. Cancelled work cannot automatically drain after a future unlock: a new reviewed draft is required. In this installation there were **no unsent messages to cancel**. The one pending feedback job was cancelled with its RQ record retained.

## Credential disconnection and preservation

Before modifying runtime processes, the database/outbox and RQ queue were checked and were idle. The worker was stopped gracefully; the API was recreated without `infra/compose.mail.yml`. The encrypted Microsoft token file `/run/companyscout-mail-secrets/microsoft.enc` was removed from the existing external secret volume by an exact-path operation in a network-disabled one-off container. No replacement credential was generated or copied. Final read-only volume inspection found only `encryption.key` and `microsoft.enc.lock`; no Microsoft/SMTP/IMAP credential or atomic temporary credential files remained.

The existing volume and encryption key were preserved. API and worker were subsequently recreated with the tested code using **base Compose only**, and their only data mount is `/data`; neither has the mailbox-secret volume mounted. Replacing both application processes also ends any previously decrypted in-process tokens. PostgreSQL, Valkey and their volumes were not recreated, reset, reseeded or pruned. The worker is running again for ordinary research/export work, with outgoing delivery locked.

The Microsoft Entra registration was **not deleted or changed**. The original nonsecret sender settings were compared byte-for-byte as JSON values and retained: From address, tenant/client IDs, dedicated feedback-folder ID, transport, limits and unsubscribe settings. Ignored `data/mailbox-setup/configuration.json` records the disconnected state without credentials. `scripts/connect-mailbox.ps1` and its Python helper now refuse authentication by default, before filesystem/provider work; an explicit new-authorization switch is an operator acknowledgement, not an alternative to the user's required new instruction. It never enables sending.

**Local deletion is not Microsoft-side revocation.** No remote token/consent/session revocation was performed. Already issued Microsoft access/refresh tokens copied elsewhere, separate browser sessions or provider-side consent may remain valid until Microsoft expires or revokes them. Their present validity was not tested because that would require mailbox authentication. This application cannot use its removed token file or access the secret volume. No forensic secure-erasure or tenant-wide logout is claimed.

Preservation verification used a read-only transaction against the saved pre-change baseline. All original rows and aggregate hashes matched across 14 tables: accounts, runs, discovery candidates, companies, snapshots, export records, profiles, areas, outreach contacts/addresses/campaigns/messages/events and suppression records. Specifically, 40 users, 64 runs, 13,680 candidates, 2,326 companies, 8,610 snapshots, 73 export records, 17 contacts, six addresses and all three accepted messages remain. All **29 original events** matched; exactly one new `mailbox_disconnected` audit event was added. Existing blacklist/contact suppression, the correlated reply event and original unsubscribe timestamp `2026-11-19T15:18:36.841991Z` remain. Every one of the **54 existing XLSX files** retained its SHA-256. Cached discovery data remains on the unchanged research volume.

Baseline and after reports are in ignored `data/mailbox-disconnection-20261120/preservation-{before,after}.json`. This verification did not reset accounts, counters, settings, evidence, blacklists or historical exports. Historical live bounce handling remains **unverified**; the already verified reply/unsubscribe tests remain historical facts.

## Validation executed

| Validation | Actual outcome |
| --- | --- |
| Full backend suite, including existing Excel/export tests and 24 new disconnect regressions | **403 passed**, 54.77s; one existing upstream Starlette/httpx deprecation warning |
| Focused transport, flow, local TLS/RQ, feedback and lock tests | **91 passed**, 29.90s, before the final three additional boundary-revocation cases; those three are included in the 403-test final run |
| Standalone OAuth helper, network-disabled container | **25 passed**, final repeat 0.48s; no sign-in started |
| PowerShell helper parser and invocation without new-authorization switch | **PASS**; refused before any Docker/sign-in operation |
| Nuxt typecheck | **PASS**, `corepack pnpm typecheck` |
| Nuxt production build | **PASS**, `corepack pnpm build`, 21.6s |
| Full isolated Playwright suite, including research/XLSX and unsubscribe workflow | **7 passed**, 54.6s |
| Responsive UI | Actual 390px screenshot inspected; banner readable and disabled controls fit |
| Production health, mounts, image and preservation | **PASS**; frontend/backend HTTP 200, API/DB/Valkey healthy, worker running, no mailbox mount, tested frontend image deployed, all baseline checks true |
| Authenticated production browser, read-only | **PASS**; exact banner displayed, Resume sender disabled, authenticated status HTTP 200 with all gates false; zero mutation attempts |

Backend command: `python -m pytest -q -p no:cacheprovider`, `RUN_INTEGRATION=1`, using fresh isolated PostgreSQL/Valkey, a Docker network with external access disabled, read-only current backend source and no production secret mounts. New tests cover all real provider entry points, forged payloads, service enqueue/resume, automatic scheduling/recovery/retry, old queued work, unknown reservations, accepted counts, opt-out preservation, read-only feedback separation, and lock revocation immediately before SMTP/Graph handoff. Positive transport tests explicitly opt in only within isolated fixtures using mock Graph or local TLS SMTP; they do not change application defaults or call real providers.

Browser tests used a separate database, offline research fixtures, random temporary test credentials and all three trusted gates false. They assert zero delivery-action POSTs, the exact persistent status, disabled queue/resume/connection/self-test controls, usable drafts/previews and preserved unsubscribe Cancel/Confirm behavior. Test services were stopped with their volumes retained.

The additional production browser check denied all non-read API methods at the browser routing layer. It used a five-minute application session for an existing configured administrator, kept only in memory and explicitly revoked afterward; existing accounts/passwords/sessions were unchanged. The actual rendered production screenshot was inspected. Final preservation checks were repeated afterward and remained true.

Logs: `data/mailbox-disconnection-20261120/{backend-full.log,backend-result.json,backend-image.log,helper-tests.log,production-ui.json,production-disconnected.png}`, `data/mailbox-disconnect-fixture-validation/three-flag-focused-final.log`, `data/mailbox-disconnect-{typecheck,web-build}.log`, and `data/mailbox-disconnect-validation/browser-20261120091251/`. Tested/running frontend image SHA: `879312824556722d24675546aca24901303d9edcdb163923ef61c78fd13cf537`.

**No reconnection or reactivation is authorized by the earlier mailbox permissions. A new explicit user instruction is required.**
