# Emails dashboard acceptance

**PASS — 20 November 2026.** The completed dashboard is running at **http://localhost:3100**, under **Emails**. Backend version: `2026-11-20.3`. **No real email was sent and the Microsoft mailbox was not reconnected.** No production crawl, contact synchronization, address generation, blacklist action or export regeneration was performed for this milestone.

## Implemented behavior

Existing drafts, review controls, evidence, contact history, research preview and Excel workflow were retained. The dashboard now defaults to **Published emails** on opening, with search, company grouping, sorting, pagination and additional filters. Each contact has a checkbox; legal-company checkboxes cover all recorded contacts at that company, including contacts hidden by the current filter. Unlinked contacts retain distinct groups and cannot be silently treated as one company.

| View | Meaning |
| --- | --- |
| Published emails | An individual business address with actual retained, dated, named-person publication evidence; a stored origin label or URL alone is insufficient |
| Generated suggestions | Recorded naming-pattern suggestions, explicitly unverified; selects the generated address even when the same person also has a published address |
| Missing emails | No supported published individual address or generated suggestion; generic and unresolved imported mailboxes never substitute for a missing individual address |
| All contacts | Every visible, retained operational contact, including the dedicated historical test contact |
| New contacts | No recorded production outreach or unknown imported-history floor; dedicated self-test identities are excluded |
| Contacted — no reply | Recorded production acceptances without a matched production reply |
| Replied | A human-reply event matched to that person's production outgoing message |
| Blacklisted | Applicable manual company, person or exact-email blocks |
| Unsubscribed | Explicit/inherited shared-mailbox opt-outs, grouped by known legal company |
| 3+ emails sent | A known legal company with at least three production messages across its contacts; separate from each person's limit |
| Failed / invalid | Recorded recipient delivery failures or invalid addresses, with failure evidence retained |
| Needs review | Uncertain publication/identity/role attribution, shared-mailbox conflicts or unreviewed generated suggestions |

Views overlap intentionally. Generated suggestions are excluded from Missing, while an imported address without publication evidence can be both Missing and Needs review. An explicit email block applies to that mailbox; it does not silently become a company-wide or person-wide block.

Desktop contact rows measure **56px** on the actual running page. Company headers, truncation and compact statuses replace the repeated technical-restriction paragraphs. Generate immediately follows E-Mail. Counts distinguish production and test messages; last-contact dates include accepted test activity and are labelled accordingly. Mobile uses contact cards; the actual 390px page has no horizontal overflow. Dashboard metrics can be collapsed.

The contact dialog shows the full person and published role, selected address and Generate value, effective and retained origin, source evidence, pattern examples, restrictions, delivery state, contact/company/test/unknown-history counts, blacklist timestamps and contact history. Company-wide blacklist add/remove events also appear in affected contacts' history. Opening details or selecting a checkbox performs no sending action. Failed detail/view requests clear prior content so another person's evidence cannot remain under a new selection.

## Blacklists and safety

Additive migration **0003** creates `outreach_blacklists`. Company, contact and email scopes use stable company IDs, person identity keys and normalized mailbox keys. Records retain active state, reason, actor, timestamps and audited removal metadata. They are separate from unsubscribe and privacy-suppression records. Manual blocks neither delete research/evidence nor invalidate/remove existing exports. Company blocks survive retained-evidence synchronization; new records sharing an opted-out mailbox inherit effective suppression without merging legal companies or people.

Removing a manual blacklist does not clear an unsubscribe, reply stop, invalid-address stop, privacy suppression or historic count. Existing manual objections have a protected compatibility path. Bulk targets are validated before writes; email scope rejects mixed selections with missing addresses. The UI previews all affected recorded company contacts and refuses a company action without its scope metadata. Only individually selected contacts enter a draft; a company checkbox never implicitly enrols staff for sending.

| Production safeguard | Verified state |
| --- | --- |
| Sender | Paused |
| Emergency stop | Enabled |
| Microsoft mailbox | Disconnected; connection/feedback disabled |
| `OUTREACH_MAILBOX_ACCESS_ENABLED` | `false` |
| `OUTREACH_OUTBOUND_DELIVERY_ENABLED` | `false` |
| `OUTREACH_AUTOMATIC_DELIVERY_ENABLED` | `false` |
| Prospect sending | Disabled |
| Manual/automatic/test delivery | Disabled in the UI and server-side |
| API/worker secret mount | Absent; only the research `/data` volume is mounted |
| Scheduled, queued or started work after deployment | Zero |

The UI displays **Mailbox disconnected — Sending disabled** once above the table. Sender settings are display-only apart from future office hours. The authorized test override remains `bajrams415@gmail.com`, displayed without an activation control. Default office hours remain Monday–Friday, **09:00–17:00 Europe/Berlin**. The dedicated authenticated/CSRF-protected office-hour endpoint validates times/weekdays and saves future metadata only; it never connects, schedules, unpauses, clears emergency stop or changes trusted flags. The production defaults were not edited during validation.

The existing service/provider locks continue to cover manual enqueue, campaign/sender resume, automatic dispatch, schedules, retries, worker recovery, Microsoft Graph and SMTP, including checks immediately before provider handoff. Token refresh, connection tests and feedback polling remain blocked while disconnected. No tenant/app/consent changes were made. Local disconnection does not revoke remote Microsoft sessions or tokens held elsewhere; the prior [mailbox disconnection report](MAILBOX_DISCONNECTION.md) remains applicable. Reconnection or sending requires a new explicit user instruction.

## Quality defects corrected

- Generic/department addresses and publication labels without named source proof are withheld from the individual-email default. Details show effective unknown provenance while preserving historical stored origin.
- Conflicting same-company mailbox claims for different people are marked for review and excluded from individual-publication/pattern learning. Aliases of one stable person remain distinct records without creating a false conflict. Shared websites do not merge legal companies.
- Selecting a generated secondary address now changes its URL, retained evidence, status and review metadata together. A published preferred address's URL or proof cannot be presented as the suggestion's publication.
- Publication links come from the actual named proof rather than stale address metadata. Privacy suppression is applied to copied read models/history/proofs without rewriting retained rows or exposing previously removed phone/email values.
- Date sorting handles missing dates. Exact invalid mailboxes are deduplicated in metrics. Shared-mailbox opt-outs remain visible on subsequent imports.
- Global metrics and company metadata have one authoritative response; filtered view counts have another. Asynchronous failures cannot leave a prior view's publication or another contact's details displayed.

## Actual production results

These are **recorded-contact** metrics, not an exhaustive email audit of every researched company. Research still contains **2,326 companies**; the existing 17 operational contacts represent **nine** known companies plus one unlinked historical self-test contact. No automatic sync was run to increase those totals.

| Metric | Actual count |
| --- | ---: |
| All recorded contacts | 17 |
| Represented legal companies | 9 |
| Represented companies with identified executives | 8 |
| Contacts with published individual professional emails | 4 |
| Contacts with generated suggestions | 1 |
| Missing individual emails view | 12 |
| Represented companies without a supported published individual email | 7 |
| New non-test contacts with no production outreach | 16 |
| Awaiting production reply / matched production replies | 0 / 0 |
| Blacklisted companies / contacts | 0 / 0 |
| Unsubscribed contacts | 1 |
| Contacts at three production messages | 0 |
| Contacts at three test messages | 1 |
| Contacts limited by the combined historical budget | 1 |
| Companies with three production messages | 0 |
| Known invalid email addresses | 0 |
| Needs review | 5 |

The original Gmail contact remains **`sent_count=3`, production count 0, test count 3, do-not-contact true, unsubscribed**, with original timestamp `2026-11-19T15:18:36.841991Z`. Its original matched test reply and all historical events remain. Zero production replies in the dashboard does **not** mean that historical test reply disappeared.

## Tests and observed outcomes

| Check | Actual outcome |
| --- | --- |
| Final full backend suite, including existing extraction, discovery, authentication, outbox, feedback and Excel tests | **441 passed**, 62.97s, zero failures/skips; one existing upstream Starlette/httpx deprecation warning |
| New dashboard acceptance tests included above | **38 cases**, including strict publication, separate counts, shared identity, blacklists, privacy, source selection, office hours and authorization |
| Standalone authentication helper, no network | **25 passed**, 0.38s |
| Authentication PowerShell helper without new authorization | **PASS**; refused before any sign-in or filesystem/provider operation |
| Frontend typecheck | **PASS**, `corepack pnpm typecheck` |
| Frontend production build | **PASS**, `corepack pnpm build`, final 19.6s |
| Final strengthened cold Playwright run | **11 passed**, 1.3 minutes, zero failures/skips |
| Running production browser, read-only | **PASS**, strict default 4/17, 56px rows, 390px no overflow, zero write attempts or rendering errors |
| Original production rows, exports and caches | **PASS**, all preservation checks true |
| Runtime and schema | **PASS**, head `0003`, API/DB/Valkey healthy, web and worker running; frontend/backend HTTP 200 |

The backend command was `python -m pytest -q -p no:cacheprovider --durations=8` with `RUN_INTEGRATION=1`, fresh isolated PostgreSQL/Valkey, read-only current source, no production mounts and an external-network-disabled Docker network. The final project was `companyscout-dashboard-backend-1795171113423`. All 71 checked backend source/test/config files match the frozen tested manifest and both built runtime images. Positive mail tests use mock Graph or a local TLS SMTP simulator, never a real mailbox.

The browser command was:

```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/validate-email-dashboard-browser.ps1 -WebImage companyscout-email-dashboard-web:202611201151 -Port 3102
```

The final browser project was `companyscout-email-dashboard-browser-20261120104223`. It used **39 fictional companies, 43 initial contacts and 12 explicitly simulated historical messages**. The three original-workflow contact additions produced 46 final test contacts; no fixture record/history was removed. The 12 historical message rows retained their SHA-256. All three trusted flags stayed false, sender stayed paused/emergency-stopped, no credential volume was mounted, and provider access had hard-refusal stubs. Actual sends: **zero**. Test services were stopped and their volumes retained.

Browser cases cover all views, pagination/sorting, secondary addresses, generic withholding, individual/company/email and bulk blocks, hidden contacts in company scope, sync persistence, removal preserving opt-outs, company-three/contact-one distinctions, production-zero/test-three history, future-hour persistence without unlocking, checkbox/selection zero-send behavior, simulated 503 recovery, desktop/mobile layouts and the original research/XLSX/public unsubscribe Cancel/Confirm workflows.

Initial validation found a migration test that applied only 0002 and an old publication fixture that supplied only a label/URL. The migration test now applies every additive upgrade while checking the original password hash; the rejection-after-queue fixture now supplies explicit fictional named publication proof. No production standard was weakened. Browser preflight exposed exact-label selector issues and a Windows PowerShell 5 runner incompatibility; the runner now explicitly uses PowerShell 7 and accessible combobox selectors. The final cold runs above supersede those preliminary attempts.

## Data preservation and deployment

Before changing production, a consistent PostgreSQL archive was saved and its archive listing validated: `data/backups/companyscout-before-email-dashboard-20261120.dump` (44,426,470 bytes). The application was idle before the worker was stopped gracefully. Only additive migration 0003 and the required API/worker/web container replacements were performed; PostgreSQL, Valkey and mounted volumes were not recreated, reset, reseeded, deleted or pruned.

Read-only before/after checks match every original row/count/hash across **16 tables**, including 40 accounts/password hashes, 64 runs, 13,680 candidates, 2,326 companies, 8,610 snapshots, 73 export records, 17 contacts, six addresses, three accepted messages and 30 original events. Sender config/data, counters, history and suppression also match. The new manual-blacklist table has zero production rows; no company/contact was blocked on the user's behalf. All **54 existing XLSX files** retained their SHA-256. All **18 discovery-cache files** retained size/timestamp manifests. Existing `.env`, mailbox setup metadata and mailbox-mount override file checksums are unchanged; the override is not active.

The production browser used a temporary application session for an existing configured administrator, kept in memory and revoked afterward. All write API methods were blocked in that browser. It read records, opened details, selected a checkbox and inspected display-only settings; it did not sync, blacklist, save office hours, export, crawl or contact any provider. Final preservation checks were repeated afterward.

Running frontend SHA: `e585ec1f53580b8e0a994e40f880f69983ffa25f4f53f0bd4cd60f1e8466bf05`; API SHA: `b2d1ebe07a73961798b2fd581c74bae5c4e97ce44a04c4a31e1fa50ec6697cbc`; worker SHA: `633c80c8f80f322e945afcdc35584bdb3cf4309c2086e27d0ee79dd9184fd182`.

Artifacts are local and ignored by Git: `data/email-dashboard-20261120/` contains baseline/final preservation reports, frozen source hashes, backend/helper/build logs, production read-only results and browser fixture/safety reports. Frontend logs are `data/email-dashboard-{typecheck,web-build,image-build}.log`.

Screenshots visually inspected:

- [Running desktop dashboard](../data/email-dashboard-20261120/production-desktop.png) and [390px running mobile dashboard](../data/email-dashboard-20261120/production-mobile.png).
- [Running contact dialog](../data/email-dashboard-20261120/production-details.png).
- [Settled fictional desktop fixture](../data/email-dashboard-20261120/browser-20261120104223/screenshots/email-dashboard-desktop.png), [mobile fixture](../data/email-dashboard-20261120/browser-20261120104223/screenshots/email-dashboard-mobile.png) and [fixture details](../data/email-dashboard-20261120/browser-20261120104223/screenshots/email-dashboard-contact-details.png).

## Remaining limits

Public attribution does not establish deliverability, current mailbox ownership, marketing permission or independent register verification. Generated suggestions remain unverified. Stored origin labels without actual named proof remain unresolved. No fresh website enrichment was needed or performed here.

Dashboard totals describe recorded operational contacts; they do not establish complete company/contact coverage. Filtering/pagination uses a batch read model; very large outreach datasets have not been load-tested in this milestone. The dialog presents the latest 200 related history events; older rows remain in PostgreSQL. Existing downloaded workbooks remain immutable snapshots, not live suppression lists.

Office hours are future metadata, not an enabled scheduler. Incoming mailbox feedback is paused while disconnected. The historical reply/unsubscribe tests remain verified, while **live bounce handling remains unverified**. No mailbox tokens were recreated, no paid provider/API/AI service was introduced, and no sending activation is authorized.
