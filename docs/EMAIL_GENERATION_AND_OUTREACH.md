# Email suggestions and controlled outreach

**Current operational state — 20 November 2026: Mailbox disconnected — Sending disabled.** The user explicitly withdrew the earlier connection/sending authorization. Microsoft tokens were removed locally, the mailbox-secret volume is no longer mounted in API/worker, and all three trusted mailbox/delivery gates are off. Keep the sender paused and emergency stop enabled. Earlier setup/live-test sections below are historical; do not follow their reconnection/mount instructions without a **new explicit user instruction**. See [MAILBOX_DISCONNECTION.md](MAILBOX_DISCONNECTION.md) for tested safeguards and preservation checks.

The completed **Emails** dashboard is documented in [EMAIL_DASHBOARD_ACCEPTANCE.md](EMAIL_DASHBOARD_ACCEPTANCE.md): strict published-address default, reversible manual blacklists, separate production/test counters, compact rows and future-only office hours. All delivery remains disabled.

Implementation record: **19 November 2026, Europe/Berlin**. This milestone explicitly permits labelled business-email suggestions. It does not change company qualification or turn generated addresses into published facts. Earlier validations remain historical records of their original requirements and outcomes.

The implementation is free and self-hosted, using the existing PostgreSQL, Valkey/RQ, FastAPI, Nuxt and mailbox infrastructure. It adds no enrichment subscription, external AI model, paid delivery API or discovery provider. The user's existing mailbox/provider fees remain separate from CompanyScout.

## Data model and compatibility

Additive Alembic migration `0002_outreach.py` creates separate contacts, addresses, sender settings, campaigns, message ledger and event tables. Frozen research snapshots, source evidence, accounts and existing research jobs are not rewritten to add guesses, permission claims or mutable sending counters. Outreach records are explicitly synced from retained research contacts. There is no blanket migration from historical email to published origin.

Each person can have multiple addresses, each with its own provenance, kind, review state and evidence. Original addresses remain stored; comparison keys do not remove mailbox dots or plus suffixes. Stable person/company identity and an installation-wide shared-address budget prevent new runs, campaigns, sender changes or alternate addresses from restarting a person's sequence. People sharing a mailbox share its send budget without being merged into one person.

| Origin | Generate | Meaning |
| --- | --- | --- |
| `published` | `false` | A source directly publishes and associates this address with the person. URL and collection date are required. |
| `generated_pattern` | `true` | An explainable naming-pattern suggestion, not directly published for that person. |
| `user_provided` | empty | Supplied by a user; publication/generation is not assumed. |
| `unknown` or no address | empty | Missing or unresolved provenance, including uncertain legacy records. |

Email kind is separately recorded as individual business, general company or department. Publication, technical validation, delivery, marketing permission and manual review are separate concepts. A reviewed suggestion retains Generate=true. A later actual person-email publication can promote its current origin to published while retaining generation and promotion events. No field claims mailbox ownership, successful delivery or marketing permission merely from Generate=false.

## Deterministic suggestions and evidence

`app/email_suggestions.py` learns only supported patterns observed on directly attributed named-person emails at the same evidenced company and email domain. Its output retains the pattern, distinct supporting people, examples, source URLs, dates, transformations, conflicts, withheld alternatives and review reasons. Repeated pages for the same person do not increase independent support. A single valid example is labelled low evidence; consistent distinct examples strengthen support without an invented numerical probability.

Company-affiliation evidence is required for the target and examples. Generic/department aliases, external agencies, customers, testimonials, former employees, unrelated group companies and unsupported legacy email assignments cannot teach a person pattern. Ambiguous domains, transformations, names, collisions and conflicting patterns withhold a preferred suggestion. Existing published individual addresses remain preferred; suppression takes precedence. There is no SMTP recipient enumeration, catch-all probing, address-variation test sending or guessed deliverability score.

Existing bounded company-page, leadership/press, PDF and vCard extraction remains the source collection pipeline, with its robots, SSRF, document, host and request restrictions. A manual role-check record stores the source reference, check date, notes and current/former/uncertain outcome. This is a human claim with provenance, not automated LinkedIn access or independent register verification. Company-published professional-profile references can be reviewed manually; no account cookies, browser extension, login bypass or new unrestricted professional-profile crawler was introduced.

## Counts, eligibility and the durable outbox

`app/outreach.py` keeps the operational state in PostgreSQL. `sent_count` counts accepted submissions plus deliberately imported external history. Zero is labelled **No sends recorded in CompanyScout**; it is not a claim about messages sent elsewhere. Explicit history imports retain provenance and cannot lower an existing count.

Queued messages, previews, connection tests, rejected submissions and opt-outs do not increment accepted count. A later bounce does not erase a previously accepted send. Do-not-contact, reason code/reason, stop time, delivery status, diagnostics, last send and next eligible time remain independent fields. At three accepted sends, eligibility explains **Maximum 3 emails reached**. No fourth-send marker is invented.

The default ordinary follow-up interval is seven days, configurable in sender settings, with at most three messages overall. Eligible zero-send contacts are prioritised before one- and two-send contacts. A known human reply stops follow-ups for review; auto-replies and bounces remain separate. Ordinary promotional sending requires a recorded express-consent basis or documented applicable existing-customer exception, separate address-attribution review where needed, and all other safety checks. Public availability, generated syntax, an opt-out footer and a three-message cap are not permission. Prospect sending is disabled by default.

The outbox freezes reviewed sender configuration, recipient, subject/body, template version, Message-ID and unsubscribe link. Preview tokens bind enqueueing to server-retained reviewed content. A database lock and durable reservations enforce the cap across accepted, in-flight and uncertain messages. Repeated jobs/HTTP requests cannot create another logical campaign-step message or increment acceptance twice. Eligibility, objections, sender identity, timing, allowlist and budgets are checked again before transport submission.

Draft, queued and deferred messages can be explicitly cancelled before provider handoff; their frozen history remains. A changed sender configuration or sequence cannot silently rewrite an old queued message. A replacement requires a new reviewed draft. Unknown outcomes require reconciliation rather than an ordinary cancel/retry button.

SMTP acceptance requires the final successful message-submission response; RCPT acceptance alone is insufficient. API acceptance is also distinct from inbox delivery. A lost response after submission is held as `unknown_outcome` with its reservation. It is never blindly retried. An administrator can reconcile an uncertain submission using provider evidence; recording a reconciliation does not automatically submit a retry. Transient failures have bounded backoff. Sender authentication, policy and quota failures pause sending rather than marking every recipient invalid.

## Mailbox transport, feedback and secure setup

`app/mail_transport.py` implements certificate-verified SMTP/STARTTLS and Microsoft Graph delegated OAuth, behind the same final recipient/sender boundary. No unrelated mailbox is substituted after authentication failure. Credentials and refreshed tokens are encrypted in local files, with a separate encryption key outside the database/repository. Secret values are excluded from sender settings, fixtures, workbook fields and logs. `OUTREACH_ADMIN_USERS` restricts operational changes and mailbox administration; reader accounts retain appropriate contact/history access.

The requested sender is `b.sherifi@digitaldiamonds.agency`; the only authorised real-test recipient is `bajrams415@gmail.com`. The reported mailbox provider is GoDaddy/Microsoft 365. This does not by itself establish tenant consent, approved Graph access or a working SMTP authentication method.

For Microsoft 365 setup:

1. Obtain the non-secret tenant ID/domain and an approved Entra public-client application ID supporting delegated device authentication. Required scopes are `User.Read`, `Mail.Send`, `Mail.Read` and `offline_access`. Tenant/GoDaddy administrator policy may require consent or may disallow this flow.
2. When ready for interactive authentication, run `./scripts/connect-mailbox.ps1 -ClientId '<Entra public-client app ID>' -Tenant '<tenant ID/domain>'`. Sign in through Microsoft's displayed verification page as the authorised mailbox. Do not paste a password or token into chat. This helper authenticates only; it sends no messages.
3. The helper provisions the external named volume `companyscout_mail_secrets`, owner-restricted key material and encrypted `microsoft.enc`. `infra/compose.mail.yml` mounts it for the API/worker at `/run/companyscout-mail-secrets`. Incorporating the mount into the running stack is a separate operational rollout step; do not reset application volumes.
4. Enter matching non-secret tenant/client IDs and a dedicated Graph feedback-folder ID in **Outreach → Sender settings**. For provider-supported SMTP/IMAP, configure the real TLS endpoints and usernames and provision corresponding encrypted local credentials; unsupported authentication must remain disconnected.
5. Run the explicit no-message sender connection test and the dedicated feedback connection check. Review their actual results before explicitly resuming the sender. Changing settings pauses sending and requires retesting; clearing an emergency stop also leaves the sender paused.

Incoming processing is restricted to the configured feedback folder and bounded DSN/reply metadata. Message-ID/envelope-recipient correlation is required before changing this application's message/contact state. An untrusted generic IMAP/Graph DSN is not accepted as authoritative merely because it contains a familiar recipient or ID; ambiguous/unverified notifications require review. Reliable provider verification is needed for automatic permanent-failure suppression. Unrelated mailbox contents are not crawled or exported. A feedback connection alone does not prove that a real matched bounce/reply event has been observed.

For a matched ambiguous notification with invalid-recipient status `5.1.1`, `5.1.3` or `5.1.6`, contact history offers an explicit provider-review form. An administrator must supply the provider evidence reference and notes before confirming an invalid recipient. The idempotent confirmation records `invalid_email` / **Email does not work** and stops future sending while preserving accepted count. Unmatched notifications and other status codes cannot use this route; opening the form makes no change.

Definite invalid-recipient evidence records `invalid_email` and **Email does not work**, stopping the address and person's sequence without trying another guess. Temporary delays/full mailboxes, bare 550 policy errors, authentication failures, auto-replies and unclear outcomes are classified separately. Provider-specific evidence and real incoming-event validation remain material acceptance requirements.

## Unsubscribe and endpoint scope

Every rendered outreach message contains the visible **Unsubscribe / Stop sending offers** HTML button and a plain-text link. `/unsubscribe/{opaque-token}` is a minimal public page, separate from the research dashboard. It exposes no email address, login form, tracking pixel or third-party asset. Opening it performs a side-effect-free GET. Only the explicit confirmation POST records installation-wide suppression, preserves accepted count and cancels pending follow-ups. Repeated confirmations are idempotent. New runs, campaigns, imports and senders cannot override the durable objection.

Localhost links work only on the computer running the app and are acceptable solely for the explicitly authorised local self-test. Public campaigns require a configured recipient-reachable HTTPS origin and reviewed endpoint readiness. No public tunnel or deployment is started by the UI. Already-submitted messages cannot be recalled; a last-moment unsubscribe/provider-handoff race is reported honestly.

RFC 8058 uses a separate direct POST endpoint, `/api/outreach/one-click/{token}`, with the required body. The visible GET/confirmation body link is not one-click. One-click headers remain disabled until public HTTPS, endpoint readiness and required DKIM/header signing are verified and explicitly enabled. An unverified setup must not advertise the headers.

## Interface and workbook

The existing Nuxt application adds **Outreach**, with **Contacts & evidence**, **Campaigns & history** and **Sender settings**. Research filters, source provenance, ten-result preview and company qualification remain available. The contact table places **Generate** immediately after **E-Mail**. Filters cover origin, kind, accepted count, current eligibility/block state and reason. Address review shows observed patterns/examples, conflicts, separate permission, dated manual role checks, prior-history import and multiple supplied addresses.

Draft/recipient previews show exclusions and reasons before any queue action. The user must explicitly review recipients/content/basis and queue a frozen preview; opening a page, preparing the self-test draft or testing a connection does not send. Campaign and sender pause/resume, an emergency stop, submission/delivery history and evidence-based uncertain-outcome reconciliation are visible. Generated alternatives are never automatically enrolled.

The existing XLSX workbook retains useful research sheets and adds adjacent E-Mail/Generate columns and operational origin/status, sent count, objection/reason, last send, source and version/timestamp fields. General company email stays separate from individual contact email. Export values remain literal text with frozen identifiers, filters and existing styling. Research facts stay frozen; operational outreach fields are an explicitly dated current-state snapshot. An old downloaded workbook cannot overrule current suppression or enqueue recipients without current checks.

An operational revision change creates a new export version rather than overwriting the previous workbook during ordinary refresh. Privacy suppression still invalidates/removes server-held exports under the existing policy; already downloaded copies cannot be revoked. Suppression also redacts stored message bodies/frozen contact payloads and copied evidence, cancels pending activity and retains only the opaque identifiers/history needed to preserve objections and budget accounting.

Implementation files: `app/email_suggestions.py`, `app/outreach.py`, `app/outreach_api.py`, `app/mail_transport.py`, the additive database/migration changes, privacy/export integration, `apps/web/app/components/OutreachWorkspace.vue`, `PublicUnsubscribe.vue`, existing app navigation/CSS and secure connection scripts. Deterministic transport/pattern/ledger/export and browser tests cover the actual application paths.

## Actual validation results

The final full suite passed **329 backend tests** with **no skips or failures**, and the final isolated browser run passed **7 workflows**. One upstream Starlette/httpx deprecation warning remains; dependencies were not upgraded to silence it. These are local application/transport controls, not proof of Microsoft mailbox access or Gmail delivery.

The pattern regressions exercise the reserved example-domain case, named-person support, repeat deduplication, generic/third-party rejection, domain affiliation, initials/transliterations/compound names, conflicts, collisions, publication promotion, suppression and tri-state Generate semantics. Transport tests use a local authenticated TLS SMTP server with final acceptance, RCPT/DATA rejection, delayed/error classifications and post-submission disconnect, plus controlled Graph/OAuth/feedback fixtures. They cannot send to arbitrary live recipients.

The executed ledger/API regressions verify durable caps and reservations, concurrent workers, duplicate requests/jobs, historical imports, unknown outcomes/reconciliation, provider-auth failures, suppression, replayed/unrelated feedback, preview freezing and public opt-out. Workbook tests inspect real generated files, row provenance, adjacent E-Mail/Generate, current-state timestamps and formula safety.

The two new browser workflows use an isolated stack. They exercise real fictional research → contact sync → source/provenance review → manual role check → excluded prospect draft/preview without sending; and the authorised test contact's unauthenticated side-effect-free GET, confirmation POST, repeated opt-out and unchanged below-cap count. Existing research/browser workflows remain part of the complete run.

| Validation | Actual result / artifact |
| --- | --- |
| Full backend suite, pattern, SMTP/Graph, ledger, public-route and Excel tests | **329 passed**, 49.75s. `data/outreach-validation/backend-complete.log`. Fresh isolated project `companyscout-outreach-backend-final`, actual PostgreSQL/Valkey, `RUN_INTEGRATION=1`. |
| Frontend typecheck and production build | Both passed; final build **15.1s**. `data/outreach-typecheck.log`, `data/outreach-web-build.log`. Production Docker images also built successfully. |
| Isolated full browser suite and responsive review | **7 passed**, 1.0 minute, at port 3102. `data/outreach-validation/browser-acceptance.log`. Mobile width check passed and actual `outreach-mobile.png` inspected. |
| Production migration/rollout and research-history preservation checks | Additive revision **0002 applied**. API/worker/web updated only after no active/queued jobs were found. Database and Valkey were not restarted. Exact before/after aggregate row hashes match for all eight existing data tables; cache/export file sizes and mtimes and `.env` SHA-256 match. `data/outreach-validation/preservation-check.json`. |
| Real mailbox authentication and sender identity | **Not connected**. No mail-secret mount/credentials exist. GoDaddy/Microsoft provider identified by the user; approved tenant/client settings and interactive sign-in are still required. |
| Live provider submissions | **0 queued, 0 accepted, 0 real messages sent.** Production outreach ledger is empty. No test recipient or campaign was inserted in production. |
| Real feedback event and public HTTPS opt-out | **Pending**. Feedback parser/poller/correlation and human-review controls passed local tests. No live matched Microsoft event or public HTTPS endpoint was tested. One-click headers remain disabled. |

## Authorised self-test and remaining acceptance

The test pair is fixed at the sender/recipient above, with no CC/BCC. Existing counters are reused, never reset. At most three explicitly labelled, non-promotional sequence messages may be accepted. Compressed timing applies only to this pair. A fourth enqueue must be blocked before transport. An opt-out during the sequence stops it immediately. The separate below-cap opt-out test proves that unsubscribe is not merely an effect of the three-send cap.

**Live acceptance remains pending because the mailbox is not connected.** The production ledger contains zero messages, so there are no real provider submission identifiers or observed Gmail receipts. The fourth-enqueue block, three accepted counts, duplicate-worker protection and below-cap opt-out were verified against isolated application data and controlled transports only. The actual RQ worker tests also passed through a real localhost TLS SMTP server: one acknowledgement counted once; disconnect after DATA retained an unknown reservation without retry. No further approval for the already authorised bounded test is required once the mailbox is securely connected; do not reset any existing counts or objections.


### Reproduction and rollout evidence

The complete backend command used a fresh, explicitly isolated Compose project:

```powershell
docker compose -p companyscout-outreach-backend-final -f docker-compose.yml -f infra/compose.dev.yml -f data/outreach-validation/compose.local.yml run --rm --no-deps -T -e RUN_INTEGRATION=1 api python -m pytest -q -p no:cacheprovider
```

The ignored local override only selects the already built image; source is mounted read-only. The repository's `./scripts/validate-backend.ps1` is the self-contained alternative and creates its own isolated infrastructure. No integration tests were run against production. The final suite includes 39 deterministic pattern cases, actual TLS/STARTTLS SMTP fixtures, Graph response/OAuth/folder fixtures, 22 outbox-flow cases, two separate-process RQ/TLS end-to-end cases, Unicode mailbox identity, reviewed DSNs, sender-failure separation, Retry-After and the existing regression/Excel tests.

Frontend commands ran from `apps/web`: `corepack pnpm typecheck`, `corepack pnpm build`, then `corepack pnpm exec playwright test --timeout=60000` against `SCOUT_TEST_URL=http://localhost:3102`. The test administrator is configured only on the isolated stack. `scripts/validate-browser.ps1` now supplies that test-only administrator automatically and restores the caller's environment. Both PowerShell validation/connection scripts passed parser checks. `git diff --check` passed. Isolated test services were stopped after validation without deleting their volumes; production services remain running. The generated browser-only plaintext credential file was removed after use. The running API source hashes match the final tested modules and production uses the exact frontend image used for the passing browser suite.

Earlier runs exposed and fixed an Outreach-button accessible-name mismatch and a select-label test locator, an outdated migration assertion, and export revision caching. The final seven-workflow run is green. Concurrent isolated mail tests briefly contended on their intentionally shared allowlisted recipient; the authoritative full backend run used a fresh separate project and ran serially. No foreign fixtures or production records were reset to hide those failures.

A PostgreSQL custom-format backup was created and its archive catalogue opened before rollout: `data/backups/companyscout-before-outreach-20261119.dump` (44,312,333 bytes). The working app is **http://localhost:3100**. Preserved row counts are 40 users, 63 runs, 13,670 candidates, 2,326 companies, 8,600 result snapshots, 71 export records, eight profiles and 10,955 administrative areas. Both account/password rows and all research rows match their pre-rollout hashes. All retained files in `extracts` (2), `osm` (8), `osm-regional` (8), and `exports` (60) match pre-rollout metadata. No research/discovery/crawling experiment was started for this milestone; browser research used explicitly labelled offline fixture outputs only.

### Exact remaining Microsoft/GoDaddy connection steps

1. Your Microsoft/GoDaddy tenant administrator must supply the **tenant ID/domain** and an approved **Entra application (client) ID**. Use a public-client application with device-code flow enabled and delegated `User.Read`, `Mail.Send`, `Mail.Read`, `offline_access`. These IDs are non-secret. A mailbox address alone grants no Graph access. If GoDaddy/tenant policy blocks app registration, consent or device flow, the administrator must resolve it; CompanyScout does not bypass the policy. No client secret or mailbox password needs to be pasted into chat.
2. Create a dedicated **CompanyScout feedback** folder in the sender's Outlook mailbox. Obtain its Graph folder ID from the administrator, using folder metadata only, and configure rules to route this app's delivery reports/replies there. Graph monitoring reads only that configured folder, at most 50 items per poll, and bounded DSN/reply metadata. It does not automatically monitor all Inbox content. A sent-message Internet Message-ID rewritten by Microsoft may need Sent Items/provider reconciliation.
3. From the existing project directory, run:

   ```powershell
   ./scripts/connect-mailbox.ps1 -ClientId '<approved-client-ID>' -Tenant '<tenant-ID-or-domain>'
   ```

   Open only the Microsoft verification URL shown by the helper, enter its displayed device code, and sign in as **b.sherifi@digitaldiamonds.agency**. The normal provider/admin consent flow applies. Tokens are encrypted after successful authentication; the key and ciphertext live in the external `companyscout_mail_secrets` volume, outside PostgreSQL/Git, with owner-only permissions. This command sends no email.
4. After checking that research/export work is idle, attach that secret volume to the API/worker without recreating the database:

   ```powershell
   docker compose -f docker-compose.yml -f infra/compose.mail.yml up -d --no-deps api worker
   ```

   Use that override on subsequent API/worker recreations so the connection remains mounted. Do not delete/reset volumes. The base configuration remains usable without any mailbox mount.
5. In **Outreach → Sender settings**, select **Microsoft Graph OAuth**; set From to `b.sherifi@digitaldiamonds.agency`, the same tenant/client IDs, and the dedicated feedback-folder ID. For this authorised local-only test, the unsubscribe base URL is `http://localhost:3100`. Save (which pauses sending), run **Test connection (no message)** and **Check feedback connection**, review the statuses, then explicitly resume the sender. A send-as alias requires a documented provider authorization; an unrelated account is refused.
6. Use **Prepare authorized self-test (draft only)**. It reuses the stable recipient/campaign and existing count; the supplied Gmail address has `origin=user_provided`, Generate empty. Preview and explicitly queue only the remaining permitted sequence steps for **bajrams415@gmail.com**, no CC/BCC. Ordinary seven-day timing is bypassed only for this exact authorised pair. After three accepted messages, a fourth is blocked. Confirm the actual opt-out link on this running laptop; opting out earlier stops the sequence immediately. Confirm Gmail receipt separately—submission acceptance is insufficient.

Public prospect sending stays disabled (`OUTREACH_ENABLE_PROSPECTS=false`). A public recipient-reachable HTTPS opt-out endpoint, verified header/DKIM setup when one-click is enabled, real incoming-feedback validation, resolved address review and documented sending permission remain separate requirements before changing that policy. No public deployment/tunnel, prospect mail or automated LinkedIn/registry access was performed.

Primary references were checked on **19 November 2026** during implementation: [UWG §7](https://www.gesetze-im-internet.de/uwg_2004/__7.html); [SMTP submission semantics, RFC 5321](https://www.rfc-editor.org/rfc/rfc5321.html), [enhanced status codes, RFC 3463](https://www.rfc-editor.org/rfc/rfc3463.html) and [DSNs, RFC 3464](https://www.rfc-editor.org/rfc/rfc3464.html); [one-click unsubscribe, RFC 8058](https://www.rfc-editor.org/rfc/rfc8058.html) and [Google sender guidance](https://support.google.com/a/answer/81126?hl=en). Platform boundaries follow the [LinkedIn user agreement](https://www.linkedin.com/legal/user-agreement), [approved API access](https://learn.microsoft.com/en-us/linkedin/shared/authentication/getting-access) and [member sign-in email scope](https://learn.microsoft.com/en-us/linkedin/consumer/integrations/self-serve/sign-in-with-linkedin-v2). The Microsoft adapter was checked against [Graph sendMail](https://learn.microsoft.com/en-us/graph/api/user-sendmail?view=graph-rest-1.0) and the provider's delegated device-code/token-refresh documentation.

Do not describe this milestone as fully verified while authentication, real bounce feedback, public unsubscribe or inbox receipt remain untested.

## Microsoft mailbox connection session — 19 November 2026

The existing signed-in Microsoft account was verified through Graph `/me` as `b.sherifi@digitaldiamonds.agency`. Its tenant is `c14d5ca6-774d-4972-b58c-47606eeb4ae0`, displayed as **digitaldiamonds.jobs**; `digitaldiamonds.agency` is a verified domain in that tenant. No CompanyScout registration existed among the nine applications inspected, so a dedicated **CompanyScout** registration was created:

- Application (client) ID: `a33c6bb4-c10f-41ae-b31a-ca8433bf1975`.
- Application object ID: `82ba39df-feab-4a0a-9747-243535e2e793`.
- Account type: **Accounts in this organizational directory only** (`AzureADMyOrg`).
- Authentication → Settings → **Allow public client flows: Enabled**. No client secret, certificate, redirect URI or implicit grant was configured.
- Microsoft Graph permissions are delegated scopes only: `User.Read` verifies the signed-in mailbox identity; `Mail.Send` submits messages as that user; `Mail.Read` supports the configured feedback-folder processing; `offline_access` permits refresh-token use after interactive authentication. Graph's permission grant itself is mailbox-wide for `Mail.Read`; the application restricts its feedback reads to the dedicated folder. There are no application permissions or directory-management scopes.

The portal showed **Admin consent required: No** for all four declarations. This is the permission default, not proof that tenant user-consent policy permits this particular application. No tenant-wide administrator consent or security-policy changes were performed. Actual user/admin consent remains determined by the mailbox's interactive device sign-in. If Microsoft shows **Need admin approval**, an authorized tenant administrator must approve only this dedicated application's four delegated scopes; do not disable security defaults, broaden runtime permissions or substitute another mailbox.

Non-secret IDs and configuration are saved in ignored `data/mailbox-setup/configuration.json`. The external `companyscout_mail_secrets` volume is mounted in API and worker using `infra/compose.mail.yml`. Keep that override on subsequent API/worker recreations. PostgreSQL, Valkey and research volumes were not recreated. Before the mount rollout, active research, queued/started/scheduled jobs and the outreach message ledger were all empty; 71 saved exports remained available. The frontend and backend returned HTTP 200 after rollout.

An actual Microsoft device-code response used `https://login.microsoft.com/device`. The helper previously rejected that legitimate hostname. Its exact-host HTTPS allowlist now includes it and also rejects userinfo, unsafe ports, malformed/spoofed hosts, control characters, backslashes and fragments. Offline helper, transport and identity regressions passed: **56 passed in 7.30s**. No test made a real mailbox submission. The Outlook folder pane showed **CompanyScout feedback — 0 items** after folder creation; its Graph ID and feedback connection still require verification after OAuth.

At this checkpoint, CompanyScout's own delegated device sign-in is awaiting the mailbox user. No message has been queued or sent. Provider acceptance, Gmail receipt, a real matched feedback event and the live unsubscribe check remain pending; prospect sending remains disabled. The earlier implementation-test results above are historical and are not a claim that this connection checkpoint has completed live acceptance.

### Completed mailbox connection and authorized live submissions

The mailbox user completed the displayed device sign-in. The helper stored encrypted tokens successfully, and the production Graph identity check independently returned both `mail` and `userPrincipalName` as **b.sherifi@digitaldiamonds.agency**. The stored tenant and client IDs match the dedicated registration above. Microsoft returned Graph `Mail.Read`, `Mail.Send`, `User.Read` and standard `profile`, `openid`, `email` scopes; a refresh token was present after the requested `offline_access` consent. No directory-management or application permissions were requested. Delegated authorization succeeded for this mailbox; the agent did not grant organization-wide admin consent or change consent/security policies. Token values were never printed. Credential/key modes are `0600`, directory mode `0700`, owned by runtime UID 10001.

The non-secret sender configuration was saved through the existing validated application controller: Microsoft Graph transport, exact authorized From, matching tenant/client IDs, dedicated feedback-folder ID, seven-day normal interval, daily limit three, and `http://localhost:3100` for the authorized local unsubscribe test. Public-endpoint verification, DKIM/header verification and one-click headers remain false. The no-message connection test passed. The dedicated feedback-folder check passed with **zero events**. Graph folder metadata was inspected without reading unrelated message bodies.

The existing `test_prepare` workflow created/reused the stable authorized contact and three-template campaign. The recipient address is **user_provided**, with Generate empty; it is not described as published or guessed. Each preview was checked before enqueueing, including the exact sender/recipient, explicit non-promotional template, sequence step and visible HTML/plain-text unsubscribe links. The real production path was application preview → reviewed enqueue → durable PostgreSQL outbox → RQ worker → Graph `/me/sendMail`. No mock transport or direct Graph send outside the application ledger was used. Every acceptance and zero outstanding reservations were checked before the next step. No CC/BCC or prospect recipient was included.

| Step | Acceptance time, Europe/Berlin, 19 November 2026 | Actual outcome | Microsoft request ID |
| --- | --- | --- | --- |
| 1 | 16:16:45 | HTTP 202; accepted count 1 | `f9f8997a-30eb-4f3f-9cf2-9be2451e2d21` |
| 2 | 16:17:28 | HTTP 202; accepted count 2 | `7d143664-8c4b-4217-8377-65f726a2337e` |
| 3 | 16:17:53 | HTTP 202; accepted count 3 | `7dca3de6-65b4-4d5d-8274-a7b2a0c23893` |

The installation now has exactly **three accepted outbox messages**, no uncertain outcome and no reserved fourth message. Actual campaign ID: `c75df621-89b8-4a2d-8343-994d793c4782`. A **fresh step-four preview/enqueue** returned `queued=[]`, with **Maximum 3 emails reached** and **No explicit template exists for this follow-up step**. The message total remained three; no fourth transport submission occurred. Counts and suppression were never reset.

The real local Nuxt unsubscribe page and public API GET returned HTTP 200 without changing contact, message or event state. Explicit public POST then recorded `unsubscribed`, `do_not_contact=true` and a stop timestamp while preserving accepted count three. Repeating the POST was idempotent: one unsubscribe event, no extra messages and no count change. A further preview/enqueue was blocked by both the unsubscribe and cap. This live test establishes persisted opt-out at count three; independent below-cap blocking remains covered by the earlier isolated tests rather than being claimed as a new live below-cap experiment. No opaque unsubscribe tokens are included in this report.

The Outlook rule **CompanyScout authorized test feedback** is enabled and scoped to **Subject includes `CompanyScout test` → Move to `CompanyScout feedback`**. It routes only future matching incoming test feedback within the same mailbox. **Stop processing more rules** and **Run rule now** were left unchecked; no historical mailbox content was backfilled or external forwarding added. The runtime still has only its existing four requested delegated scopes. This rule is specific to the authorized test subject; future campaign routing is a separate configuration task.

The sender was explicitly **paused after testing**, prospect sending remains **disabled**, and the Gmail test contact remains **unsubscribed**. The encrypted connection persists for future authorized administration, but the completed self-test cannot be restarted to evade its lifetime cap or objection. Existing research/account table counts remain 40 users, 63 runs, 13,670 candidates, 2,326 companies, 8,600 snapshots, 71 exports, eight profiles and 10,955 areas. No crawl was started, and no database, account, cache or research data was reset.

Acceptance boundaries at the initial-send checkpoint: **three real provider submissions accepted** is established by Graph HTTP 202 and the durable ledger. On **19 November 2026**, the recipient explicitly confirmed **“All three received”** in response to the Gmail receipt check. **Gmail receipt of all three is therefore user-confirmed**; no independent Gmail inspection or specific Inbox/Spam placement is claimed. At that checkpoint, incoming connectivity worked and no matched feedback had yet been processed; the subsequent live-reply result is recorded below. The user receipt report is separate from provider acceptance and automated feedback; it does not change sending counters or suppression. The unsubscribe test passed on the running local application only; no public HTTPS endpoint, public one-click readiness or prospect campaign acceptance is claimed. The 56 affected helper/transport/identity tests passed that session; the full 329-backend/seven-browser/frontend results above were from the earlier implementation validation and were not rerun merely for that mailbox configuration.

## Live reply feedback and explicit unsubscribe choice — 19–20 November 2026

The user reported replying from `bajrams415@gmail.com` to an existing CompanyScout test message with “CompanyScout reply test”. No additional outgoing message was created for this validation. The production feedback folder contained exactly one incoming message, with subject **Re: CompanyScout test 2/3 — follow-up**, From `bajrams415@gmail.com`, To `b.sherifi@digitaldiamonds.agency`, received **19 November at 23:44:27 Europe/Berlin** (`22:44:27Z`). The provider inspection and production parser used bounded metadata/headers in the configured folder. The reply body was not needed for matching and was not collected or exported.

Both `In-Reply-To` and `References` contained the exact outgoing application Message-ID:

`<companyscout.9eff345a-84b2-4f83-811b-4fc4d61779ae@digitaldiamonds.agency>`

The existing production RQ worker processed job `outreach-live-reply-validation-20261119` using `app.outreach.poll_feedback` and finished without an error. It attributed the notification to outgoing **step 2**, ledger message `9eff345a-84b2-4f83-811b-4fc4d61779ae`, and contact `d9719d95-cd8a-4169-b407-0974316c28a1`. The correlated `human_reply` event is `11b2a220-46e7-4adf-a25b-06f25203b68e`. Matching required the exact stored outgoing identifier and expected recipient's reply address; no subject-only/name-only fallback or company-specific rule was added.

| Acceptance check | Actual result |
| --- | --- |
| Reply reached the configured folder | **PASS**, one real Gmail reply; existing Outlook rule routed it correctly. |
| Reply matched the outgoing message and contact | **PASS**, exact header Message-ID and Gmail sender association, step 2 and the correct retained contact. |
| Contact history updated | **PASS**, a correlated human-reply event was recorded by the real feedback worker. |
| Counter and suppression preserved | **PASS**, `sent_count=3`, reservations zero, `do_not_contact=true`, reason `unsubscribed`, and original stop timestamp `2026-11-19T15:18:36.841991Z` unchanged. |
| No additional submission | **PASS**, exactly three accepted ledger messages and no fourth message, retry or counter reset. |
| Sender/prospect controls | Sender **paused**, prospect sending **disabled**, one-click headers **disabled**. |
| Live bounce handling | **UNVERIFIED**. A human reply is not a delivery-failure notification; no real matching bounce was processed. |

### Specific defects fixed and same-message replay

The live match succeeded through the existing pipeline. Inspection found two history/idempotency defects: the initial human-reply handling emitted an uncorrelated stop-action row plus the correlated notification, and manual feedback checks used a different idempotency namespace from scheduled workers. The fix shares a canonical namespace while recognizing both historical keys. Future replies create one correlated reply event containing the stop effect and bounded incoming/application identifiers. Existing history was neither deleted nor rewritten. The original stop-action row remains, with a distinct UI label, alongside the single correlated reply record.

A regression review also found that a late reply after operational privacy removal could normalize an empty retained address and abort polling. The guard now records a minimal review outcome without restoring contact details or aborting the batch. Unsubscribe precedence, transport validation, accepted-send evidence and frozen message content remain intact.

After the fix was tested and deployed, the same real reply was re-read by production RQ job `outreach-live-reply-replay-after-fix-20261119`, then by the existing manual feedback-check controller. The RQ job finished; the manual check observed one notification and returned `duplicate=true`. **Zero new event IDs or contact-history IDs were added.** Accepted-proof hashes, frozen-message hashes, accepted timestamps, three-message total, unsubscribe reason/timestamp and paused/disabled controls matched their recorded baseline. The two historical effect/notification rows were retained; they do not represent two incoming replies. Evidence snapshots are in ignored `data/mailbox-setup/reply-reprocess-before.json`, `reply-reprocess-after.json` and `reply-final.json`.

### Unsubscribe page behavior

Opening the public unsubscribe link continues to perform a side-effect-free GET. The Nuxt page now explicitly offers **Cancel** and **Confirm**. Cancel is a non-submit button: it changes no backend state, hides the confirmation action and attempts to close the page. If the browser disallows closing a directly opened tab, the page displays and focuses **Unsubscribe cancelled. Your preferences have not changed. You can close this tab.** Browser security restrictions are respected. Confirm is the only form action that POSTs the unsubscribe; submission guards prevent duplicate clicks and cancellation while a confirmation is already being submitted. A previously recorded unsubscribe remains recorded.

The new UI was exercised with a fresh, unsuppressed, below-cap contact in an isolated database. A real script-opened tab closed on Cancel; the blocked-close fallback also made zero POSTs and left the actual contact unsuppressed with count unchanged. Confirm made one POST and saved the opt-out; a repeat confirmation preserved the count. Both buttons and the fallback were visually inspected at 390px width, without clipping. No production suppression was cleared to create a test fixture.

### Tests, rollout and preservation

| Check | Actual outcome / artifact |
| --- | --- |
| Final full backend suite, including eight new reply regressions and existing Excel tests | **337 passed**, no skips/failures, 56.15s; one upstream Starlette test-client deprecation warning. `data/reply-validation/backend-final.log`. |
| Earlier backend run before the late privacy guard | 336 passed, 53.60s; superseded by the final run above. `data/reply-validation/backend-full.log`. |
| Frontend typecheck | **PASS**; `data/outreach-cancel-typecheck.log`. |
| Frontend production build | **PASS**, 18.7s; `data/outreach-cancel-web-build.log`. |
| Full isolated browser suite, including research/XLSX and real Cancel/Confirm workflow | **7 passed**, 54.5s; `data/outreach-cancel-validation/20261119225348/browser.log`. |
| Responsive visual inspection | Both actual PNGs inspected: `unsubscribe-confirm-mobile.png` and `unsubscribe-cancel-mobile.png` in that browser artifact directory; buttons fit at 390px. |
| Live feedback replay through worker and manual check | **PASS**, same reply, zero additional events/messages; original suppression and count preserved. |
| Original data preservation | All eight account/research table counts **and aggregate row hashes** match `data/mailbox-setup/reply-before.json`; after state in `reply-final.json`. |
| Production rollout | API/worker source hashes match tested code; web uses the exact tested image `companyscout-reply-web:20261119225348`. Frontend and backend HTTP 200 at `http://localhost:3100`. |

Backend tests used a fresh project `companyscout-reply-backend-1795128654276`, actual isolated PostgreSQL/Valkey, read-only current source, `RUN_INTEGRATION=1` and `python -m pytest -q -p no:cacheprovider`. Browser tests used a separate fresh project `companyscout-reply-browser-20261119225348` on port 3102 with offline fixture research, separate random in-memory test credentials and no production mailbox-secret mount. Frontend checks were `corepack pnpm typecheck`, `corepack pnpm build` and the complete Playwright suite. Test containers were stopped, with their volumes preserved.

Production API/worker rollout was performed only after research and RQ jobs were idle, using `infra/compose.mail.yml` to retain the existing encrypted mailbox mount. PostgreSQL, Valkey, existing accounts, research records, exports and original evidence were not recreated or reset. Only the required application containers were recreated, and the running application remains available at **http://localhost:3100**. No paid service, dependency upgrade, new discovery run, external AI call or additional real email was introduced. Public HTTPS unsubscribe deployment and actual live bounce validation remain separate, unverified acceptance items.
