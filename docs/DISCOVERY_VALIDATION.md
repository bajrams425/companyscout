# CompanyScout discovery diagnosis and controlled validation

Validated locally on 2026-10-29 (Europe/Berlin). These are observed development results, not a production-readiness or completeness claim. No paid API, AI service, registry automation, proxy rotation or access-control bypass was added.

## Observed result

The independent extraction control improved from 0/4 qualified to 4/4 qualified. The final Berlin IT-consulting test processed 50 candidates: **4 qualified, 40 needs review, 6 excluded**. It attempted 20 websites; 13 returned pages. A nonzero result demonstrates the pipeline working on this controlled sample; source coverage and yield remain limited.

## Original ten-candidate run: diagnosis

Run `4447bf62-c80c-46a8-a1f3-ef98599f7d65`, release `2026-10-21.0`, small Berlin Mitte bounding box, four consulting profiles, ten candidates/five websites/three pages per site. Historical snapshots and their original errors are preserved. The original crawler did not retain per-request HTTP status or a page manifest. Impressum discovery below is established from retained company-site evidence URLs; absent evidence is reported as unknown, not as proof a legal notice did not exist. Request aggregates were unreliable across HTTP→HTTPS handlers and failed connections, so they are not reconstructed as exact physical request counts.

Every candidate had a discovered point inside the requested geography. Of five supplied websites all five were attempted: three returned pages and two failed. Five candidates had no supplied website. All three fetched websites yielded legal-notice evidence, but none yielded a selected consulting-profile match. Owner/CEO email absence and optional manual registry verification did not disqualify anyone.

### 1. FS.Art

- Overture category: `business_consulting`. Source ID: `0a01f9b9-e502-4118-b25f-4ced7e071f66`.
- Candidate website: http://www.fs-art.de. Attempted: yes.
- Crawl: website pages returned. HTTP/access errors as saved: None collected. Individual HTTP statuses were not recorded.
- Impressum/legal notice: https://www.fs-art.de/service/impressum/.
- Extracted legal name/form, as originally stored: **Unknown / Unknown**. Registered address: Unknown.
- Register court/type/number: unknown; unknown; unknown.
- Management/ownership roles: Florian Schmid — Inhaber (person). Contacts: email: kontakt@fs-art.de. No direct person email/phone was established.
- Decisions: geography=True; identity=True; matched profiles=None collected.
- Final classification: **needs_review**. Exact original reasons:
  - No selected business-profile evidence found on the company site.
  - Allowed legal form not explicitly established from company legal identity.

### 2. Tsorro Heads Gmbh

- Overture category: `business_consulting`. Source ID: `1b11faa0-48b5-436c-97a1-e6b2de585bc2`.
- Candidate website: None collected. Attempted: no — source supplied no website.
- Crawl: no company-site evidence returned. HTTP/access errors as saved: No website supplied by discovery source.. Individual HTTP statuses were not recorded.
- Impressum/legal notice: none collected; no claim about whether a page exists.
- Extracted legal name/form, as originally stored: **Unknown / Unknown**. Registered address: Unknown.
- Register court/type/number: unknown; unknown; unknown.
- Management/ownership roles: None collected. Contacts: None collected. No direct person email/phone was established.
- Decisions: geography=True; identity=False; matched profiles=None collected.
- Final classification: **excluded**. Exact original reasons:
  - Overture reports permanently closed; this is not registry status.

### 3. Wir Sind Xyz

- Overture category: `business_consulting`. Source ID: `4579bc78-bf45-445a-9556-d134d2d7de56`.
- Candidate website: http://wirsind.xyz/. Attempted: yes.
- Crawl: no company-site evidence returned. HTTP/access errors as saved: Robots redirect limit.. Individual HTTP statuses were not recorded.
- Impressum/legal notice: none collected; no claim about whether a page exists.
- Extracted legal name/form, as originally stored: **Unknown / Unknown**. Registered address: Unknown.
- Register court/type/number: unknown; unknown; unknown.
- Management/ownership roles: None collected. Contacts: None collected. No direct person email/phone was established.
- Decisions: geography=True; identity=False; matched profiles=None collected.
- Final classification: **needs_review**. Exact original reasons:
  - Website unavailable or missing; no website evidence obtained.
  - Candidate-to-website identity is insufficiently corroborated.
  - No selected business-profile evidence found on the company site.
  - Allowed legal form not explicitly established from company legal identity.

### 4. Jump Parks - Trampolinhallenverzeichnis

- Overture category: `business_consulting`. Source ID: `50808598-26bf-4666-afb7-462fcb65c7d4`.
- Candidate website: https://jump-parks.com/?utm_source=google&amp;utm_medium=maps. Attempted: yes.
- Crawl: website pages returned. HTTP/access errors as saved: None collected. Individual HTTP statuses were not recorded.
- Impressum/legal notice: https://jump-parks.com/imprint/.
- Extracted legal name/form, as originally stored: **Vionetic GmbH / GmbH**. Registered address: Unknown.
- Register court/type/number: unknown; unknown; unknown.
- Management/ownership roles: None collected. Contacts: email: hello@jump-parks.com; email: info@jump-parks.com. No direct person email/phone was established.
- Decisions: geography=True; identity=False; matched profiles=None collected.
- Final classification: **needs_review**. Exact original reasons:
  - Candidate-to-website identity is insufficiently corroborated.
  - No selected business-profile evidence found on the company site.

The directory/brand description did not establish the selected consulting services. A plausible operator name alone would not make this a consulting-company match. No identity threshold was lowered to force acceptance.

### 5. Ztebmedia

- Overture category: `b2b_marketing_consultant`. Source ID: `626d4523-a3ba-4dc6-adde-2f8d9d20c47b`.
- Candidate website: None collected. Attempted: no — source supplied no website.
- Crawl: no company-site evidence returned. HTTP/access errors as saved: No website supplied by discovery source.. Individual HTTP statuses were not recorded.
- Impressum/legal notice: none collected; no claim about whether a page exists.
- Extracted legal name/form, as originally stored: **Unknown / Unknown**. Registered address: Unknown.
- Register court/type/number: unknown; unknown; unknown.
- Management/ownership roles: None collected. Contacts: None collected. No direct person email/phone was established.
- Decisions: geography=True; identity=False; matched profiles=None collected.
- Final classification: **needs_review**. Exact original reasons:
  - Website unavailable or missing; no website evidence obtained.
  - Candidate-to-website identity is insufficiently corroborated.
  - No selected business-profile evidence found on the company site.
  - Allowed legal form not explicitly established from company legal identity.

### 6. Cadus Consulting

- Overture category: `business_consulting`. Source ID: `6fd3675d-4eeb-4628-b781-0684823a35db`.
- Candidate website: None collected. Attempted: no — source supplied no website.
- Crawl: no company-site evidence returned. HTTP/access errors as saved: No website supplied by discovery source.. Individual HTTP statuses were not recorded.
- Impressum/legal notice: none collected; no claim about whether a page exists.
- Extracted legal name/form, as originally stored: **Unknown / Unknown**. Registered address: Unknown.
- Register court/type/number: unknown; unknown; unknown.
- Management/ownership roles: None collected. Contacts: None collected. No direct person email/phone was established.
- Decisions: geography=True; identity=False; matched profiles=None collected.
- Final classification: **needs_review**. Exact original reasons:
  - Website unavailable or missing; no website evidence obtained.
  - Candidate-to-website identity is insufficiently corroborated.
  - No selected business-profile evidence found on the company site.
  - Allowed legal form not explicitly established from company legal identity.

### 7. Aurea Wirtschaftsdienste

- Overture category: `business_consulting`. Source ID: `9dc0c966-6687-4cb5-bc08-4a3f155b2a62`.
- Candidate website: http://aurea-wirtschaftsdienste.de/. Attempted: yes; the saved connection failure establishes the attempt despite the old zero counter.
- Crawl: no company-site evidence returned. HTTP/access errors as saved: [Errno 101] Network is unreachable. Individual HTTP statuses were not recorded.
- Impressum/legal notice: none collected; no claim about whether a page exists.
- Extracted legal name/form, as originally stored: **Unknown / Unknown**. Registered address: Unknown.
- Register court/type/number: unknown; unknown; unknown.
- Management/ownership roles: None collected. Contacts: None collected. No direct person email/phone was established.
- Decisions: geography=True; identity=False; matched profiles=None collected.
- Final classification: **needs_review**. Exact original reasons:
  - Website unavailable or missing; no website evidence obtained.
  - Candidate-to-website identity is insufficiently corroborated.
  - No selected business-profile evidence found on the company site.
  - Allowed legal form not explicitly established from company legal identity.

### 8. Sahin-beratung

- Overture category: `business_consulting`. Source ID: `c367b857-f95c-4a89-94e3-8ee4bdd3c0d3`.
- Candidate website: None collected. Attempted: no — source supplied no website.
- Crawl: no company-site evidence returned. HTTP/access errors as saved: No website supplied by discovery source.. Individual HTTP statuses were not recorded.
- Impressum/legal notice: none collected; no claim about whether a page exists.
- Extracted legal name/form, as originally stored: **Unknown / Unknown**. Registered address: Unknown.
- Register court/type/number: unknown; unknown; unknown.
- Management/ownership roles: None collected. Contacts: None collected. No direct person email/phone was established.
- Decisions: geography=True; identity=False; matched profiles=None collected.
- Final classification: **needs_review**. Exact original reasons:
  - Website unavailable or missing; no website evidence obtained.
  - Candidate-to-website identity is insufficiently corroborated.
  - No selected business-profile evidence found on the company site.
  - Allowed legal form not explicitly established from company legal identity.

### 9. BGZ Berliner Gesellschaft für internat. Zusammenarbeit

- Overture category: `business_consulting`. Source ID: `e1c3b217-a7ef-4f97-8941-6bc3525d8050`.
- Candidate website: http://www.bgz-berlin.de. Attempted: yes.
- Crawl: website pages returned. HTTP/access errors as saved: None collected. Individual HTTP statuses were not recorded.
- Impressum/legal notice: https://bgz-berlin.de/impressum/.
- Extracted legal name/form, as originally stored: **Amtsgericht Berlin, AG / AG**. Registered address: Unknown.
- Register court/type/number: Berlin; HRB; 21.
- Management/ownership roles: Nicola Humpert — Geschäftsführerin (person); Land Berlin — Gesellschafter (person); Handwerkskammer Berlin — Gesellschafter (person). Contacts: email: info@bgz-berlin.de. No direct person email/phone was established.
- Decisions: geography=True; identity=True; matched profiles=None collected.
- Final classification: **needs_review**. Exact original reasons:
  - No selected business-profile evidence found on the company site.

The stored `Amtsgericht Berlin, AG` company name/AG form is erroneous: a court abbreviation was misread. `HRB 21 292` was truncated to `21`. `Land Berlin` and `Handwerkskammer Berlin` were incorrectly typed as people. Court-line exclusion, spaced-number parsing and organisation-role typing are fixed; the historical snapshot is not silently rewritten.

### 10. Infofabrik Gmbh

- Overture category: `it_consultant`. Source ID: `ea9ba60e-7c85-43f4-a474-220a7ad0181f`.
- Candidate website: None collected. Attempted: no — source supplied no website.
- Crawl: no company-site evidence returned. HTTP/access errors as saved: No website supplied by discovery source.. Individual HTTP statuses were not recorded.
- Impressum/legal notice: none collected; no claim about whether a page exists.
- Extracted legal name/form, as originally stored: **Unknown / Unknown**. Registered address: Unknown.
- Register court/type/number: unknown; unknown; unknown.
- Management/ownership roles: None collected. Contacts: None collected. No direct person email/phone was established.
- Decisions: geography=True; identity=False; matched profiles=None collected.
- Final classification: **needs_review**. Exact original reasons:
  - Website unavailable or missing; no website evidence obtained.
  - Candidate-to-website identity is insufficiently corroborated.
  - No selected business-profile evidence found on the company site.
  - Allowed legal form not explicitly established from company legal identity.

## Root-cause assessment

| Possible cause | Finding |
|---|---|
| Overture coverage | Material: 5/10 original candidates lacked URLs; category noise and one closed record. This bounded sample cannot establish how complete Overture is for Berlin. |
| Incorrect taxonomy mapping/schema | No evidence of a key/schema error. Official keys, actual v2 taxonomy structs, spatial predicates and saved categories were checked. Provider classifications are candidate hints, not final service evidence. |
| Missing websites | Direct cause for five original records; no guessed domains were added. |
| Access restrictions/timeouts | Two original attempts failed: robots redirect limit and unreachable network. Public IPv4 preference was already fixed; fail-closed robots and network restrictions remain. |
| Impressum discovery | Not the cause for the three originally fetched sites: all yielded legal evidence. Controls exposed a static-homepage legal-link omission and early page-budget reservation that prevented later legal-link discovery. |
| HTML extraction | Confirmed: inline elements split names/roles, document-title/comments contaminated identity, and ordinary legal-address paragraphs were ignored as offices. Multiple legal operators were mixed. |
| Legal-form/register parsing | Confirmed: court AG false match, spaced HR B/HRB numbers truncated, bare labelled number discarded. Missing register type remains unknown; no HRB is inferred. |
| Geography matching | All original candidates passed geography. Controls revealed a CSV false negative when a published business address lacked JSON-LD/address markup. Own legal-business address evidence now matches the imported municipality, with duplicate-name disambiguation. Headquarters and office claims remain separate. |
| Profile matching | Confirmed recall and precision issues: service pages lost out to unrelated links/languages; Unicode hyphens and inline layout were missed. Technical advice may now be evidenced in a single bounded service block. Company branding, generic consultation CTAs and the substring “IT” inside “mit” cannot qualify a profile. |
| Legitimately insufficient evidence | Still material: unreachable/no-URL/unattempted sites, no published allowed legal identity, suspect/closed source records, ambiguous identity, or absent consulting-service evidence remain review/excluded records. |

## Independent real extraction controls

The four names and homepage URLs were supplied through the authenticated CSV import. No expected legal form, management, address, register facts or qualification was injected. All positive facts came from real permitted website responses through the normal RQ job, Scrapy child, production extractor/qualifier, snapshot and XLSX path. The allowed form was strictly GmbH. The geography was a union of the imported Berlin, Karlsruhe, Gummersbach and Monheim am Rhein municipalities, without supplied coordinates.

Per-run limits: four websites, six accepted HTML pages per site, one request at a time, conservative delay, robots/redirect/DNS checks and deadlines. Several diagnostic repair iterations revisited these same four domains; this was not an expansion to more control companies. All run IDs/counts below are retained for audit.

| Run | Qualified / review / excluded | Websites / pages |
|---|---|---|
| `6f80055b-90b6-4bc6-948e-abee32dd9d5f` | 0 / 4 / 0 | 4 / 24 |
| `b190194c-e4c6-432c-b773-6d31e15f291d` | 1 / 3 / 0 | 4 / 24 |
| `0c32cf01-584c-433f-a4c2-7ad77cdbd9c7` | 2 / 2 / 0 | 4 / 24 |
| `954ec7d0-fb07-4049-9dfb-75766eb3291d` | 4 / 0 / 0 | 4 / 24 |
| `bdfea532-0ab6-4dce-9d48-40b0abf07776` | 4 / 0 / 0 | 4 / 24 |

Final control details (company-published facts, not official verification):

| Company | Legal notice | Court / type / number | Published management | Company email / phone | Result |
|---|---|---|---|---|---|
| innoQ Deutschland GmbH | https://www.innoq.com/de/impressum/ | Düsseldorf; HRB; 44126 | Phillip Ghadir — Geschäftsführung; Martina Freers — Geschäftsführung | info@innoq.com; +49 2173 3366 0 | qualified |
| Neofonie GmbH | https://www.neofonie.de/impressum/ | Berlin-Charlottenburg; HRB; 67460 | Nurhan Yildirim — Geschäftsführung; Oliver Paulus — Geschäftsführung | kontakt@neofonie.de; +4930246270 | qualified |
| OPITZ CONSULTING Deutschland GmbH | https://opitz-consulting.com/impressum | Köln; HRB; 76555 | Dr. Sarah Opitz — Geschäftsführer; Tom Gansor — Geschäftsführer | info@opitz-consulting.com; 0049226160010 | qualified |
| inovex GmbH | https://www.inovex.de/de/impressum/ | Mannheim; HRB; 502126 | Stephan Müller — Geschäftsführer; Tobias Joch — Geschäftsführer | info@inovex.de; +49 721 619021-0 | qualified |

INNOQ’s German and Swiss operator sections are now separated: only the German legal identity, German HRB record and its published management are used for the German company. No Swiss support is implied. Neofonie’s service pages and OPITZ’s explicit service metadata provide direct consulting evidence. INNOQ’s service cards explicitly discuss technical architecture/cloud and advice; inovex’s service card explicitly offers digital strategy advice with digitalisation context. This is not inferred from a generic software-development claim or a free consultation button.

The final precision audit narrowed the advisory rule after the controls; the positive control evidence above meets the tightened rule. The final city run also verifies the later representative-title and bare-register-number fixes on real pages. Control snapshots keep their original extractor version; they were not backfilled.

## Controlled Berlin Overture validation

Final run: `a851af04-56cd-4ba9-b3cf-df434d9f3d41`. Imported Berlin municipality, one `IT consulting` profile mapped to `it_consultant`; original supported legal-form allowlist. Published STAC release `2026-10-21.0`. Maximum 50 candidates, 20 website attempts, six accepted HTML pages per website. The shared HTTP/HTTPS request budget is at most 24 transport attempts per website (including robots/redirects/retries), hence at most 480 for this run. Browser rendering stayed disabled.

An initial validation run `b1fbfcf6-aaea-472e-85fe-e98179c9598f` reported six qualified records. Evidence audit found weak branding/CTA matches and template-like legal data. The corrected run reuses **exactly the same 50 source IDs**, confirmed by set equality; discovery breadth was not expanded. An intermediate precision pass and the final field-parsing pass are preserved below. These were repeated requests to the bounded set, not a claimed single crawl.

| Run | Qualified / review / excluded | Attempts / sites with pages / pages |
|---|---|---|
| `b1fbfcf6-aaea-472e-85fe-e98179c9598f` | 6 / 38 / 6 | 20 / 13 / 36 |
| `4e688e18-dbe1-4ac6-aa61-39e9b0d5a02d` | 4 / 40 / 6 | 20 / 13 / 36 |
| `e913125c-e9a0-498d-b043-2bdf88f54103` | 4 / 40 / 6 | 20 / 13 / 36 |
| `a851af04-56cd-4ba9-b3cf-df434d9f3d41` | 4 / 40 / 6 | 20 / 13 / 36 |

Final counters: 50 processed; 15 no supplied website; 13 skipped at the website-attempt limit; 7 attempted sites returned no usable page; 113 recorded transport attempts; 36 pages. The old `unavailable_or_missing` counter (37) combines unavailable, missing and deliberately unattempted records and must not be read as that many failed websites.

Discovery metrics: `{"bytes_downloaded": 8050166, "range_requests": 22, "stac_assets": 1, "row_groups": 5, "seconds": 7.23, "cache_hit": false, "selection": "Bounded regional row groups; websites then source confidence then stable ID. Not a city census.", "candidate_limit_reached": true}`. The final query used the regional candidate cache; its stored extraction metrics describe the original cache creation, not a fresh download. Schema/taxonomy/release validation still ran.

| Overture name | Category | Supplied website | Crawl / legal notice | Decision and exact reasons |
|---|---|---|---|---|
| Berlix Gmbh - Ingenieurbüro | it_consultant | None collected | not attempted; 0 pages; notice=not collected | **needs_review**: No website URL supplied by the discovery source.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Projekt.it - Günter Harke | it_consultant | None collected | not attempted; 0 pages; notice=not collected | **needs_review**: No website URL supplied by the discovery source.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Edv-dienstleistungen Frank Hirtz | it_consultant | None collected | not attempted; 0 pages; notice=not collected | **needs_review**: No website URL supplied by the discovery source.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Cesario Informationstechnologie | it_consultant | http://www.cesario.de/ | attempted; 3 pages; notice=yes | **needs_review**: Allowed legal form not explicitly established from company legal identity. |
| Lingo It | it_consultant | https://www.lingo-it.de/ | attempted; 0 pages; notice=not collected | **needs_review**: Website unavailable: [Errno -2] Name or service not known; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Aspeo Gmbh | it_consultant | https://www.aspeo.de/ | attempted; 0 pages; notice=not collected | **needs_review**: Website unavailable: Robots redirect limit.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Blisse Systemhaus Gmbh | it_consultant | https://www.blisse.de/ | attempted; 2 pages; notice=yes | **qualified**: All required evidence gates passed; manual registry verification remains optional. |
| Hybridsoft Gmbh L Finkcompliance.com | it_consultant | https://finkcompliance.com/ | not attempted; 0 pages; notice=not collected | **excluded**: Overture reports permanently closed; this is not registry status. |
| Bnc Network Consult Gmbh | it_consultant | https://www.bnc.info/ | attempted; 0 pages; notice=not collected | **needs_review**: Website unavailable: Robots redirect limit.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Kehrbeck It-service Und -consulting | it_consultant | http://kehrbeck-itsc.de/ | attempted; 4 pages; notice=yes | **needs_review**: Conflicting company identity evidence requires review. |
| Krönert Consulting | it_consultant | None collected | not attempted; 0 pages; notice=not collected | **excluded**: Overture reports permanently closed; this is not registry status. |
| Prokisch Consulting Gmbh | it_consultant | https://www.prokisch-consulting.de/ | attempted; 2 pages; notice=yes | **needs_review**: No selected business-profile evidence found on the visited company pages: IT consulting. |
| Roland Kuesters | it_consultant | None collected | not attempted; 0 pages; notice=not collected | **needs_review**: No website URL supplied by the discovery source.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| It-service Now | it_consultant | https://www.it-service-now.de/ | attempted; 0 pages; notice=not collected | **needs_review**: Website unavailable: Robots redirect limit.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Andreas Küst – It Systemberatung | it_consultant | http://kuest-it.de/ | attempted; 0 pages; notice=not collected | **needs_review**: Website unavailable: Robots redirect limit.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Canary-it | it_consultant | None collected | not attempted; 0 pages; notice=not collected | **needs_review**: No website URL supplied by the discovery source.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Pit Services | it_consultant | https://pitservices.de/ | attempted; 5 pages; notice=yes | **qualified**: All required evidence gates passed; manual registry verification remains optional. |
| Thomas Feierabend | it_consultant | None collected | not attempted; 0 pages; notice=not collected | **needs_review**: No website URL supplied by the discovery source.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Interroy Healthcare Gmbh | it_consultant | https://www.interroy-healthcare.de/ | attempted; 4 pages; notice=yes | **qualified**: All required evidence gates passed; manual registry verification remains optional. |
| Sysping Network Gmbh | it_consultant | None collected | not attempted; 0 pages; notice=not collected | **excluded**: Overture reports permanently closed; this is not registry status. |
| Harz Data | it_consultant | http://harzdata.de/ | attempted; 1 pages; notice=not collected | **needs_review**: No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Graphics &amp; Technology | it_consultant | http://www.gtberlin.de/ | attempted; 1 pages; notice=not collected | **needs_review**: Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Befo-berlin Forum E. K. | it_consultant | http://www.befo.de/ | attempted; 2 pages; notice=yes | **needs_review**: No selected business-profile evidence found on the visited company pages: IT consulting. |
| Secotrust It Gmbh &amp; Co. Kg | it_consultant | http://www.secotrust.de/ | attempted; 0 pages; notice=not collected | **needs_review**: Website unavailable: Robots redirect limit.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Bitlane | it_consultant | https://bitlane.net/ | attempted; 0 pages; notice=not collected | **needs_review**: Website unavailable: Robots redirect limit.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Sam 97 Gmbh | it_consultant | http://www.sam97.de/ | attempted; 3 pages; notice=yes | **needs_review**: Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting. |
| It-center.berlin | it_consultant | http://it-center.berlin/ | not attempted; 0 pages; notice=not collected | **excluded**: Overture reports permanently closed; this is not registry status. |
| Hasocon Dipl.-inform. Stefan Rughöft | it_consultant | http://www.hasocon.de/ | attempted; 1 pages; notice=not collected | **needs_review**: Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Motivo1 Ug (haftungsbeschränkt) | it_consultant | None collected | not attempted; 0 pages; notice=not collected | **excluded**: Overture reports permanently closed; this is not registry status. |
| Jim Schaedla | it_consultant | http://schaedla.net/ | not attempted; 0 pages; notice=not collected | **needs_review**: Website not attempted: configured website-attempt limit reached.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Ingenieurbüro Blaschke - Comos Customizing | it_consultant | http://www.cae-edv.de/ | not attempted; 0 pages; notice=not collected | **needs_review**: Website not attempted: configured website-attempt limit reached.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Dipl. Kfm. Frank Dietrich Datentechnik | it_consultant | http://www.dd-tech.de/ | not attempted; 0 pages; notice=not collected | **needs_review**: Website not attempted: configured website-attempt limit reached.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Biermann + Siems Gbr (neu) | it_consultant | None collected | not attempted; 0 pages; notice=not collected | **excluded**: Overture reports permanently closed; this is not registry status. |
| Fstream | it_consultant | https://www.fstream.io/ | not attempted; 0 pages; notice=not collected | **needs_review**: Website not attempted: configured website-attempt limit reached.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Selgri | it_consultant | None collected | not attempted; 0 pages; notice=not collected | **needs_review**: No website URL supplied by the discovery source.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Hanse Development Gmbh | it_consultant | None collected | not attempted; 0 pages; notice=not collected | **needs_review**: No website URL supplied by the discovery source.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Öbuv Edv/it Sachverständiger Norbert Vogel | it_consultant | http://www.sv-norbert-vogel.de/ | not attempted; 0 pages; notice=not collected | **needs_review**: Website not attempted: configured website-attempt limit reached.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Planetary Systems It Gmbh | it_consultant | https://www.planetary-systems.de/ | not attempted; 0 pages; notice=not collected | **needs_review**: Website not attempted: configured website-attempt limit reached.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Open-eye | it_consultant | http://elmar-eigner.de/ | not attempted; 0 pages; notice=not collected | **needs_review**: Website not attempted: configured website-attempt limit reached.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Schmidt Edv-beratung | it_consultant | https://schmidt-edv-beratung.de/ | not attempted; 0 pages; notice=not collected | **needs_review**: Website not attempted: configured website-attempt limit reached.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Dwf Datenverarbeitung Wirtschaft Finanzdienstleistungen Gmbh | it_consultant | http://www.dwf-berlin.de/ | not attempted; 0 pages; notice=not collected | **needs_review**: Website not attempted: configured website-attempt limit reached.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| HCL-LAB GmbH | it_consultant | https://www.hcl-lab.de/ | attempted; 3 pages; notice=yes | **needs_review**: No selected business-profile evidence found on the visited company pages: IT consulting. |
| Lahr Edv-systeme | it_consultant | http://www.lahr-edv.de/ | not attempted; 0 pages; notice=not collected | **needs_review**: Website not attempted: configured website-attempt limit reached.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Dsvb Gmbh | it_consultant | None collected | not attempted; 0 pages; notice=not collected | **needs_review**: No website URL supplied by the discovery source.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| 3t-it-service | it_consultant | None collected | not attempted; 0 pages; notice=not collected | **needs_review**: No website URL supplied by the discovery source.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| It4u Berlin | it_consultant | http://it4u-berlin.com/ | not attempted; 0 pages; notice=not collected | **needs_review**: Website not attempted: configured website-attempt limit reached.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Wedoit Opensource | it_consultant | https://wedoit-opensource.com/ | not attempted; 0 pages; notice=not collected | **needs_review**: Website not attempted: configured website-attempt limit reached.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| net-brain IT Consulting GmbH | it_consultant | http://www.net-brain.it/ | attempted; 5 pages; notice=yes | **qualified**: All required evidence gates passed; manual registry verification remains optional. |
| Phlux Gmbh | it_consultant | http://www.phlux.de/ | not attempted; 0 pages; notice=not collected | **needs_review**: Website not attempted: configured website-attempt limit reached.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |
| Myitsolutions Gmbh | it_consultant | None collected | not attempted; 0 pages; notice=not collected | **needs_review**: No website URL supplied by the discovery source.; Candidate-to-website identity is insufficiently corroborated.; No selected business-profile evidence found on the visited company pages: IT consulting.; Allowed legal form not explicitly established from company legal identity.; No Impressum/legal notice fetched within the crawl limits. |

### HTTP/access outcomes for every attempted website

HTTP responses are the actual bounded transport trace, including robots and redirects. A robots restriction is distinguished from a missing website and the crawl cap.

| Company | HTTP status counts | Errors / termination | Fetched pages |
|---|---|---|---|
| net-brain IT Consulting GmbH | {'301': 6, '200': 8} | None collected | https://net-brain.it/; https://net-brain.it/impressum/; https://net-brain.it/kontakt/; https://net-brain.it/it-beratung/; https://net-brain.it/it-beratung/beratung/ |
| Pit Services | {'301': 2, '200': 7} | None collected | https://www.pitservices.de/; https://www.pitservices.de/imprint; https://www.pitservices.de/contact; https://www.pitservices.de/services; https://www.pitservices.de/about |
| Interroy Healthcare Gmbh | {'200': 5} | None collected | https://www.interroy-healthcare.de/; https://www.interroy-healthcare.de/impressum.html; https://www.interroy-healthcare.de/kontakt.html; https://www.interroy-healthcare.de/ueber-uns.html |
| Blisse Systemhaus Gmbh | {'301': 3, '200': 4} | None collected | https://blisse.de/; https://blisse.de/impressum/ |
| Kehrbeck It-service Und -consulting | {'404': 1, '200': 4} | None collected | http://kehrbeck-itsc.de/; http://kehrbeck-itsc.de/kontakt/Kontakt.html; http://kehrbeck-itsc.de/leistungen/Leistungen.html; http://kehrbeck-itsc.de/ueber-uns/About-Us.html |
| Cesario Informationstechnologie | {'301': 2, '200': 5} | None collected | https://www.cesario.de/; https://www.cesario.de/impressum.html; https://www.cesario.de/index.html |
| Hasocon Dipl.-inform. Stefan Rughöft | {'301': 2, '404': 3, '200': 1} | HTTP 404: https://www.hasocon.de/impressum | https://www.hasocon.de/ |
| Befo-berlin Forum E. K. | {'301': 2, '404': 3, '200': 2} | HTTP 404: https://befo.de/kontakt.html | https://befo.de/; https://befo.de/impressum |
| HCL-LAB GmbH | {'200': 4} | None collected | https://www.hcl-lab.de/; https://www.hcl-lab.de/impressum; https://www.hcl-lab.de/kontakt |
| Prokisch Consulting Gmbh | {'200': 3} | None collected | https://www.prokisch-consulting.de/; https://www.prokisch-consulting.de/impressum |
| Harz Data | {'301': 2, '404': 3, '200': 1} | HTTP 404: https://harzdata.de/impressum | https://harzdata.de/ |
| Sam 97 Gmbh | {'301': 2, '404': 2, '200': 3} | None collected | https://sam97.de/; https://sam97.de/impressum.html; https://sam97.de/profil.html |
| Graphics &amp; Technology | {'404': 2, '200': 1} | HTTP 404: http://www.gtberlin.de/impressum | http://www.gtberlin.de/ |
| Bnc Network Consult Gmbh | {'301': 4} | Robots redirect limit. | None collected |
| Aspeo Gmbh | {'301': 4} | Robots redirect limit. | None collected |
| Andreas Küst – It Systemberatung | {'301': 6, '200': 1} | Robots redirect limit. | None collected |
| Secotrust It Gmbh &amp; Co. Kg | {'200': 1, '301': 5} | Robots redirect limit. | None collected |
| Lingo It | {'network error': 1} | [Errno -2] Name or service not known | None collected |
| It-service Now | {'301': 4} | Robots redirect limit. | None collected |
| Bitlane | {'301': 4} | Robots redirect limit. | None collected |

### Verified positive examples in the city sample

The legal identity and consulting evidence were inspected. “Verified” here means agreement with the collected company-site evidence; it does not mean a Handelsregister check.

| Legal company | Published register details | Published leadership / representation (actual title) | Legal evidence |
|---|---|---|---|
| net-brain IT Consulting GmbH | Charlottenburg; unknown type; 74154 | Lorenz Buchberger — Vertreten durch; Daniela Thost — Vertreten durch | https://net-brain.it/impressum/ |
| pit services GmbH | Charlottenburg; HRB; 203631B | Sebastian Pötter — Vertreten durch; Niclas Jüterbock — Geschäftsführer | https://www.pitservices.de/imprint |
| interroy healthcare GmbH | Lüneburg; HRB; 209655 | Christian Roy — Vertreten durch; Benjamin Zeising — Vertreten durch | https://www.interroy-healthcare.de/impressum.html |
| BLISSE Systemhaus GmbH | Charlottenburg; HRB; 43090 | Hartmut Blisse — Vertreten durch | https://blisse.de/impressum/ |

Kehrbeck remains a review record despite a published GmbH name and advisory services: the contact/legal source contained an example-like street together with sequential example register/phone values. These facts are flagged as conflicting/uncertain source evidence; no official registry failure or illegality is asserted. A generic CTA is not sufficient consulting evidence, and a firm’s own “Consulting” brand does not independently establish its service profile.

net-brain publishes a register number without an explicit register type. The number is retained while the type remains unknown. Published “Vertreten durch” names are now recorded with that actual representative title; they are not renamed CEO or managing director.

The contact-association audit also caught a compact legal article containing two representatives followed by the company telephone. That number had been assigned to both people. Only explicit person cards can now establish direct work numbers; the central company number remains a company contact. Frozen earlier snapshots retain the originally observed error, while the final run and regression test verify the correction.

## Field availability / missing-field rates

These are populated-field rates, not accuracy probabilities or estimates for every business in Berlin. Unknown is counted as missing. The all-candidate column includes deliberate website-cap skips and no-URL records. The fetched-site column isolates actual extraction opportunity. Ownership/shareholder and named-person direct contacts are optional and do not affect qualification.

Office/location evidence includes Overture place-location claims, even for unattempted/excluded candidates; a populated location is not independent confirmation of an active legal company.

| Field | Final controls | All city records | City records with pages | Qualified city companies |
|---|---|---|---|---|
| Legal name | 4/4 present; 0% missing | 9/50 present; 82% missing | 9/13 present; 31% missing | 4/4 present; 0% missing |
| Allowed legal form | 4/4 present; 0% missing | 9/50 present; 82% missing | 9/13 present; 31% missing | 4/4 present; 0% missing |
| Published legal/business address | 4/4 present; 0% missing | 8/50 present; 84% missing | 8/13 present; 38% missing | 4/4 present; 0% missing |
| Office/location evidence | 4/4 present; 0% missing | 50/50 present; 0% missing | 13/13 present; 0% missing | 4/4 present; 0% missing |
| Selected business profile | 4/4 present; 0% missing | 7/50 present; 86% missing | 7/13 present; 46% missing | 4/4 present; 0% missing |
| Register court | 4/4 present; 0% missing | 6/50 present; 88% missing | 6/13 present; 54% missing | 4/4 present; 0% missing |
| Register type | 4/4 present; 0% missing | 4/50 present; 92% missing | 4/13 present; 69% missing | 3/4 present; 25% missing |
| Register number | 4/4 present; 0% missing | 5/50 present; 90% missing | 5/13 present; 62% missing | 4/4 present; 0% missing |
| Published leadership / representation roles | 4/4 present; 0% missing | 7/50 present; 86% missing | 7/13 present; 46% missing | 4/4 present; 0% missing |
| Owner/shareholder entities | 0/4 present; 100% missing | 1/50 present; 98% missing | 1/13 present; 92% missing | 0/4 present; 100% missing |
| Company email | 4/4 present; 0% missing | 12/50 present; 76% missing | 12/13 present; 8% missing | 4/4 present; 0% missing |
| Company-site phone | 4/4 present; 0% missing | 9/50 present; 82% missing | 9/13 present; 31% missing | 4/4 present; 0% missing |
| Explicitly associated person email | 0/4 present; 100% missing | 0/50 present; 100% missing | 0/13 present; 100% missing | 0/4 present; 100% missing |
| Explicitly associated person phone | 0/4 present; 100% missing | 0/50 present; 100% missing | 0/13 present; 100% missing | 0/4 present; 100% missing |
| Explicit geographic service area | 0/4 present; 100% missing | 0/50 present; 100% missing | 0/13 present; 100% missing | 0/4 present; 100% missing |

## Changes implemented

- Crawl frontier schedules the next best page dynamically, so links found later can take priority. Legal/contact pages are fetched once before service pages; news/training/reference paths and redundant language variants do not consume the first small page budget. One conventional `/impressum` probe is allowed only when a homepage provides no legal link, under the same robots, SSRF, redirect and request limits.
- Actual request/page manifests and extractor/crawler versions persist with each result. HTTP/HTTPS share one request/byte budget. Missing websites, source closure, network failure and website-cap skips have distinct reasons.
- Visible body blocks preserve inline elements, ignore document-head titles/comments as legal identity, and separate multiple published legal operators. German legal entity selection does not mix Swiss managers/contact details into the German operator.
- Complete spaced register values and HR B notation are parsed; explicitly labelled bare numbers remain separate from an unknown type. Court abbreviations do not become company legal forms.
- Published legal-business address blocks can establish CSV office evidence, with municipality-name disambiguation. This records company-published addresses, not independent registry verification or nationwide service.
- Profile evidence handles typography and explicit technical/advisory terms within a bounded visible service block. Head metadata can support service claims but never supplies a legal company name. Branding, weak CTAs and substring accidents are rejected; source-template conflicts require review.
- Organisation shareholders remain organisations; published representative titles and multiple names are preserved without inferring CEO/ownership. Named-looking unassociated business emails are separated from general company email in UI/XLSX. Geographic service areas need explicit area wording; a technical paragraph containing “betreuen” alone is insufficient.
- Fresh and cached data use the same qualification function. Old extractor versions are not silently reused after a parser change. Historical run snapshots remain frozen.
- Discovery keeps the exact taxonomy/spatial filters and resource limits while prioritising usable supplied websites/source confidence within bounded row groups. It never guesses a domain or rejects a candidate merely for missing GmbH in its display name.
- Review cards and company detail show exact reasons as lists, plus crawl errors/visited pages. Plain published office addresses now render in company detail.

## Tests and workbook validation

- Backend: **45 passed**. Includes real PostgreSQL/Valkey/RQ persistence, migrations, snapshots, suppression, cancellation, source parsing, SSRF, qualification and new extraction/frontier/profile precision regressions.
- Browser: **2 passed**. Login → filters → real job transport → fixture evidence/manual audit → valid XLSX, plus a normal CSV no-website run verifying specific reason text on card and detail. Fixture results are isolated in `companyscout-test`, never substituted for live runs.
- Nuxt typecheck and production Docker/Nuxt builds executed successfully; final statuses are recorded in local validation logs. The backend still emits the upstream Starlette/httpx TestClient deprecation warning.
- Real control and city workbooks were opened as ZIPs, checked for CRC errors, parsed as worksheet XML, checked for formula injection and matched against stored qualified/review counts:

```json
{
  "control-baseline": {
    "bytes": 35421,
    "sheets": {
      "Companies": 0,
      "Contacts": 39,
      "Sources": 127,
      "Run details": 10,
      "Licences and notices": 6,
      "Needs review": 4
    },
    "crc": "valid",
    "formulas": 0
  },
  "control-fixed": {
    "bytes": 36554,
    "sheets": {
      "Companies": 4,
      "Contacts": 39,
      "Sources": 143,
      "Run details": 10,
      "Licences and notices": 6,
      "Needs review": 0
    },
    "crc": "valid",
    "formulas": 0
  },
  "overture": {
    "bytes": 67349,
    "sheets": {
      "Companies": 4,
      "Contacts": 42,
      "Sources": 283,
      "Run details": 10,
      "Licences and notices": 133,
      "Needs review": 40
    },
    "crc": "valid",
    "formulas": 0
  }
}
```

Reproduction (from the repository root, with Docker and the imported geography):

```powershell
docker compose up -d --build
./scripts/validate-discovery.ps1 -Phase control-baseline
./scripts/validate-discovery.ps1 -Phase control-fixed
./scripts/validate-discovery.ps1 -Phase overture
docker compose run --rm --no-deps -e RUN_INTEGRATION=1 api python -m pytest -q -p no:cacheprovider
./scripts/validate-browser.ps1 -Port 3101
```

The baseline command now exercises the current parser; historical pre-fix outcomes require the retained snapshots/artifacts, not an unsafe production bypass. Scripts create random temporary validation login credentials in memory. Raw JSON/XLSX/log artifacts live under ignored `data/discovery-validation` and `data/discovery-*.log`; no credentials are written to this report. `inspect-discovery-run.py` is read-only and exports candidate/snapshot diagnostics for a run ID.

## Remaining limitations

- The 50-record set is a capped regional selection, not an exhaustive city census or a random sample. Early row-group selection, missing/provider-stale URLs and provider category noise still limit recall. Prioritising available websites helps a bounded run but makes its missing-URL rate unrepresentative of all Overture records.
- Only twenty of the supplied websites were attempted, intentionally. Unattempted records remain reviewable; they are not described as blocked or nonexistent. Robots restrictions, redirects, network/TLS failures and the absence of JavaScript rendering still limit available content.
- Deterministic DOM/keyword rules cannot guarantee every management role, direct email, address variant or service speciality from arbitrary layouts. Optional fields remain unknown. Public business-phone values may include central/support numbers; a number is not promoted to a person without explicit context.
- Company legal pages are source statements, not independent registry proof. Suspicious or conflicting source content remains visible and requires review. No mailbox probing, guessed emails, automated register queries or marketing-consent inference exists.
- BKG VG250 is generalised at 1:250,000. Overture office provenance and registered headquarters stay distinct; a headquarters outside Berlin does not by itself negate an evidenced Berlin branch.
- Positive extraction and nonzero city results are demonstrated. This does not establish comprehensive discovery, high yield at scale, production security certification or a substitute for human evidence review.
