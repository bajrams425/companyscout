# CompanyScout implementation checklist

Local-only internal application. Empty workspace inspected on 2026-10-29; no existing Git history or AGENTS.md rules found. No publishing, external account creation, paid services, or registry automation.

- [x] Inspect repository, tools and primary references.
- [x] Establish PostgreSQL, Valkey/RQ, authenticated FastAPI and Nuxt 4 shell.
- [x] Import official BKG geography; resolve STAC release, validate taxonomy/schema, bound regional queries.
- [x] Secure child-process crawling, deterministic extraction, evidence, qualification.
- [x] Connect progress, snapshots, review, suppression, protected XLSX export.
- [x] Run offline, real infrastructure, browser and bounded live verification; fix observed failures.
- [x] Record reproducible setup and actual validation limits.

Decisions: Python 3.12; Node 24 LTS; no browser rendering (equivalent browser egress enforcement is out of scope). One RQ worker plus a database advisory lock serialises research. JSON domain documents preserve evidence/snapshot structures while relational keys enforce identity and run checkpoints. A connection-bound HTTP transport is shared by Scrapy requests; browser rendering remains disabled. Official data downloads use separate, fixed trusted-origin clients.

Observed fixes during validation: verified currently published Docker tags (PostgreSQL 17.11 and Valkey 8.1.11); selected physical BKG polygon layers instead of similarly named views/join tables; used port 3100 for this local instance because another app was already on IPv6 localhost:3000; isolated integration queue names; corrected a court's “AG” abbreviation being misread as a legal-company name; preserved request counts on failed connections; preferred validated IPv4 where IPv6 egress is unavailable; guarded duplicate municipality-name disambiguation against empty region text. Test fixture workers are separate explicit entrypoints and a separate Compose project.

## Follow-up functional diagnosis

- [x] Inspect docs, source, database, logs and test artifacts; report each original candidate.
- [x] Run four real GmbH websites through normal authenticated CSV/RQ/Scrapy/extraction/qualification/export; retain diagnostic iterations.
- [x] Fix observed extraction, crawl prioritisation, scoped legal identity, profile precision, contact association and shared request-budget defects with regression tests.
- [x] Validate Berlin/IT consulting on the same capped 50 source IDs, with 20 websites and six pages per website; preserve pre-fix and corrected runs.
- [x] Verify populated fields/missing rates, representative roles, unknown register types, exact UI review reasons and valid XLSX files.
- [x] Run 45 backend tests, two browser workflows, Nuxt typecheck and production builds; document observed limits in DISCOVERY_VALIDATION.md.
