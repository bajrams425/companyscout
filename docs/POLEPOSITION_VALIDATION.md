# PolePosition validation

Validation completed **2026-11-02, Europe/Berlin**; collection began on 2026-11-01. Exact source retrieval dates remain in evidence as UTC timestamps. Production FastAPI/RQ/Scrapy extraction, qualification, authentication and XLSX export were used. No expected registration/contact fields were inserted into production records. No paid API, AI model, new discovery provider, robots bypass or registry harvesting was added.

## PASS/FAIL decisions

| Check | Actual status | Meaning |
| --- | --- | --- |
| Extraction from accessible automation site | PASS | Real production CSV crawl qualified one source-based record with the reference legal name, GmbH, role, register, address and general contacts. |
| Direct primary website and supplied /en/impressum/ | FAIL — access policy | The origin robots file redirects to another domain; fail-closed crawling returned no permitted pages. Not an HTML parser failure. |
| Marketing source and consolidated clean qualification | FAIL / NEEDS REVIEW | Published legal-name/address and email-link contradictions remain unresolved. |
| Cross-domain conflict handling | PASS | Both related sites are grouped by their full published register identity; contradictions remain review reasons, not silently chosen values or two asserted legal companies. |
| Independent Overture presence | PASS | The company was found without a name/domain seed, with taxonomy marketing_agency. |
| Automatic discovery → crawl → qualification | FAIL in this bounded experiment | Priority rank 397; configured 20-website budget was exhausted before it. No automatic website attempt or qualification occurred. |
| OpenStreetMap independent query | BLOCKED / NOT VALIDATED | No covering local extract; the official Lower Saxony PBF exceeds the existing 256 MiB import ceiling. OSM presence/absence is unknown. |
| Actual preview/XLSX behaviour | PASS | Automation-only record is in the qualified preview/Companies sheet; conflicted combined record is only in Needs review. |

**Overall: partial validation, not an unconditional company/discovery PASS.** Extraction works on an accessible related publication. The original domain, automatic qualification and OSM coverage are not successfully validated. The consolidated legal identity needs human source clarification; an optional manual register check remains optional.

## Direct production runs

CSV inputs contained only a trading/company name and the explicitly supplied website URL. No address, coordinates, legal form, register number, manager, email, phone or expected classification was supplied. Hannover was selected from the imported BKG municipality catalog. All seven existing supported legal forms were allowed; the GmbH therefore had to be established from the company publication. General marketing-agency and process-automation profiles were configured through the existing authenticated profile API. These are validation data, not company-specific production rules.

| Run | ID | Fresh websites / transports / pages | Qualified / review / excluded | Elapsed seconds |
| --- | --- | --- | --- | --- |
| fixed-primary | e2a3a671-87b0-437a-a158-132c74e648f4 | 1 / 1 / 0 | 0 / 1 / 0 | 1.92 |
| fixed-supplied-impressum | c01a6bee-681f-47b6-bf0a-5cc1117a6a20 | 1 / 1 / 0 | 0 / 1 / 0 | 2.01 |
| fixed-automation | 3efce152-11e9-4aba-afca-8738386d9ad2 | 1 / 9 / 8 | 1 / 0 / 0 | 16.3 |
| fixed-marketing | 31f31283-a7f8-402e-a421-3ae4cdaf959f | 1 / 5 / 3 | 0 / 1 / 0 | 7.01 |
| final-combined | 67353c8f-db90-41b9-93c2-01f1be144d33 | 2 / 14 / 11 | 0 / 1 / 0 | 25.29 |

Each crawl was capped at eight successful pages and 30 transport attempts, one connection, with the existing delay/autothrottle, robots, size, timeout and process limits. Related-site discovery did not follow external links. The primary origin returned an HTTP 302 **for `/robots.txt`**, pointing at `https://poleposition-marketing.de/robots.txt`; the requested homepage/Impressum itself was not fetched. No HTTP status/body for those withheld pages is invented. Starting at the supplied `/en/impressum/` reproduced the same origin-policy failure. Related sites were visited as separate, explicitly authorised inputs, not as a robots workaround.

## Extracted reference fields and evidence

The following values are from the **qualified automation-only snapshot**, not copied from the user reference. Its legal-notice source is [the automation Impressum](https://poleposition-automation.de/impressum/). Register data is `published_on_website`; no independent Handelsregister verification was performed.

| Field | Observed value | Supporting URLs | Retrieved (UTC) |
| --- | --- | --- | --- |
| Legal identity | PolePosition Solutions GmbH | [source 1](https://poleposition-automation.de/impressum/) | 2026-11-01T22:55:05.118419+00:00 |
| Legal form | GmbH | [source 1](https://poleposition-automation.de/impressum/) | 2026-11-01T22:55:05.118419+00:00 |
| Published legal-notice address | Vahrenwalder Strasse 269 A, 30179 Hannover | [source 1](https://poleposition-automation.de/impressum/) | 2026-11-01T22:55:05.118419+00:00 |
| Register court | Hannover | [source 1](https://poleposition-automation.de/impressum/) | 2026-11-01T22:55:05.118419+00:00 |
| Register type | HRB | [source 1](https://poleposition-automation.de/impressum/) | 2026-11-01T22:55:05.118419+00:00 |
| Register number | 225375 | [source 1](https://poleposition-automation.de/impressum/) | 2026-11-01T22:55:05.118419+00:00 |
| Actual role/name | Oliver Redschlag — Vertreten durch (geschäftsführender Gesellschafter) | [source 1](https://poleposition-automation.de/impressum/) | 2026-11-01T22:55:05.118419+00:00 |
| Public contacts | eMail@PolePositionSolutions.de (company); +49 (0)511 132203-0 (company); A.Sommer@PolePositionSolutions.de (unattributed_business_contact); +49 (0) 511 132203-818 (company); Hannover@PolePositionSolutions.de (unattributed_business_contact); Frankfurt@PolePositionSolutions.de (unattributed_business_contact); +49 (0)69 1532984-0 (company); Berlin@PolePositionSolutions.de (unattributed_business_contact); +49 (0)30 3464925-0 (company); Duesseldorf@PolePositionSolutions.de (unattributed_business_contact); +49 (0)211 545536-0 (company); Muenchen@PolePositionSolutions.de (unattributed_business_contact); +49 (0)89 1222392-0 (company) | [source 1](https://poleposition-automation.de/impressum/), [source 2](https://poleposition-automation.de/ueber-uns/) | 2026-11-01T22:55:05.118419+00:00; 2026-11-01T22:55:07.345462+00:00 |
| Selected profiles | Validation · Process automation | [source 1](https://poleposition-automation.de/impressum/), [source 2](https://poleposition-automation.de/), [source 3](https://poleposition-automation.de/ueber-uns/), [source 4](https://poleposition-automation.de/leistungen/), [source 5](https://poleposition-automation.de/unsere-leistungen/), [source 6](https://poleposition-automation.de/unverbindliche-beratung/), [source 7](https://poleposition-automation.de/en/leistungen/), [source 8](https://poleposition-automation.de/en/unsere-leistungen/) | 2026-11-01T22:55:03.854165+00:00; 2026-11-01T22:55:05.118419+00:00; 2026-11-01T22:55:07.345462+00:00; 2026-11-01T22:55:09.536860+00:00; 2026-11-01T22:55:11.589580+00:00; 2026-11-01T22:55:13.020937+00:00; 2026-11-01T22:55:14.900801+00:00; 2026-11-01T22:55:17.106652+00:00 |
| Extracted service terms | Prozessautomatisierung; process automation | [source 1](https://poleposition-automation.de/impressum/), [source 2](https://poleposition-automation.de/), [source 3](https://poleposition-automation.de/ueber-uns/), [source 4](https://poleposition-automation.de/leistungen/), [source 5](https://poleposition-automation.de/unsere-leistungen/), [source 6](https://poleposition-automation.de/unverbindliche-beratung/), [source 7](https://poleposition-automation.de/en/leistungen/), [source 8](https://poleposition-automation.de/en/unsere-leistungen/) | 2026-11-01T22:55:03.854165+00:00; 2026-11-01T22:55:05.118419+00:00; 2026-11-01T22:55:07.345462+00:00; 2026-11-01T22:55:09.536860+00:00; 2026-11-01T22:55:11.589580+00:00; 2026-11-01T22:55:13.020937+00:00; 2026-11-01T22:55:14.900801+00:00; 2026-11-01T22:55:17.106652+00:00 |
| Structured locations | Vahrenwalder Strasse 269 A, 30179, Hannover | [source 1](https://poleposition-automation.de/impressum/) | 2026-11-01T22:55:05.118419+00:00 |
| Explicit service areas | Unknown / not established |  |  |

The role is the literal published **“Vertreten durch (geschäftsführender Gesellschafter)”**, with Oliver Redschlag as the named person. This explicitly supports a managing-shareholder publication; it does not establish an exact shareholding percentage or independently current ownership. Percentage remains unknown and no percentage was generated. The general `eMail@…` mailbox is not attributed to Oliver as a personal email. His person-specific email and telephone remain unknown. No CEO title is inferred from the managing-shareholder title.

The published address spells the road “Vahrenwalder Strasse”; the reference “Vahrenwalder Str.” is a spelling/abbreviation difference. House 269 A, postcode 30179 and Hannover agree in the automation legal notice. `AG Hannover` is parsed as the court label, not the company’s legal form AG. The main phone is published with optional domestic `(0)` notation and agrees with +49 511 132203-0. The visible general email agrees case-insensitively with the reference; original presentation is preserved.

Additional captured email/phone channels include a contact popup and regional-office contacts. A.Sommer is retained as an unattributed published business email, not guessed to belong to Oliver. Regional/popup phone numbers are published company-site contacts, not all independently verified switchboards or director numbers. Public email availability is not deliverability verification.

## Related domains, conflicting and possibly stale publications

The two domains publish the same full register claim, Hannover HRB 225375, and the same VAT ID. That supports one **provisional register-linked research group**, while the conflicting names prevent asserting a resolved current legal identity. A shared domain/brand alone never merges legal companies. No external registry was queried to decide which publication is current.

| Publication | Actual observation | Treatment |
| --- | --- | --- |
| Automation /impressum/ | PolePosition Solutions GmbH; Vahrenwalder Strasse 269 A, 30179 Hannover | Qualified only as this isolated company-site snapshot. |
| Marketing /impressum/ | PolePosition Marketing GmbH; same HRB 225375 and same Vahrenwalder/30179 address | Different full published legal name; retained as a conflict, not replaced with the expected name. |
| Marketing /ueber-uns/ embedded Impressum | PolePosition Solutions GmbH; Leonhardtstrasse 8, 30175 Hannover; same register claim | A second legal-name/address publication. Possibly stale, but no publication date establishes chronology. Both values and URLs/dates are retained. |
| Marketing email link | Visible eMail@PolePositionSolutions.de; encoded href targets info@poleposition.com | Decoded link target kept as conflicting_link_target, not silently called the company general mailbox. No request to poleposition.com was made. |
| Insurer section | Allianz insurance provider, Königinstrasse 28, 80802 München | Excluded from the company’s own offices. Insurance scope Deutschland/EU is not a company service area. |

Supporting publications: [automation legal notice](https://poleposition-automation.de/impressum/), [marketing legal notice](https://poleposition-marketing.de/impressum/), [marketing About page](https://poleposition-marketing.de/ueber-uns/), [automation About page](https://poleposition-automation.de/ueber-uns/). The supplied primary-domain Impressum was withheld by the crawl policy and is not cited as inspected evidence.

Both About pages also advertise office/contact locations in Hannover, Frankfurt, Berlin, Düsseldorf and München. The Hannover office list uses Vahrenwalder Strasse 269 A with **30175**, differing from the legal notice’s **30179**. The bodies list Neue Mainzer Straße 84/60311, Pappelallee 78/79/10437, Königsallee 60 F/40212 and Karlsplatz 3/80335 respectively. These are preserved in the raw captures/manual audit; the current conservative structured parser does not extract all of these body-only office lists. They are not silently promoted to registered headquarters, independently verified locations or service areas. This remains a completeness limitation.

The final combined run has one result, `needs_review`, with unresolved legal name and registered address left empty. Source-specific claims remain in `published_legal_names`, `published_legal_addresses`, locations, conflicts and Sources. Contact and service facts from both sites are preserved; profiles from another, unselected profile configuration are never imported as qualification evidence. The old “keep an already qualified office” rule no longer overrides actual contradictory identity evidence.

| Final conflict field | Exact reason |
| --- | --- |
| contacts.email | Published email link target differs from its visible address; no mailbox was silently selected. |
| contacts.email | Published email link target differs from its visible address; no mailbox was silently selected. |
| legal_name | Conflicting published legal name claims: PolePosition Marketing GmbH / PolePosition Solutions GmbH. Sources require review; no value was silently selected. |
| registered_address | Conflicting published registered address claims: Vahrenwalder Strasse 269 A, 30179 Hannover / Leonhardtstrasse 8, 30175 Hannover. Sources require review; no value was silently selected. |

## Independent automatic discovery

The unseeded run `b96ee598-87dc-41ed-915a-45142faa94e7` started **before any CSV-company ingestion**, with zero cached company clues in the pool. Only geography and generic taxonomy/profile filters were supplied; its title was an audit label and not a discovery filter. The company name, domain, address, register and person names were not search predicates. Exact filters are retained in `discovery-target.json`.

| Profile | Official Overture keys | Generic keywords |
| --- | --- | --- |
| Validation · Marketing agencies | marketing_agency, advertising_agency, internet_marketing_service, b2b_marketing_consultant | Marketingagentur, Marketing-Agentur, Marketingberatung, marketing agency, Online-Marketing, Suchmaschinenoptimierung, SEO, CorporateDesign |
| Validation · Process automation | automation_service, it_consultant | Prozessautomatisierung, process automation, workflow automation, Automatisierungsberatung, Digitalisierungsberatung, IT-Beratung, IT consulting |

The source contains **PolePosition Solutions GmbH**, record `8639ff9a-f514-4a95-84f3-1b14e32ace98`, primary taxonomy `marketing_agency`, website `https://polepositionsolutions.de/`, confidence 0.29623958468437195. The source address is Vahrenwalder Str. 269 A, 30179 Hannover. Provider email/phone fields were not treated as qualified company-site contacts.

| Step | Observed result |
| --- | --- |
| Discovered | Yes: original Overture record, not CSV input. |
| Selected for processing | Yes: 498 deduplicated candidates from a 500-raw-candidate cap. |
| Priority | Rank 397; score 58 = category 24 + usable URL 25 + mapped geography 9. No keyword/agreement/cache boost. |
| Website attempted | No: configured 20-website attempt limit reached. |
| Qualified automatically | No: not_assessed_budget / needs_review; not a failed company validation. |
| Separate primary-access evidence | The direct CSV tests show the origin robots redirect would also withhold access under current safety policy. No automatic outcome beyond the actual budget skip is claimed. |

| Run metric | Actual value |
| --- | --- |
| sampled_peak_child_rss_mb | 282.5 |
| sampled_peak_parent_rss_mb | 168.5 |
| sampled_child_cpu_seconds | 23.64 |
| discovered | 498 |
| raw_candidates | 500 |
| selected | 498 |
| deferred | 0 |
| no_website | 75 |
| no_usable_website | 78 |
| closed_or_suspect | 15 |
| websites_attempted | 20 |
| requests | 115 |
| websites_with_pages | 16 |
| unavailable_or_missing | 482 |
| pages | 63 |
| processed | 498 |
| qualified | 5 |
| needs_review | 477 |
| excluded | 15 |
| elapsed_seconds | 195.42 |

The original run used the pre-fix parser for other companies, but PolePosition was never crawled, so its observed discovery/selection outcome does not depend on those extraction fixes. The 500-raw cap was reached: this is not a Hannover census or a complete Lower Saxony query. No priority weight was adjusted to move the target into the first 20, and no company-specific recrawl was relabelled as independent discovery. Overture coverage is **present for this company**; the failure is bounded selection/access, not its absence from that source.

### OpenStreetMap limitation

The actual production OSM run-creation preflight, using supported IT consulting and Marketing consulting mappings, returned HTTP 422: no imported extract covers Hannover. Those existing OSM mappings cover office=it/consulting and marketing/advertising offices; this adapter does not map every wider Overture agency/automation key. The geographical data error was not presented as an empty successful search.

The official [Geofabrik index](https://download.geofabrik.de/index-v1.json) lists Lower Saxony, with no Hannover subdivision. The current public PBF, `https://download.geofabrik.de/europe/germany/niedersachsen-261031.osm.pbf`, advertises **509241627 bytes**, exceeding **268435456 bytes (256 MiB)**. An actual import attempt rejected it before downloading/writing the extract body with `Regional PBF exceeds download budget; choose a smaller region.` The metadata/HEAD chain is retained in `osm-source-limit.json`. The [official regional page](https://download.geofabrik.de/europe/germany/niedersachsen.html) also publishes the data size. No budget was raised, no download was split to evade the ceiling, and no alternate discovery provider was added.

**OSM discovery is blocked/not validated.** Candidate count, target presence, selection, crawl and qualification for OSM are unknown, not zero. This is a regional-import coverage limitation of this installation, not evidence that OSM lacks the company. Since Overture contains it and OSM was not queried, no “neither source contains it” conclusion is made.

## Preview and real XLSX export

Authenticated downloads, not locally fabricated workbooks, were checked against the frozen API rows. The qualified automation-only snapshot appears in the default preview (one of at most ten results) and Companies worksheet with the correct legal name, GmbH, source role, general email/phone, activities, Hannover location, register details, collection dates and supporting URLs. Owner/director-specific email cells remain blank. Register status remains published_on_website.

| Run | HTTP | Preview qualified rows | Companies rows | Needs review rows | CRC / formula cells |
| --- | --- | --- | --- | --- | --- |
| fixed-primary | 200 | 0 | 0 | 1 | passed / 0 |
| fixed-automation | 200 | 1 | 1 | 0 | passed / 0 |
| fixed-marketing | 200 | 0 | 0 | 1 | passed / 0 |
| final-combined | 200 | 0 | 0 | 1 | passed / 0 |

Eight worksheets were validated per workbook. Conflicted marketing/combined records do not leak into the qualified preview or Companies sheet. They remain in Needs review and Sources. The automation-only workbook is an isolated source snapshot, not a declaration that the later cross-domain contradiction was resolved. Existing company-detail conflict warnings reflect the current contradictory evidence. The full workbook is available from run history and locally at `data/poleposition-validation/fixed-automation.xlsx`; the combined review workbook is `final-combined.xlsx`.

## Bugs fixed and affected checks

- Parenthetical managing-shareholder titles now produce the actual person/role without inferring a percentage.

- Generic `email@` mailboxes and percent-encoded mailto targets are parsed as published shared contacts; visible-address/href mismatches preserve both facts and trigger review. URI normalisation retains original notation and contact suppression aliases.

- Scoped legal DOM blocks prevent unrelated following FAQ/team labels from becoming CEO names. Baseline job titles such as Community Managerin/Social Media Manager were incorrectly treated as people under a preceding CEO label; these are no longer management records. No claim that actual team members are fictitious is made.

- Insurance-provider sections, including soft-hyphen spellings, no longer create company offices. Court prefixes such as AG Hannover are normalised as court labels.

- Multiple legal-name/address publications retain source URLs/dates and explicit conflicts, including across domains with the same full register identity. Contradictions override an earlier qualified snapshot; ordinary non-conflicting extra-office evidence preserves existing qualification. Contacts/services are retained across corroborated records, while unselected profile rules cannot supply a qualification match.

No production branch contains this company’s name, domains, register number or manager. Generic fictional fixtures test the behaviours. Validation scripts necessarily contain the explicitly requested test inputs and assertions. No qualification requirement was relaxed. Baseline runs/captures remain unchanged, including the previously accepted but incorrect combined result.

| Command / validation | Actual outcome |
| --- | --- |
| ./scripts/validate-poleposition.ps1 -Phase discovery | Completed Overture run; target found/rank 397/budget skip. OSM preflight blocked as documented. |
| ./scripts/validate-poleposition.ps1 -Phase baseline | Four real CSV runs retained before fixes; exposed wrong/missing fields and silent combination. |
| ./scripts/validate-poleposition.ps1 -Phase fixed | Four corrected real production CSV runs; automation qualified, primary inaccessible, marketing/combined review. |
| ./scripts/validate-poleposition.ps1 -Phase impressum | Supplied primary legal URL also withheld by origin robots policy. |
| ./scripts/validate-poleposition.ps1 -Phase combined | Final two-site real run: one register-linked review record, contacts/services from both sites retained. |
| ./scripts/validate-backend.ps1 | 119 passed, one upstream Starlette/httpx deprecation warning, 16.20 s; isolated PostgreSQL/Valkey. data/poleposition-backend-tests.log. |
| Focused tests: test_poleposition_regressions.py, test_domain.py, test_quality_scale.py, test_release_acceptance.py | 73 passed in the focused run; full backend repeat covers final changes. Seven new generic tests plus two parametrised integration cases cover these defects. |
| Retained real control HTML replay | 17/17 previous real company controls remain qualified under the new parser, zero new network requests; artifacts under prior-controls/. This is regression evidence, not a population accuracy claim. |
| corepack pnpm typecheck; corepack pnpm build | Passed; production build 13.6 s. data/poleposition-typecheck.log and poleposition-web-build.log. |
| ./scripts/validate-browser.ps1 -Port 3101 | 2 Playwright workflows passed, 17.6 s; fixture stack stopped afterward. data/poleposition-browser-tests.log. |
| python scripts/verify-poleposition-export.py | Passed real workbook/preview checks, literal fields, qualified-only sheets, blank unknowns, source evidence, CRC and zero formulas. data/poleposition-excel-tests.log. |
| git diff --check | Passed. |

## Limits and artifacts

No registry state, exact ownership percentage, director-specific email, postal deliverability or continued physical occupancy was independently verified. Some body-only office lists and person contact cards remain unstructured; raw captures retain them. Contradictory name/address/email publications need human clarification. The original-domain robots redirect and OSM regional-file ceiling remain unresolved. Increasing crawl volume would not itself resolve these facts. The paid-crawler benchmark was not used.

Source captures and before/after JSON/XLSX are in ignored local `data/poleposition-validation/`; the source-text manifest includes exact retrieval times and capture SHA-256 values. Overture provider notices and © OpenStreetMap contributors/ODbL attribution policies remain unchanged. No company-site crawl followed an unrelated external domain or submitted a form. All related-site and city experiments were bounded and sequential.
