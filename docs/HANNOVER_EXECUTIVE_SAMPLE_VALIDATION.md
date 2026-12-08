# Hannover executive-contact sample validation

Completed **20 November 2026, Europe/Berlin**. This is a fixed sample of ten real companies, not an estimate of complete Hannover or German coverage. No email was queued or sent during this validation. The sender remains paused and prospect sending disabled.

## Selection before contact inspection

Source run: **`93c101c5-a347-454b-8315-375bb4e1a90b`**, “Company research · 3.11.2026”, completed with warnings. Its retained population contains 69 qualified companies, 575 review results and 25 excluded results.

Saved filters:

- Germany → Niedersachsen → Hannover municipality, area ID `municipality:032410001001`.
- **Both Overture and OpenStreetMap**, using the retained source releases and attributions.
- **Marketing agencies & services**: `marketing_agency`, `advertising_agency`, `internet_marketing_service`, `b2b_marketing_consultant`.
- Existing legal-form allowlist: GmbH, UG (haftungsbeschränkt), AG, OHG, KG, GmbH & Co. KG, e.K.
- Original limits: 1,000 candidates, target 500, 20 website attempts, eight pages per site; refresh disabled in the original run.

The eligible sampling population was its qualified, retained, unsuppressed companies. Company IDs were sorted by `SHA256("CompanyScout Hannover executive sample 2026-11-20 v1|" + company_id)`, then the first ten were frozen. No person or email fields were queried before this selection was written. There was no replacement for missing fields or later conflicts. The manifest is `data/executive-sample-20261120/selection.json`.

The fixed companies, in sampling order, are Aufgesang GmbH; Harting & Tovar GmbH; NYB - Not Your Business GmbH; ff.mediengestaltung GmbH; testimonials.de GmbH; Bytekonzept Medienagentur GmbH; Medianest GmbH; HUisHU. Digitale Kreativagentur GmbH; Dievision Agentur für Kommunikation GmbH; casusbene GmbH.

## Bounded current-source validation

Most retained facts dated from 3 November and used an older extractor. A separate audit run, **`5ff97d69-b295-4399-9a89-89dc0d448b7a`**, refreshed only these ten genuine stored discovery candidates. It reused discovery provenance and did not query Overture/OSM again. No extracted results were injected. The ordinary production worker performed crawling, extraction, qualification and its initial export.

Limits were reduced to ten candidates, ten website attempts, eight pages per site, and the existing maximum 30 HTTP requests per company at that page limit. Existing robots, fail-closed access handling, SSRF restrictions, 1.5-second base delay, adaptive delays, timeouts, host restrictions and concurrency one remained active.

Actual run: **10 processed, 10 website attempts, 53 collected pages, 92 HTTP requests, 109.63 seconds**, peak sampled child RSS 99.1 MiB. All ten websites supplied pages; no blocked sources, crawl errors or run warnings were recorded. The unchanged qualification pipeline classified all ten as qualified. That classification does not by itself verify management, email attribution or the Hannover office claim discussed below.

## Actual reviewed results

| Measure | Result |
| --- | ---: |
| Companies reviewed | 10 |
| Companies with identified executives/upper management | 8 |
| Executives/upper-management people | 15 |
| Other named company representative, not counted as management | 1 |
| Total named contact rows | 16 |
| Executives with published individual business email | 4 |
| Companies with such published emails | 2 |
| Executives with generated, unverified suggestions | 1 |
| Executives with no suitable individual email | 10 |
| All contact rows with blank individual email, including the representative | 11 |
| Companies without any published/generated individual address in this sample | 8 |
| Companies with general company email | 10 |

The 15 management people comprise 12 managing directors and three other senior-management people. Counts are per person unless explicitly labeled per company. A general mailbox is not counted as an individual's business email.

| Company | Published management/role evidence | Individual-email result / limitation |
| --- | --- | --- |
| Aufgesang | Leon Fricke — Head of Performance-Marketing; literal published name **Ulf-Hendrik-Schrader** — Geschäftsführer. [Legal notice](https://www.aufgesang.de/impressum/), [company page](https://www.aufgesang.de/ueber-uns/). | Neither has a suitable individual email. The hyphenated literal was preserved; no first/last-name split was invented for generation. |
| Harting & Tovar | Detlef Harting and Jeanine Tovar — Geschäftsführung; team page also explicitly labels Geschäftsführer/Geschäftsführerin. [Legal notice](https://www.harting-tovar.de/impressum), [team](https://www.harting-tovar.de/team). | `bio@` is general company contact, not individual or pattern support. Both individual emails remain blank. |
| NYB - Not Your Business | No executive was established from the bounded material. [Website](https://www.nyb.agency/). | Unknown executive/person email. `office@` remains general company email. This is not proof that no management exists. |
| ff.mediengestaltung | Ulysses Erhardt — Geschäftsführung. [Legal notice](https://ff-gmbh.de/Wichtiges/ff-impressum.html). | Individual email blank; `info@` general only. Published seat/address is Wienhausen, not a verified Hannover headquarters. |
| testimonials.de | Daniel Hoppmann — exact wording **Vertreten durch**. [Legal notice](https://testimonials.de/impressum). | Company representative only; director/CEO/ownership status is unestablished. Not eligible for a management-target naming inference. |
| Bytekonzept | Eduard Kramer — Geschäftsführung. [Legal notice](http://www.bytekonzept.de/impressum.html). | No supported individual email; `kontakt@` remains general. A shared central telephone is not presented as his direct line. |
| Medianest | Anna Nest and Fabian Nest explicitly named in the managing-director group. [Legal notice](https://www.medianest.de/impressum). | Fabian's `fabian@medianest.de` is directly attributed in [the named contact publication](https://www.medianest.de/leistungen/chatgpt-ads). Anna has one generated suggestion, described below. |
| HUisHU | Daniel Huke and Simon Huke — Geschäftsführung. [Legal notice](https://www.huishu-agentur.de/impressum/). | No individual email; `info@` general only. Overlapping company-name substrings are not treated as two distinct legal operators. |
| Dievision | Axel Kempen and Dr. Stephan May — Geschäftsführer. [Legal notice](https://dievision.de/impressum/). | `hallo@dievision.de` is general company email, not May's personal address. Both individual emails remain blank. |
| casusbene | Khalil Agheli Zadeh — Geschäftsführer/Head of SEO; Ardeshir Teymouri — two published Head roles; Helena Haude — Head of Design & Projektmanagement. [Team](https://www.casusbene.com/team/), [contact](https://www.casusbene.com/kontakt/), [legal notice](https://www.casusbene.com/impressum/). | Published individual emails: `ka@`, `at@`, `hh@` at `casusbene.com`, with named-source associations. No deliverability claim. |

Source URLs, actual retrieval dates, exact role strings, supporting contexts and classifications are retained in the workbook. Source collection was on 20 November Berlin time; UTC timestamps near the preceding midnight remain recorded exactly. Website publication establishes the displayed association, not independent registry verification, ownership, shareholding, consent or guaranteed current employment beyond that publication.

### Generated suggestion

**Anna Nest → `anna@medianest.de`** is `generated_pattern`, `Generate=true`, `generated_unverified`, **low evidence**, review required, not sending eligible. The observed pattern is **`first`**, on the exact domain `medianest.de`, with **one distinct supporting person**: Fabian Nest → `fabian@medianest.de`. Its source is the actual named-role-email context at `https://www.medianest.de/leistungen/chatgpt-ads`, collected `2026-11-19T23:57:39.910122+00:00`. Anna's company/management affiliation is separately evidenced by the legal notice.

No mailbox existence, deliverability, consent or personal publication is claimed for Anna's suggestion. Her direct email-publication source cell stays empty. The supporting example's own URL/date/name/email are exported as inference support, not as publication of Anna's address. Repeated pages do not count as multiple independent examples. Hendrik Scheitz's named Accountdirector contact remains retained but is not automatically promoted to upper management or used as an invented additional management example.

Other unresolved cases remain blank. The existing engine withholds Ulf's name transformation and cases without usable named examples; it does not derive individual addresses from `info@`, `office@`, `bio@`, `hallo@` or `kontakt@`.

## Important conflicts and limitations

- **ff.mediengestaltung:** Overture supplies Landwehrstraße 77, Hannover; the current legal notice states Mittelweg 11, 29342 Wienhausen, and seat Wienhausen. The workbook presents Wienhausen as the published address and separately retains the discovery office. A current Hannover branch relationship requires human verification. No independent register check was performed.
- **casusbene:** Ardeshir is labeled Head of PPC Marketing on the team page and Head of Content Marketing on the contact page. Both published titles/sources remain; the validation does not silently choose one or decide whether these are dual duties or an outdated page. Khalil's shared company telephone is not promoted to a verified personal line.
- **NYB:** the bounded capture did not establish an executive. **testimonials.de:** representation wording does not establish director/CEO status. Neither company was replaced to improve percentages.
- Some named mobile values remain in retained contact contexts without accepted person-specific direct-phone attribution. This email/role validation does not claim a complete personal-telephone audit.
- No sources were blocked in this particular ten-company run. This does not remove robots/access/coverage limitations for other companies.

## Generic corrections and testing

The audit found five omitted directors and one omitted published director email in already collected source evidence. The immutable canonical reader now recovers narrowly supported first-party legal management claims, including explicit plural/comma lists and the hyphenated literal. Contact email recovery requires a corroborated legal manager, exact own domain, dated bounded named-contact proof and no conflicting/generic/shared/third-party attribution. It does not modify stored historical roles/evidence or qualification standards. Latest capture checks prevent resurrecting an older-only management/email claim when newer evidence exists; former-role words remain excluded. Contact version is `2026-11-20.1`.

The exporter previously omitted naming-pattern provenance. It now appends pattern, recorded support count, review status/reasons and supporting URLs, with named examples and dated evidence in existing source sheets. It keeps generated target publication URLs blank, preserves frozen-role sources, enforces individual versus general/department address kind, and applies current email/phone privacy suppression to nested retained proof copies. Export version is `2026-11-20.1`.

| Validation | Actual outcome |
| --- | --- |
| Focused retained-management/executive/pattern tests after temporal/former guards | 108 passed |
| Focused export/pattern tests during development | 58 passed before the final preservation edge case; superseded by full suite |
| Authoritative fresh isolated full backend suite | **379 passed**, no failures/skips, 53.61s; one upstream test-client deprecation warning |
| Authoritative full browser suite against final cold-imported backend source and unchanged frontend image | **7 passed**, 50.1s |
| Actual authenticated application API → RQ export → authenticated XLSX download | HTTP 200, export version 2 |
| Actual file reconciliation | 10 company rows, 16 person rows, 389 source rows, 13 sheets; Generate adjacent to Email on both contact sheets; 4 false, 1 true, 11 blank |
| Native Microsoft Excel inspection | Read-only open, macros disabled, links disabled; navy/white headers, green/amber status fills, filters and frozen panes verified; native rendered previews inspected |
| Artifact integrity | 112,764 bytes, SHA-256 `f3f245113fab8e8406d1980720319af289d1f279e2e10322d53c73952c576b6b`; unchanged after native inspection; zero formula cells |
| Preservation | All 669 parent snapshots and 837 parent candidates plus parent metadata unchanged by hashes. Original message hashes, existing contact counts/DNC/timestamps and suppression rows unchanged |

The existing outreach API synced only these ten companies' canonical contacts and retained generated/withheld pattern results. The 16 new sample contacts have **zero sends recorded in CompanyScout**; that does not assert anything about mail sent outside the application. The previously authorized test contact remains at **three accepted sends**, unsubscribed, with its original stop time. No prospect permission was asserted and no message enqueue endpoint was invoked. Temporary validation authentication used an existing administrator with a short-lived in-memory session, revoked after downloading; no account password was changed.

Backend/browser tests used separate fresh databases, no production mail-secret mount and offline research fixtures. Those services were stopped with volumes preserved. The running API/worker use the tested code; no frontend/dependency upgrade was made. Logs and exact runner scripts are under `data/executive-sample-20261120/backend-validation/` and `browser-20261120001446/`. Actual native QA is under `native-qa/`; sample/workbook verification is `verification.json`.

## Delivered workbook

- Application download, requiring normal sign-in: `http://localhost:3100/api/exports/079ebf09-3384-4d17-a112-8c3f225f250f`.
- Run in the application: `5ff97d69-b295-4399-9a89-89dc0d448b7a`.
- Local copy: `outputs/5ff97d69-executive-hannover-20261120/CompanyScout-Hannover-10-companies.xlsx`.

This is the application's actual styled export, not a manually assembled substitute. Unknown values remain empty. Source evidence, publication status, Generate, sent count, Do not contact and Reason remain distinct. No paid API, external AI service, new discovery query or email send was used.
