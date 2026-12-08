# Executive contacts and Excel export

Implementation and validation record, **10 November 2026, Europe/Berlin**. CompanyScout remains free and self-hosted. This change adds evidence-based person contacts and a German contact workbook while preserving discovery providers, company qualification, saved research and the existing company export API.

## Architecture and evidence

The production crawler prioritises legal notices, vCards, leadership/team pages, named-contact pages, relevant leadership announcements and company brochures. It follows a bounded first-party frontier rather than collecting an entire site. A generic product-management blog is not treated as a leadership page. Company-published LinkedIn/Xing links may be retained as source links; external profiles and unrelated document hosts are not crawled.

`app/documents.py` converts permitted PDFs and vCards to escaped published text and contact metadata. `app/decision_makers.py` consumes that material and first-party HTML alongside the existing extraction pipeline. It checks company context, names, exact titles, bounded person/contact contexts and conflicting associations. The person model retains company/person identifiers, exact titles, category, email classification, individual telephone, professional profile, field-specific source URLs, context, collection date, evidence and conflicts.

The canonical contact reader is also used by the API, availability metrics, preview filters and workbook. It reassesses old role records conservatively: a legacy email is not automatically accepted as a proven individual address. Historical snapshots and their original evidence remain stored; presentation does not rewrite their source facts. Jobs bind people to the actual persisted company ID. Privacy suppression removes corresponding nested contact values, candidates and proofs, including Unicode and percent-encoded forms, so that metrics, preview filters and exports do not continue exposing a suppressed address. Extraction/contact/export versions are `2026-11-10.5`; the crawler version is `2026-11-10.1`. Old extraction caches are not reused as current facts.

Person contact availability is independent of company qualification. Missing management emails do not disqualify a company. Company identity conflicts or an unresolved general-partner relationship can prevent publishing individual attribution even when a company otherwise qualifies.

## Supported leadership and attribution

| Published role | Handling |
| --- | --- |
| CEO / Chief Executive Officer | Executive; only an explicit title establishes CEO status. |
| Geschäftsführer / Geschäftsführerin, Managing Director | Managing director; no automatic CEO or owner label. |
| Geschäftsführender Gesellschafter | Exact combined title retained; ownership is recorded only when explicitly stated. |
| Vorstand / board member | Board category with the published title retained. |
| CFO, CTO, COO, CIO, CMO, CSO and supported Chief Officer titles | Executive; included in other senior-management availability. |
| Managing Partner | Separate management category, with the actual title retained. |
| Inhaber / owner / shareholder | Ownership requires an explicit source statement; no shareholding percentage is inferred. |
| Relevant division directors, department heads and German equivalents | Senior management when a named person and relevant title are supported. |

Several titles belonging to the same person at the same company are retained together. Identical names at different companies are not merged. Names with academic prefixes and Unicode characters are preserved. An external web agency, customer quotation, testimonial or unrelated brochure does not establish the target company's management. Salutation is populated only from an explicitly published value.

| Stored email classification | Meaning and presentation |
| --- | --- |
| `publicly_attributed_work_email` | A permitted public company source explicitly associates the work email with this person and company. The individual email and its source may be shown. |
| `needs_verification` | A published candidate exists but attribution, identity or source relationships are insufficient or conflicting. The main individual email stays empty; review context and candidate evidence remain separate. |
| `generic_company_email` | A general company mailbox exists, without an established individual work address. It remains a company contact. |
| `not_found` | No supported individual work email was found in the permitted material inspected. This is not proof that none exists. |

Name-based patterns are never generated. A generic mailbox is never assigned to a director because it appears nearby. One address associated with distinct people is withheld for review rather than copied into every person's row. Conflicting visible email and `mailto:` targets also require review. Private/HOME contacts and unrelated consumer mailboxes are withheld. Shared footer telephone numbers are not promoted to individual telephone numbers.

Public attribution means that a source makes the association. It does not establish deliverability, independent registry verification, ownership, consent or permission to send unsolicited marketing. There is no SMTP probing, verification message, DNS-based mailbox claim, external enrichment service or automated Handelsregister harvesting.

## Interface and metrics

Company details now contain a **Decision-Makers** tab with names, exact roles, individual contact fields, classification, collection date, source links, supporting context and conflicts. General company email and telephone remain in **Company & contacts**. Other published, unattributed values remain visible in a separate section; values already accepted for a named person are not also labelled unconfirmed. Unproven individual emails stay blank or are labelled unknown; review cases show the reason and supporting material. A company switchboard is not a person's direct line without an explicit direct/mobile label. A phone-only uncertainty does not erase an independently supported person email.

Run details separately show companies with named decision-makers, companies with publicly attributed individual email, total named people, companies with only general email, companies with no email and companies with other senior-management contacts. Company rates use qualified companies as the denominator. The person total is a count, not a percentage of companies. These availability metrics do not replace the existing general email, telephone, management and ownership measures.

The optional **Contact coverage** filter supports all results, publicly attributed individual email, CEO/managing director and other senior management. API filtering occurs before ten-result pagination. Changing a filter resets the page; responses from an earlier run/filter/page cannot overwrite the current preview. The filter applies to the preview. The full Excel download continues to contain all qualified companies, regardless of the currently selected preview filter.

## Workbook layout and compatibility

`data/reference/contact-style-example.xlsx` was **not present** during implementation. Its visual layout and contact records could not be inspected. The implementation uses the 25 column names supplied in the request and the specified navy, white, green and amber styling. No reference contact records were copied into fixtures, research data or exports. Exact visual matching to the unavailable workbook remains unverified.

| Primary worksheet | Contents |
| --- | --- |
| **Kontakte** | One row per named decision-maker of a qualified company. Rows with a publicly attributed individual email come first. Other people remain present with blank individual email and an explicit status. |
| **Unternehmen** | One row per qualified company: legal identity, general contacts, activities, profiles, locations, published address, register statements, collection date and source. A company without a named person still appears here. |
| **Prüfung erforderlich** | Contact research gaps and attribution conflicts; company review cases are included when the run's review-export setting permits them. Reasons and published candidate values remain separate from accepted person email. |
| **Quellen** | Company/person field values, URLs, retrieval dates, evidence classification, extraction method and supporting context. |
| **Laufdetails** | Search configuration, dataset provenance, run counters, qualification and contact counts, limitations, warnings and export manifest. |

The first 25 columns of **Kontakte**, in order, are:

| Positions | Columns |
| --- | --- |
| 1–5 | Nr; Firma; Person; Position; E-Mail |
| 6–10 | Anrede; Hinweis; Telefon (Person); Telefon (Firma); Webseite |
| 11–15 | PLZ; Ort; Quelle - Firma; Quelle - Person; Quelle - Position |
| 16–20 | Quelle - E-Mail; Quelle - Telefon; LinkedIn (Person); LinkedIn (Firma); Mitarbeiter |
| 21–25 | Adresse (Handelsregister); PLZ (HR); Ort (HR); Land; Zona |

Appended columns are **E-Mail verification classification**, **Rechtsform**, **Registernummer (Webseitenangabe)**, **Erfasst am**, **Quellenstatus**, **Kontakt-Prüfstatus**, **Unternehmens-ID**, **Personen-ID**, **Managementkategorie**, **Veröffentlichte Anschrift (Webseite)**, **Nachweiskontext**, **Zuordnungskonflikte** and **Berufliches Profil (Person)**.

Individual email is written only into its supported person's row. General company email stays in **Unternehmen** and the legacy company export. The individual phone also requires its own supporting source. Website-published addresses and register numbers are explicitly labelled as website statements. The three Handelsregister address columns remain empty because these run snapshots contain no independent registry-address evidence. Employee count requires field evidence; unavailable salutation, size, territory and other values remain empty.

All sheets use navy/white bold headers, Calibri text, alternating pale rows, wrapping, column widths, AutoFilters and frozen headers/identifiers. Contact email/status cells are green for accepted public attribution and muted amber otherwise. Phones, postcodes and identifiers are written as text, preserving leading zeroes and plus signs. External values are literal strings with control-character and length handling; automatic formula and URL conversion are disabled. Only validated HTTP(S) links become clickable. A leading `=`, `+`, `-` or `@` never turns an externally collected field into a spreadsheet formula.

The existing **Companies**, **Quality metrics**, **Contacts**, **Sources**, **Run details**, **Licences and notices**, **Discovery candidates** and optional **Needs review** sheets remain available. **Companies** still contains qualified companies only, and export creation/download endpoints remain compatible. Legacy person email columns that cannot provide the new attribution guarantees stay empty; the canonical person rows in **Kontakte** and **Contacts** carry accepted individual contacts. Source attribution and ODbL notices are preserved.

## Crawl and document safety limits

Existing robots, public-network/SSRF checks, same-site rules, cancellation, deadlines, caching and per-host throttling remain in force. A blocked primary website does not gain an alternate unrestricted transport. Binary PDF/vCard requests pass the same robots and network checks before their bodies are downloaded. The crawler limits successful pages and its depth-two frontier; its per-company transport ceiling is the minimum of the requested limit, 70 requests and `max_pages × 3 + 6`. Download timeout is 20 seconds and maximum downloaded response size is 2,000,000 bytes. Robots crawl delays and server retry requests exceeding the bounded company deadline cause collection to be withheld.

PDF parsing uses local `pypdf==7.0.0`, without OCR, script execution, password cracking or link fetching. It inspects at most ten pages, 120,000 extracted characters, 100 URI annotations per page and 4 MiB of expanded content stream per inspected page. The production parser runs in a subprocess with a 256 MiB address-space limit, five-second CPU limit, six-second alarm and seven-second outer timeout; parsed output is capped at 1.5 MB. Malformed, encrypted, oversized and image-only PDFs fail closed. Published annotation links do not by themselves attribute a mailbox to a person. Text-bearing contact passages must establish the target company and named role; a foreign company's brochure does not qualify.

vCard parsing requires a bounded, complete named card, supports up to ten cards, limits line/field sizes and handles Unicode, quoted-printable text and percent-encoded `mailto:`/`tel:` values. HOME-only contact fields are withheld from structured output, rendered HTML and retained text. Salutation is accepted only from an explicit published field. Safe professional URLs can be retained, but their presence does not cause an external crawl.

These limits deliberately leave scanned PDFs, complex layouts, inaccessible pages, ambiguous contact associations and unpublished management addresses unresolved. Public web evidence is neither complete German company coverage nor independent registry verification.

## Deterministic validation

All contact fixtures are fictional. They exercise the production extraction/reader/export paths rather than inserting accepted production facts. Regressions cover two managing directors; CEO/CTO/CFO and department heads; general-only company email; explicitly attributed and unproven individual emails; multiple roles for one person; the same name at separate companies; external agency/customer content; conflicting identities and visible/link emails; generic department aliases; Unicode and malformed email; unresolved general-partner relationships; PDF and vCard company attribution; private contacts; privacy suppression; actual company-ID binding; and filtering before pagination.

The document tests generate real PDF bytes using `pypdf.PdfWriter`. They verify preserved published text, escaping, actual PDF-to-production-extraction attribution, a foreign-company negative case, encrypted/image-only/malformed/oversized refusal, the ten-page cap and the isolated parser. Crawler tests exercise leadership/legal/vCard ordering, relevant press, product-management rejection, professional-link retention without external fetches, binary robots enforcement and SSRF/same-site refusal.

Workbook regressions call the real exporter and read the generated XLSX. They inspect sheet/row structure, multiple person rows, individual versus general contacts, source association, blank HR cells, exclusion of review companies from qualified sheets, malformed fields, unsafe links and formula-injection protection. Browser workflows cover the conservative legacy GmbH & Co. KG case, an independent plain-GmbH positive fixture with two directors, metrics, filters, source URLs, generic-versus-person separation, an empty filtered preview, full download and responsive contact details.

The following focused checks were observed while preparing this document:

| Check | Actual outcome | Artifact |
| --- | --- | --- |
| `python -m pytest tests/test_contact_documents.py -q -p no:cacheprovider` in the backend container with current source mounted read-only | **21 passed in 2.54 seconds** | `data/executive-document-tests.log` |
| `corepack pnpm typecheck` from `apps/web` | **Passed**, exit code 0 | `data/executive-typecheck.log` |
| `corepack pnpm build` from `apps/web` | **Passed**, final production build completed in 9.46 seconds | `data/executive-web-build.log` |

## Bounded live validation method

The reproducible selection is implemented in `scripts/prepare-executive-validation.py`. It starts from the qualified snapshots of saved genuine discovery run `d326669a-dca5-4331-87be-3d3e243bf530`, in company-ID order. Eligible records have a usable original discovery candidate, existing management evidence, a matched company identity and no stored conflicts. Two records with a legacy role email and three without are selected from those predetermined strata. This is a deliberately stratified five-company refresh, not a random sample and not a discovery-coverage experiment.

The script freezes selected source candidates and historical hashes before collection. Its `--start` path creates one run only, refuses to start while another run is queued/running and enqueues the normal production worker. Limits are five candidates, five website attempts and twelve pages per company. It reuses original discovery candidates without injecting newly extracted contacts. Current pages and contacts are freshly collected with production restrictions. `--verify-history` compares original run, candidate and snapshot hashes after the experiment.

`scripts/executive-validation.mjs` observes the authenticated API, captures qualified/review/excluded rows, company details and contact filters, then downloads the actual workbook through the export endpoint. Credentials arrive on stdin and are not stored in the artifacts. Local validation files are under ignored `data/executive-validation/`.

The original source snapshots contain five or six pages per company. These refreshes permit twelve, and page selection and extraction both changed. The before/after figures therefore measure observed coverage of these five companies under those collection settings, not the isolated effect of parsing or an equal-volume experiment. Frozen Overture/OSM provenance and original discovery metrics are inherited from the parent; no fresh regional discovery or regional downloads were performed for these contact controls.

## Defects found during live validation

Earlier attempts remain saved and are **not accepted as accurate contact datasets**, even though their companies qualified. Structural workbook validity does not establish person accuracy:

| Version / run | Observed result and reason for rejection |
| --- | --- |
| `.1` / `6ebc118c-011a-44b1-b864-0dc49c0a0c4d` | Five qualified, eight people, five person emails. A nested senior title was truncated, an explicit owner label was missed and two company switchboards appeared as personal phones. |
| `.2` / `843881d7-b665-456d-9e6e-a9d7eb3064fa` | Five qualified, ten person rows, five person emails. Source review found a service heading interpreted as a person; the false duplicate also made a real employee's email appear shared. Structural XLSX checks passed, but semantic acceptance failed. |
| `.3` / `529ee690-1111-4250-8172-10bf572eced3` | Five qualified, eleven person rows, five person emails. The simplified regression fixture was insufficient: inline first-name emphasis still produced a partial-name duplicate and the false service-heading person remained. Rejected. |
| `.4` / `bec59360-eafe-458e-b285-527e3a90496b` | Five qualified, nine correctly named people, six person emails. A second company's inline compound titles and one published person phone were lost. Rejected for this completeness regression; its named emails were supported. |

Each of these runs attempted five websites, retrieved 41 pages and used 56 transports. Elapsed processing was 89.46, 89.15, 89.24 and 88.08 seconds respectively. These are repeated observations of the same five companies, not twenty independent companies.

A further **one-company diagnostic**, using the unchanged production crawler, retained the actual seven permitted pages for offline debugging: fourteen requests, 1,216,870 response bytes and no crawler errors. It exposed `<strong>first name</strong> surname` inside deeply nested page-builder wrappers. The final parser preserves inline text in semantic name/title blocks, rejects ambiguous broad blocks, and searches tighter named-person containers. No real business name, brand, domain or registration identifier was added to production matching rules. The saved real HTML passed an offline call to the ordinary extractor with its genuine discovery candidate and unchanged profile/legal criteria: exactly the three actual staff members, their complete names, all three published work emails and both source-specific titles for the person whose pages differ.

The second affected company was also captured through the same crawler: five permitted pages, nine requests, 8,021,986 response bytes and no errors. Its saved HTML reproduced inline `.person-title` spans and a contact heading incorrectly resembling a name. Semantic title selectors and explicit contact-label rejection restored the compound roles and named phone without reintroducing the earlier false people. Both real saved HTML controls passed offline before the final live run. The smaller fictional fixtures were expanded to model these actual structures.

Other generic fixes include whole-token Unicode email parsing, bounded academic prefixes, department/project mailbox classification, source-specific position URLs, deep-copied source facts, personal versus central telephone separation, preserving fresh contact classifications during cached-company merges, and nested suppression cleanup. Legacy anonymous contact rows no longer repeat an accepted person's email. Deterministic fictional fixtures reproduce the discovered DOM structure and prevent service headings and partial names becoming people.

Browser setup also exposed an unrelated reliability defect: the [official Overture taxonomy explorer](https://docs.overturemaps.org/guides/places/taxonomy-explorer/) now links to a CSV on `labs.overturemaps.org`. That exact HTTPS origin was added to the official-metadata allowlist. Tests still reject lookalike hosts, credentials, HTTP, nonstandard ports and loopback; crawler origin/SSRF rules were not weakened.

## Final live result

**PASS for the bounded source-evidence and export acceptance**, run `f2f584c7-90f5-4b5b-a871-ffe447f64747`, version `.5`. It completed on 10 November 2026 with five qualified companies, zero company-review cases, zero excluded, no unprocessed candidates and no crawler errors/warnings. Contact uncertainty remains separate from company qualification.

The final run attempted five websites, accessed all five, retrieved 41 pages and used 56 transport requests in **86.38 seconds**. Sampled maximum crawler RSS was **127.1 MiB**, worker-parent RSS **132.2 MiB** and sampled crawler CPU **6.75 seconds**. These are sampled process measurements, not an exhaustive container-memory/CPU peak. Processing was serial with unchanged robots, network, delay and timeout restrictions. No PDF/vCard was needed by this HTML sample; their extraction coverage was verified in deterministic document tests, not claimed as a live PDF yield.

Across all five successive versions, the experiment made 25 website attempts against the same five companies, plus the two diagnostic collections: **303 transports and 217 successful pages in total**. No large discovery runs or concurrent live jobs were launched. Earlier failed attempts are included in this resource count rather than hidden from the final result.

### Generic versus named coverage

| Availability among the same five qualified companies | Frozen baseline, assessed with current attribution rules | Final fresh result |
| --- | --- | --- |
| General company email | 5/5 (100%) | 5/5 (100%) |
| General company telephone | 5/5 (100%) | 5/5 (100%) |
| Named management / decision-makers | 5/5 | 5/5 |
| Publicly attributed individual work email | 1/5 (20%) | 3/5 (60%) |
| Total named decision-makers | 7 | 9 |
| Individual work email rows | 1 accepted email | 6 accepted emails |
| Only general email, no supported/possible person email | 2/5 | 2/5 |
| No discoverable email | 0/5 | 0/5 |
| Explicit website-published owner label / owner email | 0/5 / 0/5 | 1/5 / 1/5 |
| Other senior-management roles, including compound titles | 0/5 | 2/5 |

The baseline contained two raw legacy role-email claims. Only one meets current individual-attribution rules: a department mailbox was not an individual email. Other baseline published addresses lacked named attribution. The final increase is observed in a selected positive cohort with a larger page allowance; it is **not a population estimate or proof of an extraction-only causal improvement**.

| Person field, denominator nine people | Present | Missing |
| --- | --- | --- |
| Publicly attributed work email | 6/9 (66.7%) | 33.3% |
| Published name-associated business phone | 3/9 (33.3%) | 66.7% |
| Company-published professional profile URL | 2/9 (22.2%) | 77.8% |
| Explicit salutation | 0/9 | 100% |
| Name, exact titles, person/position source URLs, collection date and context | 9/9 | 0% |

All five companies have website-published legal names/forms, office/geographic and selected-profile evidence. One has explicit service-area evidence; that field is missing in four of five. Registry statements are website disclosures: **zero companies received independent registry verification**. No employee count, ownership percentage or HR-specific address was manufactured.

### Source-reviewed examples

The separate review checked source contexts, URLs and dates for all nine people and all six accepted emails. The two saved real HTML controls also reproduce the actual `mailto:` and nested-name/title structures. This is a source-evidence review; it is not an independent registry check, mailbox probe or human-certified accuracy study.

| Company / person | Published role evidence | Individual work email | Supporting source |
| --- | --- | --- | --- |
| wendweb GmbH / Erik Wend | Geschäftsführer; Inhaber & Geschäftsführung | erik@wendweb.de | [Legal role](https://www.wendweb.de/impressum), [named email / explicit owner label](https://www.wendweb.de/) |
| wendweb GmbH / Marcus Wend | Geschäftsführer | Empty | [Impressum](https://www.wendweb.de/impressum) |
| casusbene GmbH / Khalil Agheli Zadeh | Geschäftsführer; published SEO-management variants retained | ka@casusbene.com | [Legal role](https://www.casusbene.com/impressum/), [team contact](https://www.casusbene.com/team/) |
| casusbene GmbH / Helena Haude | Head of Design & Projektmanagement | hh@casusbene.com | [Team](https://www.casusbene.com/team/) |
| casusbene GmbH / Ardeshir Teymouri | Head of PPC Marketing; Head of Content Marketing | at@casusbene.com | [Team](https://www.casusbene.com/team/), [different published title](https://www.casusbene.com/kontakt/) |
| asieben GmbH / Hans-Jürgen Müller-Alex | Vertreten durch; Geschäftsführer \| Head of Creative | hjma@asieben.de | [Legal role](https://www.asieben.de/impressum/), [published compound role / mailto](https://www.asieben.de/ueber-uns/) |
| asieben GmbH / Paul Maximilian Alex | Geschäftsführer; Geschäftsführer \| Head of Content | pma@asieben.de | [About / mailto](https://www.asieben.de/ueber-uns/), [named telephone](https://www.asieben.de/kontakt/) |
| keyword GmbH / Dipl.-Phys. Michael Wessel | Geschäftsführer | Empty | [Impressum](https://keyword.gmbh/impressum/) |
| Windrich & Sörgel GmbH & Co. KG / Sebastian Stern | Geschäftsführer claim in general-partner context; relationship needs review | Empty | [Legal context](https://www.windrich-soergel.de/impressum/), [named business contact](https://www.windrich-soergel.de/leistungen/fotografie-videoproduktion/) |

Helena's `+49 (0) 511 340 085 43`, Ardeshir's `+49 (0) 511 340 563 23` and Paul's `0511 79022496` are explicitly published beside their names. They are not independently proven direct-dial lines. Khalil's and Sebastian's repeated company switchboards are withheld from personal telephone fields. Marcus, Michael and Sebastian receive no guessed or generic-to-person email fallback.

Remaining manual-review items are real: the KG/general-partner relationship; which of Ardeshir's differing titles is current or primary; missing individual contacts; and any desired independent identity/ownership checks. Erik's owner label is a published assertion, without an inferred shareholding percentage. wendweb also publishes differently formatted telephone literals, including `4905115547460`; the values and evidence remain separate rather than claiming a corrected/verified number.

### Actual XLSX and history acceptance

`data/executive-validation-accepted-v5/contacts.xlsx` was downloaded from the authenticated production export endpoint. The real workbook reader and OpenXML checks passed: **95,893 bytes, thirteen worksheets, five qualified company rows, nine person rows and six attributed-email rows**. Preview returned the same five qualified companies; its ten-result limit is unchanged. The attributed-email filter returned exactly the three appropriate companies, and other contact filters used the same stored evidence.

All 25 leading headers and appended person/company identifiers were checked. Person names, exact title lists, personal phone/email, their source columns and company links matched the frozen final snapshot. Each accepted email appears once in its person's legacy Contacts row as well; it is not repeated anonymously or copied into a general company email field. All HR-address and unsupported salutation cells are empty. ZIP integrity, literal strings, Unicode, phone/postcode text types, navy/green/amber/banded styles, frozen identifiers, filters and 779 safe HTTP(S) hyperlinks passed. There are **zero formula cells**. Microsoft Excel itself was not launched; compatibility was validated through the standard XLSX/OpenXML structure and actual workbook reader.

Hash comparison verified that the source run configuration/dataset/counters/status, **all 436 source snapshots and all 982 source candidates were unchanged**. Global current-company caches were updated through normal persistence; the historical source snapshots were not rewritten. All intermediate validation runs remain available. Their saved extraction defects should not be treated as current accepted contacts; use the version `.5` acceptance run or a fresh permitted research run.

## Final tests, artifacts and remaining limits

| Exact check | Actual final outcome |
| --- | --- |
| `./scripts/validate-backend.ps1` — fresh isolated PostgreSQL/Valkey, `RUN_INTEGRATION=1`, `pytest -q` | **223 passed in 22.32 seconds**, zero failures/skips; one upstream Starlette/httpx deprecation warning |
| `corepack pnpm typecheck` from `apps/web` | **Passed**, exit 0 |
| `corepack pnpm build` from `apps/web` | **Passed**, production build 9.46 seconds |
| `./scripts/validate-browser.ps1` — `pnpm exec playwright test` against isolated offline fixture stack | **5 passed in 48.9 seconds** |
| Both saved production HTML controls through ordinary extraction with original candidates/profiles/legal forms | **Passed**, correct complete people/roles/contacts, no service-heading or partial-name people |
| `scripts/verify-executive-export.py --revision accepted-v5`, inside current backend container | **Passed**, actual API-downloaded workbook and all person/company/source checks |
| `scripts/prepare-executive-validation.py --revision accepted-v5 --verify-history` | **Passed**, original run + 436 snapshots + 982 candidates unchanged |
| `git diff --check` | **Passed** |

The final backend total includes real PDF/vCard parsing, multi-director/executive roles, ambiguous/private/external-agency contacts, evidence and identity conflicts, academic/Unicode cases, same-name company isolation, persistence/cache merges, suppression, authenticated API filters before pagination, workbook safety and all existing discovery/qualification regressions. Browser workflows cover authentication, filters, jobs, evidence/manual audit, specific review reasons, person/company/unconfirmed contact separation, continuation, responsive details and full XLSX download.

Full logs are `data/executive-backend-tests.log`, `data/executive-browser-tests.log`, `data/executive-typecheck.log`, `data/executive-web-build.log` and `data/executive-production-build.log`. Final observed API records, workbook, completeness summary and historical hashes are under ignored `data/executive-validation-accepted-v5/`. Earlier artifacts and the two raw diagnostic captures remain under the other `data/executive-validation*` folders. Reusing a revision checkpoint does not start another crawl; a new live revision requires an explicit `--start` and refuses any other active research run.

Repeat the final artifact checks without website requests from the repository root:

```powershell
Get-Content scripts/verify-executive-export.py -Raw | docker compose exec -T api python - --revision accepted-v5
Get-Content scripts/prepare-executive-validation.py -Raw | docker compose exec -T api python - --revision accepted-v5 --verify-history
```

The implementation is accepted for **controlled internal evidence review and export**, with the stated gaps. Source availability and publication accuracy remain limited; complex layouts, stale/contradictory pages, unposted emails, blocked sites, scanned documents and unseen identity relationships still require review. The reference workbook was absent, exact visual equivalence is unverified, and no population-wide coverage or independent registry/deliverability accuracy is claimed. No paid APIs, external AI services, subscriptions, automated registry harvesting or new discovery provider was introduced. The production application remains running at `http://localhost:3100`; isolated browser services were stopped without deleting their volumes.
