# CompanyScout quality and controlled scale validation

Observed locally on **2026-10-30, Europe/Berlin**. All network discovery and company-page collection used free public sources and the production safety policies. No paid API, external AI model, subscription, email guessing, automated registry harvesting or access-control bypass was introduced.

## Audit of the eight historical combined-Berlin companies

Historical run `2f57d490-b82b-4e35-93fa-bfe2eb416c8a` is unchanged. Each of its eight qualified companies was independently checked against a new bounded capture of public company pages: at most eight successful pages and 30 transport attempts per site, one site at a time, using the same production crawler and robots policy. HTML, URL/time manifests and exact captures are retained locally under ignored `data/quality-scale-validation/audit/`. These captures are audit material, not injected production results.

The review inspected the actual legal/contact/service text rather than accepting the pipeline’s outcome. The observed eight legal identities, GmbH forms, consulting activities and Berlin municipality matches are supported by the captured company pages. This is **8/8 source-supported company matches in this selected historical sample**, not an independently measured accuracy rate for all new candidates or a claim of registry verification. Two mapped street addresses are stale. Seven companies publish management/representation names; BEDEROV only publishes a contact-person label. No direct management email or explicit owner was established. Unknown does not mean the field does not exist on an unvisited page.

Network accounting: the city research jobs made 240 website attempts in total (80 each). Separate quality audits made 11 bounded site captures, returning 58 pages with 92 transport attempts. The three anomaly captures could overlap city research against separately bounded transports; they were not a second research worker or a parallel city run. Evidence-only correction jobs made no company-site or discovery requests. No access failures were retried through alternate identities/proxies.

| Audited dimension | Supported / assessed | Limits |
| --- | --- | --- |
| Legal company identity and form | 8/8 | Company-site statements; optional official registry checks were not performed. |
| Selected consulting profile | 8/8 | Seven clear IT-advice contexts; BEDEROV is broader technology/blockchain advice. Source taxonomy alone was not accepted as proof. |
| Berlin municipality office | 8/8 | Company-site address/office statements corroborate the city; headquarters elsewhere are kept separate. |
| Current mapped street address | 6/8 | ONE and BEDEROV source addresses differ from their current published addresses. |
| Real Impressum/legal notice | 8/8 | Actual notice pages were inspected. |
| Published management/representation names | 7/8 | Names and actual titles agree with the sources; no CEO/owner inference. |
| Published general email | 8/8 | One association false negative in the original extraction; now fixed. |
| Published telephone | 8/8 | Two duplicate-format records; switchboard and support extensions stay distinct. |
| Published person-specific management email | 0/8 found | No invented addresses or SMTP/deliverability testing. |
| Explicit ownership | 0/8 found | Management, founder and bank account-holder labels do not establish equity ownership. |
| Unambiguous service-area statement | 0/8 found | One office-list false positive was removed; service areas remain unknown. |

### BLISSE Systemhaus GmbH

The legal notice corroborates the GmbH, Habelschwerdter Allee 9 in Berlin and Hartmut Blisse as representative. The site describes advice on IT security and implementation.

Company email and phone are present. An individual’s appearance in the company name or representative field does not prove ownership.

| Field | Observed extraction / assessment |
| --- | --- |
| Legal name / form | BLISSE Systemhaus GmbH / GmbH |
| Business profile / service evidence | IT consulting; IT-Beratung, IT Beratung |
| Published legal-notice address | Habelschwerdter Allee 9, 14195 Berlin |
| Impressum | https://blisse.de/impressum/ |
| Management / representation | Hartmut Blisse — Vertreten durch |
| General company email | info@blisse.de |
| Published person-specific business email | Unknown |
| Telephone | 030 399 922-0 |
| Service areas | Unknown; no unambiguous service-area claim established |
| Register court / type / number | Charlottenburg / HRB / 43090 |
| Original source IDs | 176b729a-cf4c-48a6-9ea8-ef6bab5cd1b7 |
| Audit capture digest (SHA-256) | 607c126e034035d5afbb2047488ca9b9e7bdb71e33448aad3a2bbfe26fa4cebd |

Supporting company pages: [source 1](https://blisse.de/impressum/), [source 2](https://blisse.de/).

### BNC Network Consult GmbH

The legal notice corroborates the GmbH, Charlottenburg registration details, Seesener Straße 20 in Berlin and Sascha Eichelberg as representative. Service text explicitly describes IT advice.

info@ and sales@ are published shared company contacts, not named-person emails. No owner was established.

| Field | Observed extraction / assessment |
| --- | --- |
| Legal name / form | BNC Network Consult GmbH / GmbH |
| Business profile / service evidence | IT consulting; IT-Beratung, IT Beratung |
| Published legal-notice address | Seesener Straße 20, 10711 Berlin |
| Impressum | https://www.bnc.info/impressum/ |
| Management / representation | Sascha Eichelberg — Vertreten durch |
| General company email | sales@bnc.info; info@bnc.info |
| Published person-specific business email | Unknown |
| Telephone | 00493020181700 |
| Service areas | Unknown; no unambiguous service-area claim established |
| Register court / type / number | Charlottenburg / HRB / 117887B |
| Original source IDs | 1db04139-84b2-49a1-98b6-e9dad4317811 |
| Audit capture digest (SHA-256) | fc0c63d85600c73e7c691e7491c922e2daeb776720d2ebc1dd7e0a1e6c148f1a |

Supporting company pages: [source 1](https://www.bnc.info/impressum/), [source 2](https://www.bnc.info/).

### ONE Business & Technology GmbH

Legal identity and IT/technology consulting are corroborated. Frankfurt is the published headquarters; the contact page separately publishes a Berlin office at Kronenstraße 63. Mike Lange and Marcus Seidel are published representatives.

Mapped Kemperplatz 1 is stale relative to the current company-published Berlin address. City match is supported, street match is not. The prior service-area string listed offices, not a geographic service commitment.

| Field | Observed extraction / assessment |
| --- | --- |
| Legal name / form | ONE Business & Technology GmbH / GmbH |
| Business profile / service evidence | IT consulting; IT-Beratung, IT Beratung |
| Published legal-notice address | Zeppelinallee 31, 60325 Frankfurt am Main |
| Impressum | https://one-bt.de/impressum/ |
| Management / representation | Mike Lange — Vertreten durch; Marcus Seidel — Vertreten durch |
| General company email | info@one-bt.de; vertrieb@one-bt.de |
| Published person-specific business email | Unknown |
| Telephone | +49 69 348 720 66 |
| Service areas | Unknown; no unambiguous service-area claim established |
| Register court / type / number | Frankfurt am Main / HRB / 113560 |
| Original source IDs | osm:node:10686152227 |
| Audit capture digest (SHA-256) | d96f75c57d21ece2200262be2014ca3b97d0950104da047e93b84721aef072ba |

Supporting company pages: [source 1](https://one-bt.de/impressum/), [source 2](https://one-bt.de/kontakt/), [source 3](https://one-bt.de/).

### BEDEROV GmbH

The company legal notice names BEDEROV GmbH and Charlottenburg HRB 92666, and publishes Kurfürstendamm 11, Berlin. Technology advice includes blockchain/software-related work; this is contextual IT-advisory evidence, not a verbatim Softwareberatung label.

Mapped Linkstraße 2 is stale. A single labelled address block was missed by the parser. Denis Bederov is labelled Ansprechpartner; that does not establish manager, owner or a person-specific email. The published info@ and mobile number remain company contacts.

| Field | Observed extraction / assessment |
| --- | --- |
| Legal name / form | BEDEROV GmbH / GmbH |
| Business profile / service evidence | IT consulting; Softwareberatung |
| Published legal-notice address | Kurfürstendamm 11, 10719 Berlin |
| Impressum | https://www.bederov.de/impressum |
| Management / representation | Unknown |
| General company email | info@bederov.de |
| Published person-specific business email | Unknown |
| Telephone | +491725129846 |
| Service areas | Unknown; no unambiguous service-area claim established |
| Register court / type / number | Unknown / HRB / 92666 |
| Original source IDs | osm:node:10697949998 |
| Audit capture digest (SHA-256) | 57881704ab76eff875b7e774852bf2ddd4c538e63bbdfd18d4153c95d3fd08fd |

Supporting company pages: [source 1](https://www.bederov.de/impressum), [source 2](https://www.bederov.de/).

### net-brain IT Consulting GmbH

Company legal name/form and IT advice are explicit. Legal notice corroborates Cicerostraße 21, Berlin. Lorenz Buchberger and Daniela Thost are published representatives; no CEO or ownership inference.

Switchboard and support are distinct numbers; only formatting aliases are deduplicated. Bare register number 74154 has no published register type in the captured notice; type remains unknown.

| Field | Observed extraction / assessment |
| --- | --- |
| Legal name / form | net-brain IT Consulting GmbH / GmbH |
| Business profile / service evidence | IT consulting; IT-Beratung, IT Beratung |
| Published legal-notice address | Cicerostrasse 21, 10709 Berlin |
| Impressum | https://net-brain.it/impressum/ |
| Management / representation | Lorenz Buchberger — Vertreten durch; Daniela Thost — Vertreten durch |
| General company email | info@net-brain.it |
| Published person-specific business email | Unknown |
| Telephone | +49 30 809972-0; +493080997250 |
| Service areas | Unknown; no unambiguous service-area claim established |
| Register court / type / number | Charlottenburg / Unknown / 74154 |
| Original source IDs | f49fc8d6-ec38-447d-8b09-b09aa01c7175 |
| Audit capture digest (SHA-256) | 43ef1a4f1251a07a8807dc0b849a49dfeb4dfbeb32db190f297c68c0bfa33a0a |

Supporting company pages: [source 1](https://net-brain.it/impressum/), [source 2](https://net-brain.it/), [source 3](https://net-brain.it/kontakt/), [source 4](https://net-brain.it/it-beratung/), [source 5](https://net-brain.it/it-beratung/beratung/).

### Konnektiv Kollektiv GmbH

Legal notice publishes the GmbH, Berlin address and Christoph Herbst as Geschäftsführung. Company pages offer IT-use/technology advice. konnekt@konnektiv.de is explicitly labelled as the legal company contact.

The nonstandard central mailbox was incorrectly left unattributed. Its privacy mailbox is not used to inflate general business-contact availability.

| Field | Observed extraction / assessment |
| --- | --- |
| Legal name / form | Konnektiv Kollektiv GmbH / GmbH |
| Business profile / service evidence | IT consulting; IT-Beratung, IT Beratung, Digitalisierungsberatung |
| Published legal-notice address | Wilhelmine-Gemberg-Weg 14, D-10179 Berlin |
| Impressum | https://konnektiv.de/legal-notice-impressum/ |
| Management / representation | Christoph Herbst — Geschäftsführung |
| General company email | konnekt@konnektiv.de |
| Published person-specific business email | Unknown |
| Telephone | +49 30 5770 576 20 |
| Service areas | Unknown; no unambiguous service-area claim established |
| Register court / type / number | Charlottenburg / HRB / 181867B |
| Original source IDs | osm:node:12623443343 |
| Audit capture digest (SHA-256) | a1f88f2a4e4ccd8be440edc7494974e4b8bbfb688654a4bf386261906de81782 |

Supporting company pages: [source 1](https://konnektiv.de/legal-notice-impressum/), [source 2](https://konnektiv.de/), [source 3](https://konnektiv.de/ueber-uns/).

### interroy healthcare GmbH

Legal notice names the GmbH and representatives Christian Roy and Benjamin Zeising. The company site separately identifies headquarters in Celle and the Berlin office at Mühlenstraße 8A. Its advice concerns healthcare IT and digitalisation.

Headquarters and local office must remain separate. Founder wording does not establish ownership. No named-person email was published in the bounded capture.

| Field | Observed extraction / assessment |
| --- | --- |
| Legal name / form | interroy healthcare GmbH / GmbH |
| Business profile / service evidence | IT consulting; IT-Beratung, IT Beratung, Digitalisierungsberatung |
| Published legal-notice address | Apfelweg 6 G, 29227 Celle |
| Impressum | https://www.interroy-healthcare.de/impressum.html |
| Management / representation | Christian Roy — Vertreten durch; Benjamin Zeising — Vertreten durch |
| General company email | info@interroy-healthcare.de |
| Published person-specific business email | Unknown |
| Telephone | 05141 27 81 66; 030 549 09 630 |
| Service areas | Unknown; no unambiguous service-area claim established |
| Register court / type / number | Lüneburg / HRB / 209655 |
| Original source IDs | 47c2c2e3-40a1-49fe-babd-68117fe997e8 |
| Audit capture digest (SHA-256) | ef860510471e8999919c651ac5ee781914d87e24c9dd050496210f71d29d75e7 |

Supporting company pages: [source 1](https://www.interroy-healthcare.de/impressum.html), [source 2](https://www.interroy-healthcare.de/kontakt.html), [source 3](https://www.interroy-healthcare.de/).

### pit services GmbH

Legal notice corroborates Pichelsdorfer Straße 85, Berlin and Sebastian Pötter as representative. About page explicitly describes him as Geschäftsführer. Niclas Jüterbock is described as system administrator/web developer; he is not promoted to management.

Two map adapters corroborate the same office. Generic phone formatting was duplicated. No personal email or owner was established.

| Field | Observed extraction / assessment |
| --- | --- |
| Legal name / form | pit services GmbH / GmbH |
| Business profile / service evidence | IT consulting; IT-Beratung, IT Beratung |
| Published legal-notice address | Pichelsdorfer Strasse 85, 13595 Berlin |
| Impressum | https://www.pitservices.de/imprint |
| Management / representation | Sebastian Pötter — Vertreten durch |
| General company email | info@pitservices.de |
| Published person-specific business email | Unknown |
| Telephone | +49 (0) 30 3619099 |
| Service areas | Unknown; no unambiguous service-area claim established |
| Register court / type / number | Charlottenburg / HRB / 203631B |
| Original source IDs | 3d909e12-f76d-4236-921a-0a8bb9dcf400, osm:node:5191728943 |
| Audit capture digest (SHA-256) | 778a28f0a97d6cbe96c9aec27794a1e3d9dbdf4d0c521c0fcf36ea1c1b96f34c |

Supporting company pages: [source 1](https://www.pitservices.de/imprint), [source 2](https://www.pitservices.de/services).

## Field completeness and defects on identical source captures

A frozen copy of the previous production extractor (`2026-10-30.1`) and the corrected extractor (`2026-10-30.4`) were replayed on identical real HTML with the same geography. The later attribution safeguards do not change the original eight outcomes. This isolates parser effects from crawl-depth, candidate-order and source-change effects. Eight-page audit captures differ from the historical six-page crawl; newly visited pages are not credited to parser improvements.

| Field | Baseline available / 8 | Baseline missing | Corrected available / 8 | Corrected missing |
| --- | --- | --- | --- | --- |
| general_email | 7 | 12.5% | 8 | 0.0% |
| telephone | 8 | 0.0% | 8 | 0.0% |
| management_names | 7 | 12.5% | 7 | 12.5% |
| management_email | 0 | 100.0% | 0 | 100.0% |
| person_business_email | 0 | 100.0% | 0 | 100.0% |
| explicit_owners | 0 | 100.0% | 0 | 100.0% |
| verified_service_categories | 8 | 0.0% | 8 | 0.0% |
| usable_contact | 8 | 0.0% | 8 | 0.0% |
| legal_name | 8 | 0.0% | 8 | 0.0% |
| legal_form | 8 | 0.0% | 8 | 0.0% |
| legal_notice | 8 | 0.0% | 8 | 0.0% |
| registered_address | 7 | 12.5% | 8 | 0.0% |
| geographic_evidence | 8 | 0.0% | 8 | 0.0% |
| service_areas | 1 | 87.5% | 0 | 100.0% |

Confirmed defects and fixes:

- A labelled street/postcode/city in one DOM block was missed (BEDEROV). The parser now records that explicit address and its evidence.
- A clearly labelled central mailbox with a nonstandard local part was left unattributed (Konnektiv). Explicit legal-company contact context now supports company association; known person names and specialist/privacy mailboxes remain guarded.
- Duplicate telephone formats produced 12 telephone records for 10 distinct published numbers in this sample. Formatting aliases are deduplicated; distinct support extensions remain distinct. Canonical suppression also removes alternate-format evidence and annotations.
- ONE’s list of offices was treated as a service-area statement. Office-only statements no longer become coverage claims. This corrects one false service-area assertion; it does not manufacture a replacement.

The audit established no company-level false positive among these eight within the inspected source evidence. That selected sample is too small and too biased toward prior successes to estimate general precision or recall. Owner/direct-email absence and the unpublished net-brain register type are insufficient-source-evidence cases, not extraction failures to fill by assumption.

## Evidence-based priority before crawling

Priority is computed before applying the processing ceiling. The persisted breakdown uses category match (up to 36), configured German/English keyword matches (up to 20), a usable company URL (25), agreement between both discovery adapters (10), mapped geographic evidence (9), cached legal-identity evidence (6), cached service evidence (8), and a recent actual failed crawl (-12). Closed listings and missing/unusable URLs are ordered last; stable source IDs break ties. Source agreement may share upstream origins and is not asserted to be independent confirmation. Social/search/link-directory URLs are retained with explicit rejection reasons and are not fetched as company sites.

Cached clues require exact contributing source IDs and the same profile rules; conflicting identities do not gain positive cache scores. No domain-only identity reuse is introduced. During validation, refresh is enabled, so cached clues influence order but do not replace fresh website extraction. Qualification still requires identity, legal form, company-site services and geographic evidence. Missing websites, source omissions, deferred records and exact reasons remain available in the candidate audit and XLSX.

## Three-city experiment and fair comparison

### Fresh collection and subsequent evidence revalidation

The fresh three-city passes used extractor `2026-10-30.2`. Review of the larger output found a third-party insurer attributed to a researched firm, a provider-credit sentence selected as a legal company name, a role label selected as a person, and unresolved group-branch identities. Three additional diagnostic sites were captured through the same bounded crawler to inspect these layouts; those captures are separate from the 80-site city budgets. No results were manually injected.

Qualification/extraction revision `2026-10-30.4` adds legal-entity relationship checks, rejects role labels as names, handles the full German representation phrase, ignores Impressum-provider credits and recognises compound legal forms regardless of typographic case. The mixed-case discovery spelling `Gmbh & Co. Kg` / `GmbH & CO. KG` must not become an apparent conflict with the explicitly published `GmbH & Co. KG`. A regression covers that false negative.

To avoid a second 240-site crawl and keep the cohorts fixed, three new production jobs revalidate the immutable retained source snapshots with the corrected production qualification function. Their source IDs, selected/deferred cohorts, profile rules, geography and legal forms are frozen to the original runs. Missing retained evidence fails closed; these jobs cannot fetch or fabricate replacement facts. They preserve source collection dates and leave the original snapshots intact. Final counts below come from these revalidation jobs; network/time/resource counts come from the corresponding fresh runs. The current application links historical runs to their newer revalidation. Newly recovered management names from a separate diagnostic capture are not copied into old snapshots: if the original retained facts lack the name, it remains unknown.

Berlin, Hamburg and Munich run independently and sequentially using Both sources, the same saved IT consulting profile and the same seven allowed legal forms. Each run has a ceiling of 200 processed candidates, 80 website attempts, six successful pages per site and 24 transport attempts per site. Refresh is true. The existing 160-second company, 300-second discovery, 7,200-second research, 256 MiB download and 2 GiB worker limits remain unchanged. Scrapy uses one in-flight request, a 1.5-second initial delay with throttling, and the production fail-closed robots/crawl-delay/redirect/public-IP policies. No second live worker or parallel city crawl was started.

| City | Fresh status | Raw Overture | Raw OSM | Deduplicated pool | Usable website domains | Processed | Deferred | Site-crawl attempts | Attempts with pages | Unique domains accessed | Initial pipeline qualified | Final qualified | Final review | Final excluded | Qualified with usable contact | Fresh research seconds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| berlin | completed_with_warnings | 200 | 213 | 408 | 318 | 200 | 208 | 80 | 70 | 69 | 29 | 26 | 174 | 0 | 24 | 729.85 |
| hamburg | completed_with_warnings | 200 | 104 | 301 | 243 | 200 | 101 | 80 | 59 | 57 | 29 | 28 | 172 | 0 | 28 | 836.28 |
| munich | completed_with_warnings | 200 | 161 | 359 | 277 | 200 | 159 | 80 | 62 | 62 | 20 | 17 | 183 | 0 | 17 | 665.62 |

Counts of qualified/review/excluded refer to processed legal-company snapshots. The deduplicated discovery pool includes unverified hypotheses and deferred records; it is not a count of verified registered companies. “Usable website” means a permitted, syntactically valid company URL, not guaranteed reachability. All contact percentages below use qualified companies only. Review records caused by the 80-site budget are separated from actual failed attempts.

Site-crawl attempts count initiated candidate crawls; distinct legal entities may share a domain and remain separate. Unique accessed domains are reported separately. Zero exclusions does not mean every discovered business was suitable: closed/suspect listings are deprioritised, missing/unknown legal forms stay in review, and deferred records are visible.

| City | Metric | Available / qualified | Present | Missing |
| --- | --- | --- | --- | --- |
| berlin | general_email | 23 / 26 | 88.5% | 11.5% |
| berlin | telephone | 21 / 26 | 80.8% | 19.2% |
| berlin | management_names | 17 / 26 | 65.4% | 34.6% |
| berlin | management_email | 0 / 26 | 0% | 100% |
| berlin | person_business_email | 0 / 26 | 0% | 100% |
| berlin | explicit_owners | 1 / 26 | 3.8% | 96.2% |
| berlin | verified_service_categories | 26 / 26 | 100% | 0% |
| berlin | usable_contact | 24 / 26 | 92.3% | 7.7% |
| hamburg | general_email | 24 / 28 | 85.7% | 14.3% |
| hamburg | telephone | 23 / 28 | 82.1% | 17.9% |
| hamburg | management_names | 20 / 28 | 71.4% | 28.6% |
| hamburg | management_email | 2 / 28 | 7.1% | 92.9% |
| hamburg | person_business_email | 2 / 28 | 7.1% | 92.9% |
| hamburg | explicit_owners | 0 / 28 | 0% | 100% |
| hamburg | verified_service_categories | 28 / 28 | 100% | 0% |
| hamburg | usable_contact | 28 / 28 | 100% | 0% |
| munich | general_email | 16 / 17 | 94.1% | 5.9% |
| munich | telephone | 17 / 17 | 100% | 0% |
| munich | management_names | 11 / 17 | 64.7% | 35.3% |
| munich | management_email | 0 / 17 | 0% | 100% |
| munich | person_business_email | 0 / 17 | 0% | 100% |
| munich | explicit_owners | 0 / 17 | 0% | 100% |
| munich | verified_service_categories | 17 / 17 | 100% | 0% |
| munich | usable_contact | 17 / 17 | 100% | 0% |

| City | Field | Missing among qualified |
| --- | --- | --- |
| berlin | legal_name | 0% |
| berlin | legal_form | 0% |
| berlin | legal_notice | 0% |
| berlin | registered_address | 23.1% |
| berlin | geographic_evidence | 0% |
| berlin | service_areas | 100% |
| hamburg | legal_name | 0% |
| hamburg | legal_form | 0% |
| hamburg | legal_notice | 0% |
| hamburg | registered_address | 46.4% |
| hamburg | geographic_evidence | 0% |
| hamburg | service_areas | 89.3% |
| munich | legal_name | 0% |
| munich | legal_form | 0% |
| munich | legal_notice | 0% |
| munich | registered_address | 0% |
| munich | geographic_evidence | 0% |
| munich | service_areas | 94.1% |

Published management-contact examples (retained source evidence; no deliverability claim):

| City | Company | Person | Published legal-role title | Published email | Source | Association evidence |
| --- | --- | --- | --- | --- | --- | --- |
| hamburg | Eraneos Germany GmbH | Bodo Forstmann | MANAGING DIRECTORS | bodo.forstmann@eraneos.com | https://www.eraneos.com/contact/ | name and unique email in same bounded DOM card |
| hamburg | Eraneos Germany GmbH | Daniel Dede | MANAGING DIRECTORS | daniel.dede@eraneos.com | https://www.eraneos.com/contact/ | name and unique email in same bounded DOM card |
| hamburg | Eraneos Analytics GmbH | Claudia Schulze | MANAGING DIRECTORS | claudia.schulze@eraneos.com | https://www.eraneos.com/contact/ | name and unique email in same bounded DOM card |

### berlin

Run `e375d782-3397-401b-a7ca-d355460b300e`. Started 2026-10-30T08:44:34.434407+00:00; finished 2026-10-30T08:56:44.221400+00:00. Status `completed_with_warnings`. Error: none.

Corrected evidence run `a08ae0f3-6636-4ba5-b95f-6069ae0aa586`: `completed`, 7.86 seconds, zero new website attempts/requests. The cohort is unchanged; source extraction dates remain original. Resulting stored company/review snapshots: 200. Multiple places can converge on one legal identity; conversely an unproven old group identity is split into separate source review records.

| Resource / selection measure | Observed |
| --- | --- |
| requests | 464 |
| pages | 250 |
| no_website | 83 |
| no_usable_website | 83 |
| closed_or_suspect | 13 |
| sampled_peak_child_rss_mb | 340.2 |
| sampled_peak_parent_rss_mb | 152.7 |
| sampled_child_cpu_seconds | 111.49 |
| elapsed_seconds | 729.85 |

Persisted prioritisation summary:

```json
{
  "version": "2026-10-30.1",
  "cache_clues_in_pool": 100,
  "cache_clues_selected": 81,
  "source_agreement_selected": 4,
  "keyword_clues_selected": 8,
  "usable_urls_selected": 200
}
```

Order/selection effect on this same discovered pool: 79 of 80 actual attempted candidate IDs also fall in the previous category/confidence-first top-80 order. This calculation reads the full immutable candidate records, including OSM mapping strengths, rather than reconstructing missing fields from a reduced API response. The number of newly selected candidates is 1; order within the set can also change. No causal qualified-yield improvement is inferred for unvisited counterfactual sites. Berlin has more historical cache clues than the new cities, and these samples are not identical.

| Actual attempt source group | Count |
| --- | --- |
| overture_only | 72 |
| osm_only | 4 |
| agreement | 4 |

| Candidate decision | Count |
| --- | --- |
| candidate_limit | 208 |
| website_attempt_failed | 10 |
| website_fetched | 70 |
| website_limit | 120 |

| Exact corrected classification reason | Occurrences |
| --- | --- |
| A group website legal notice does not establish the local branch/subsidiary legal entity; attribution requires specific company evidence. | 1 |
| Allowed legal form not explicitly established from company legal identity. | 165 |
| Candidate-to-website identity is insufficiently corroborated. | 139 |
| Conflicting company identity evidence requires review. | 8 |
| No Impressum/legal notice fetched within the crawl limits. | 138 |
| No selected business-profile evidence found on the visited company pages: IT consulting. | 154 |
| The retained evidence does not establish the relationship between the discovered trading name and the published legal entity. Third-party references are not company identity evidence. | 3 |
| Website not attempted: configured website-attempt limit reached. | 120 |
| Website unavailable: Cross-site robots redirect refused. | 3 |
| Website unavailable: HTTP 404: http://www.itsparrow.com/ | 1 |
| Website unavailable: Path disallowed by robots.txt. | 1 |
| Website unavailable: Robots URL returned an HTML/login page; crawling withheld. | 1 |
| Website unavailable: Robots unavailable (429); crawling withheld. | 1 |
| Website unavailable: The read operation timed out | 1 |
| Website unavailable: [Errno -2] Name or service not known | 1 |
| Website unavailable: [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: unable to get local issuer certificate (_ssl.c:1010) | 1 |

| Discovered company | Previously attributed legal name | Corrected outcome | Attribution finding |
| --- | --- | --- | --- |
| Bechtle IT-Systemhaus Berlin | Bechtle AG | needs_review | A group website legal notice does not establish the local branch/subsidiary legal entity; attribution requires specific company evidence. |
| IT Systemhaus Berlin | IHR Servicemitarbeiter - IT & EDV Systemhaus GmbH | needs_review | The retained evidence does not establish the relationship between the discovered trading name and the published legal entity. Third-party references are not company identity evidence. |
| Tk-konzept - Dipl.-ing. (fh) Mathias Zejewski Telekommunikation & It, Beratung - Planung - Service | Gothaer Allgemeine Versicherung AG | needs_review | The retained evidence does not establish the relationship between the discovered trading name and the published legal entity. Third-party references are not company identity evidence. |

| Attempt without pages | Website | Saved error |
| --- | --- | --- |
| Startup Community Berlin | https://deep-berlin.ai/contact/ | [Errno -2] Name or service not known |
| It-consultant Marcel Misch | http://www.marcelmisch.de/ | Cross-site robots redirect refused. |
| Aikux Service Gmbh | https://www.aikux.com/ | [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: unable to get local issuer certificate (_ssl.c:1010) |
| It Sparrow | http://www.itsparrow.com/ | HTTP 404: http://www.itsparrow.com/ |
| Cybermobbing Prävention Ev | http://cybermobbing-praevention.de/ | Robots URL returned an HTML/login page; crawling withheld. |
| It-service Wied | http://its-wied.de/ | Cross-site robots redirect refused. |
| Asci Consulting Gesellschaft Für Management Informationssysteme Mbh | https://www.asci-consulting.com/ | Cross-site robots redirect refused. |
| Grabs Edv-beratung | http://grabs-edv.com/ | Path disallowed by robots.txt. |
| Huber-it-berlin | http://huber-it-berlin.de/ | The read operation timed out |
| SoftwareOne Deutschland GmbH | https://www.softwareone.com/de-de | Robots unavailable (429); crawling withheld. |

Pinned source metrics and licences:

```json
{
  "overture": {
    "bytes_downloaded": 18564432,
    "range_requests": 54,
    "stac_assets": 1,
    "row_groups": 13,
    "seconds": 14.9,
    "cache_hit": false,
    "selection": "Bounded regional row groups; websites then source confidence then stable ID. Not a city census.",
    "candidate_limit_reached": true
  },
  "osm": {
    "invalid_geometry": 0,
    "matched_tags": 225,
    "outside_region": 12,
    "regional_matches": 213,
    "regional_with_usable_websites": 181,
    "selected": 213,
    "omitted_by_source_cap": 0,
    "omitted_without_usable_website": 0,
    "candidate_limit_reached": false,
    "seconds": 21.06,
    "network_requests": 0,
    "cache_hit": false,
    "adapter": "geofabrik-pbf-3",
    "extracts": [
      {
        "region": "berlin",
        "name": "Berlin",
        "url": "https://download.geofabrik.de/europe/germany/berlin-261028.osm.pbf",
        "requested_url": "https://download.geofabrik.de/europe/germany/berlin-latest.osm.pbf",
        "index": "https://download.geofabrik.de/index-v1.json",
        "sha256": "6bc7d01bae35992a819c69f410d61d739220ab5426a0deffcf69498e1cebdacc",
        "bytes": 99884745,
        "last_modified": "Thu, 29 Oct 2026 04:56:59 GMT",
        "data_timestamp": "2026-10-28T21:21:02Z",
        "imported": "2026-10-29T23:09:27.207717+00:00",
        "attribution": "© OpenStreetMap contributors; ODbL 1.0; regional extract by Geofabrik",
        "license": "https://opendatacommons.org/licenses/odbl/1-0/",
        "adapter": "geofabrik-pbf-1"
      }
    ]
  }
}
```

### hamburg

Run `eb1b2a39-3752-4db6-9000-a097cf5d5877`. Started 2026-10-30T08:56:47.495923+00:00; finished 2026-10-30T09:10:43.651359+00:00. Status `completed_with_warnings`. Error: none.

Corrected evidence run `edc4846c-96f1-4081-92fa-2b890d2c144e`: `completed`, 17.45 seconds, zero new website attempts/requests. The cohort is unchanged; source extraction dates remain original. Resulting stored company/review snapshots: 200. Multiple places can converge on one legal identity; conversely an unproven old group identity is split into separate source review records.

| Resource / selection measure | Observed |
| --- | --- |
| requests | 498 |
| pages | 229 |
| no_website | 54 |
| no_usable_website | 55 |
| closed_or_suspect | 3 |
| sampled_peak_child_rss_mb | 293 |
| sampled_peak_parent_rss_mb | 182.3 |
| sampled_child_cpu_seconds | 96.87 |
| elapsed_seconds | 836.28 |

Persisted prioritisation summary:

```json
{
  "version": "2026-10-30.1",
  "cache_clues_in_pool": 0,
  "cache_clues_selected": 0,
  "source_agreement_selected": 3,
  "keyword_clues_selected": 6,
  "usable_urls_selected": 200
}
```

Order/selection effect on this same discovered pool: 78 of 80 actual attempted candidate IDs also fall in the previous category/confidence-first top-80 order. This calculation reads the full immutable candidate records, including OSM mapping strengths, rather than reconstructing missing fields from a reduced API response. The number of newly selected candidates is 2; order within the set can also change. No causal qualified-yield improvement is inferred for unvisited counterfactual sites. Berlin has more historical cache clues than the new cities, and these samples are not identical.

| Actual attempt source group | Count |
| --- | --- |
| overture_only | 72 |
| osm_only | 5 |
| agreement | 3 |

| Candidate decision | Count |
| --- | --- |
| candidate_limit | 101 |
| website_attempt_failed | 21 |
| website_fetched | 59 |
| website_limit | 120 |

| Exact corrected classification reason | Occurrences |
| --- | --- |
| A group website legal notice does not establish the local branch/subsidiary legal entity; attribution requires specific company evidence. | 2 |
| Allowed legal form not explicitly established from company legal identity. | 164 |
| Candidate-to-website identity is insufficiently corroborated. | 150 |
| Conflicting company identity evidence requires review. | 3 |
| No Impressum/legal notice fetched within the crawl limits. | 153 |
| No selected business-profile evidence found on the visited company pages: IT consulting. | 165 |
| The retained evidence does not establish the relationship between the discovered trading name and the published legal entity. Third-party references are not company identity evidence. | 1 |
| Website not attempted: configured website-attempt limit reached. | 120 |
| Website unavailable: CAPTCHA/blocking page; no bypass attempted. | 2 |
| Website unavailable: Cross-site robots redirect refused. | 5 |
| Website unavailable: HTTP 403: https://www.keding-direct.de/ | 1 |
| Website unavailable: Path disallowed by robots.txt. | 1 |
| Website unavailable: Response exceeds HTML size limit. | 1 |
| Website unavailable: Robots URL returned an HTML/login page; crawling withheld. | 3 |
| Website unavailable: Robots unavailable (403); crawling withheld. | 1 |
| Website unavailable: Robots unavailable (503); crawling withheld. | 1 |
| Website unavailable: [Errno -2] Name or service not known | 3 |
| Website unavailable: [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: Hostname mismatch, certificate is not valid for 'wachstumsengel.com'. (_ssl.c:1010) | 1 |
| Website unavailable: [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: self-signed certificate (_ssl.c:1010) | 1 |
| Website unavailable: [SSL: SSLV3_ALERT_HANDSHAKE_FAILURE] ssl/tls alert handshake failure (_ssl.c:1010) | 1 |

| Discovered company | Previously attributed legal name | Corrected outcome | Attribution finding |
| --- | --- | --- | --- |
| Bechtle IT-Systemhaus Hamburg | Bechtle AG | needs_review | A group website legal notice does not establish the local branch/subsidiary legal entity; attribution requires specific company evidence. |
| Bechtle IT-Systemhaus Hamburg | Bechtle AG | needs_review | A group website legal notice does not establish the local branch/subsidiary legal entity; attribution requires specific company evidence. |

| Attempt without pages | Website | Saved error |
| --- | --- | --- |
| Time2bi Gmbh | http://www.time2bi.de/ | [Errno -2] Name or service not known |
| Taraxa | http://www.taraxa.de/ | Cross-site robots redirect refused. |
| Maverick Media Consulting Gmbh | http://maverick-media.de/ | [Errno -2] Name or service not known |
| Keding Computer Service | https://www.keding-direct.de/ | HTTP 403: https://www.keding-direct.de/ |
| Ag.systemberatung | http://goeschens.de/ | Robots URL returned an HTML/login page; crawling withheld. |
| BYTESPRUNG UG | http://www.bytesprung.com/ | [Errno -2] Name or service not known |
| Silpion It Service Management Gmbh | http://www.silpion-itsm.de/ | Robots unavailable (503); crawling withheld. |
| Sybuca Gmbh | https://www.sybuca.de/ | Robots URL returned an HTML/login page; crawling withheld. |
| Cfn-consulting Gmbh & Co. Kg | https://www.cfn-consulting.de/ | [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: self-signed certificate (_ssl.c:1010) |
| Netzplan Gmbh | https://www.netzplan.de/ | Cross-site robots redirect refused. |
| Focu.biz | http://www.focu.biz/ | CAPTCHA/blocking page; no bypass attempted. |
| Dataright Gmbh | https://www.dataright.de/ | [SSL: SSLV3_ALERT_HANDSHAKE_FAILURE] ssl/tls alert handshake failure (_ssl.c:1010) |
| Provenius Gmbh | http://www.provenius.de/ | Cross-site robots redirect refused. |
| Iap Gmbh | http://www.iap.de/ | CAPTCHA/blocking page; no bypass attempted. |
| COSMO CONSULT Gruppe | https://www.cosmoconsult.com/ | Response exceeds HTML size limit. |
| Hafn - Das Tor Zur Cloud | http://www.hafn.io/ | Cross-site robots redirect refused. |
| SENTINEL Systemlösungen | https://convotis.com/ | Robots URL returned an HTML/login page; crawling withheld. |
| Holisticon Ag | https://www.holisticon.de/ | Robots unavailable (403); crawling withheld. |
| Bechtle PLM Deutschland | https://www.bechtle-plm.com/ | Cross-site robots redirect refused. |
| WACHSTUMSENGEL IT-Service Hamburg | https://wachstumsengel.com/ | [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: Hostname mismatch, certificate is not valid for 'wachstumsengel.com'. (_ssl.c:1010) |
| Sven Peters It-beratung & Service It247.hamburg | https://it247.hamburg/ | Path disallowed by robots.txt. |

Pinned source metrics and licences:

```json
{
  "overture": {
    "bytes_downloaded": 30214078,
    "range_requests": 94,
    "stac_assets": 1,
    "row_groups": 23,
    "seconds": 24.18,
    "cache_hit": false,
    "selection": "Bounded regional row groups; websites then source confidence then stable ID. Not a city census.",
    "candidate_limit_reached": true
  },
  "osm": {
    "invalid_geometry": 0,
    "matched_tags": 106,
    "outside_region": 2,
    "regional_matches": 104,
    "regional_with_usable_websites": 88,
    "selected": 104,
    "omitted_by_source_cap": 0,
    "omitted_without_usable_website": 0,
    "candidate_limit_reached": false,
    "seconds": 8.98,
    "network_requests": 0,
    "cache_hit": false,
    "adapter": "geofabrik-pbf-3",
    "extracts": [
      {
        "region": "hamburg",
        "name": "Hamburg",
        "url": "https://download.geofabrik.de/europe/germany/hamburg-261028.osm.pbf",
        "requested_url": "https://download.geofabrik.de/europe/germany/hamburg-latest.osm.pbf",
        "index": "https://download.geofabrik.de/index-v1.json",
        "sha256": "e1f7ce463c0c66a7bcefd0582a71793548e5d459f05b839596c4e41a3f754649",
        "bytes": 54052203,
        "last_modified": "Thu, 29 Oct 2026 04:54:34 GMT",
        "data_timestamp": "2026-10-28T21:21:02Z",
        "imported": "2026-10-30T08:24:17.057558+00:00",
        "attribution": "© OpenStreetMap contributors; ODbL 1.0; regional extract by Geofabrik",
        "license": "https://opendatacommons.org/licenses/odbl/1-0/",
        "adapter": "geofabrik-pbf-2"
      }
    ]
  }
}
```

### munich

Run `a0e3f0a9-a76c-4369-a48d-b4e2c82d5335`. Started 2026-10-30T09:10:46.097632+00:00; finished 2026-10-30T09:21:51.611750+00:00. Status `completed_with_warnings`. Error: none.

Corrected evidence run `d1108875-f7aa-49cc-a379-2d75fc2a46ec`: `completed`, 14.62 seconds, zero new website attempts/requests. The cohort is unchanged; source extraction dates remain original. Resulting stored company/review snapshots: 200. Multiple places can converge on one legal identity; conversely an unproven old group identity is split into separate source review records.

| Resource / selection measure | Observed |
| --- | --- |
| requests | 428 |
| pages | 196 |
| no_website | 78 |
| no_usable_website | 78 |
| closed_or_suspect | 11 |
| sampled_peak_child_rss_mb | 652.7 |
| sampled_peak_parent_rss_mb | 167.3 |
| sampled_child_cpu_seconds | 144.35 |
| elapsed_seconds | 665.62 |

Persisted prioritisation summary:

```json
{
  "version": "2026-10-30.1",
  "cache_clues_in_pool": 0,
  "cache_clues_selected": 0,
  "source_agreement_selected": 2,
  "keyword_clues_selected": 15,
  "usable_urls_selected": 200
}
```

Order/selection effect on this same discovered pool: 79 of 80 actual attempted candidate IDs also fall in the previous category/confidence-first top-80 order. This calculation reads the full immutable candidate records, including OSM mapping strengths, rather than reconstructing missing fields from a reduced API response. The number of newly selected candidates is 1; order within the set can also change. No causal qualified-yield improvement is inferred for unvisited counterfactual sites. Berlin has more historical cache clues than the new cities, and these samples are not identical.

| Actual attempt source group | Count |
| --- | --- |
| overture_only | 76 |
| osm_only | 2 |
| agreement | 2 |

| Candidate decision | Count |
| --- | --- |
| candidate_limit | 159 |
| website_attempt_failed | 18 |
| website_fetched | 62 |
| website_limit | 120 |

| Exact corrected classification reason | Occurrences |
| --- | --- |
| Allowed legal form not explicitly established from company legal identity. | 177 |
| Candidate-to-website identity is insufficiently corroborated. | 150 |
| Conflicting company identity evidence requires review. | 6 |
| No Impressum/legal notice fetched within the crawl limits. | 153 |
| No selected business-profile evidence found on the visited company pages: IT consulting. | 166 |
| The retained evidence does not establish the relationship between the discovered trading name and the published legal entity. Third-party references are not company identity evidence. | 5 |
| Website not attempted: configured website-attempt limit reached. | 120 |
| Website unavailable: CAPTCHA/blocking page; no bypass attempted. | 1 |
| Website unavailable: Cross-site robots redirect refused. | 3 |
| Website unavailable: No permitted company page returned. | 1 |
| Website unavailable: Response exceeds HTML size limit. | 1 |
| Website unavailable: Robots URL returned an HTML/login page; crawling withheld. | 4 |
| Website unavailable: Robots unavailable (403); crawling withheld. | 2 |
| Website unavailable: Robots unavailable (420); crawling withheld. | 1 |
| Website unavailable: Robots unavailable (429); crawling withheld. | 1 |
| Website unavailable: [Errno -2] Name or service not known | 1 |
| Website unavailable: [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: Hostname mismatch, certificate is not valid for 'www.hscom.one'. (_ssl.c:1010) | 1 |
| Website unavailable: [SSL: TLSV1_ALERT_INTERNAL_ERROR] tlsv1 alert internal error (_ssl.c:1010) | 1 |
| Website unavailable: timed out | 1 |

| Discovered company | Previously attributed legal name | Corrected outcome | Attribution finding |
| --- | --- | --- | --- |
| It-edv | DESATIV Studio GmbH | needs_review | The retained evidence does not establish the relationship between the discovered trading name and the published legal entity. Third-party references are not company identity evidence. |
| It Sachverständiger Für Softwareentwicklung Und Digitalisierung | ITEGIA GmbH | needs_review | The retained evidence does not establish the relationship between the discovered trading name and the published legal entity. Third-party references are not company identity evidence. |
| Bits & Media Joachim Scholtysik | Dieses Impressum wurde erstellt und wird laufend aktualisiert durch die janolaw AG | needs_review | The retained evidence does not establish the relationship between the discovered trading name and the published legal entity. Third-party references are not company identity evidence. |

| Attempt without pages | Website | Saved error |
| --- | --- | --- |
| Symplex Vision Systems Gmbh | http://www.symplex.de/ | Cross-site robots redirect refused. |
| Edit | https://edit.bayern/ | Robots URL returned an HTML/login page; crawling withheld. |
| Gkc Gmbh | http://gkc-partner.de/ | Unknown |
| Dioses - It Consultant | http://dioses.de/ | Robots URL returned an HTML/login page; crawling withheld. |
| Informations-management Veth Gmbh | http://www.veth.info/ | Robots unavailable (403); crawling withheld. |
| Suar It-services | https://www.suar.services/ | [Errno -2] Name or service not known |
| IT-Service Funke \| Computer Funke | https://itservicefunke.de/ | Cross-site robots redirect refused. |
| Saphir | http://www.saphirgmbh.eu/saphirgmbh_eu/saphir/kontakt/ | [SSL: TLSV1_ALERT_INTERNAL_ERROR] tlsv1 alert internal error (_ssl.c:1010) |
| Move-it Technology | https://move-it-technology.de/ | CAPTCHA/blocking page; no bypass attempted. |
| Rocket Consult Gmbh | https://www.rocket-consult.de/ | timed out |
| Hscom.one | https://www.hscom.one/ | [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: Hostname mismatch, certificate is not valid for 'www.hscom.one'. (_ssl.c:1010) |
| Bizcon Ag | http://www.bizcon.de/ | Robots unavailable (420); crawling withheld. |
| Purple Bird Technology | https://purplebirdtechnology.com/ | Robots unavailable (403); crawling withheld. |
| Fendt-it Unternehmensberatung | https://fendt-it.de/ | Robots URL returned an HTML/login page; crawling withheld. |
| SoftwareOne Deutschland GmbH | https://www.softwareone.com/de-de | Robots unavailable (429); crawling withheld. |
| G&r Technologies \| It Systemhaus \| It Beratung \| It Infrastruktur | https://gr-tech.group/ | Cross-site robots redirect refused. |
| ortevo | http://www.ortevo.de/ | Robots URL returned an HTML/login page; crawling withheld. |
| COSMO CONSULT Gruppe | https://www.cosmoconsult.com/ | Response exceeds HTML size limit. |

Pinned source metrics and licences:

```json
{
  "overture": {
    "bytes_downloaded": 16693256,
    "range_requests": 54,
    "stac_assets": 1,
    "row_groups": 13,
    "seconds": 14.6,
    "cache_hit": false,
    "selection": "Bounded regional row groups; websites then source confidence then stable ID. Not a city census.",
    "candidate_limit_reached": true
  },
  "osm": {
    "invalid_geometry": 0,
    "matched_tags": 488,
    "outside_region": 327,
    "regional_matches": 161,
    "regional_with_usable_websites": 123,
    "selected": 161,
    "omitted_by_source_cap": 0,
    "omitted_without_usable_website": 0,
    "candidate_limit_reached": false,
    "seconds": 52.47,
    "network_requests": 0,
    "cache_hit": false,
    "adapter": "geofabrik-pbf-3",
    "extracts": [
      {
        "region": "oberbayern",
        "name": "Oberbayern",
        "url": "https://download.geofabrik.de/europe/germany/bayern/oberbayern-261028.osm.pbf",
        "requested_url": "https://download.geofabrik.de/europe/germany/bayern/oberbayern-latest.osm.pbf",
        "index": "https://download.geofabrik.de/index-v1.json",
        "sha256": "c2c24085edd4c2ff9c67d609b32e063465c13b0bd29f15b7d59a34ec22bf0736",
        "bytes": 259514187,
        "last_modified": "Thu, 29 Oct 2026 05:14:03 GMT",
        "data_timestamp": "2026-10-28T21:21:02Z",
        "imported": "2026-10-30T08:24:29.827263+00:00",
        "attribution": "© OpenStreetMap contributors; ODbL 1.0; regional extract by Geofabrik",
        "license": "https://opendatacommons.org/licenses/odbl/1-0/",
        "adapter": "geofabrik-pbf-2"
      }
    ]
  }
}
```

## Interpretation, UI and remaining limits

Expanded diagnostic checks confirmed that a professional insurer (Gothaer) was not the researched TK-Konzept business, and that an Impressum-provider credit (janolaw) is not the Bits & Media operator. Generic group notices do not automatically identify local Bechtle subsidiaries. Those company attributions are no longer qualified. Other descriptive trading-name aliases (for example IT Systemhaus Berlin or a software-expert service name) are held in review when the retained facts do not establish the legal-operator relationship. These are uncertainty cases and possible recall losses, not assertions that the companies are invalid. The initial stricter check also exposed a case-sensitivity false negative for XAAS GmbH & Co. KG; canonical full-form recognition restores that supported company.

| Targeted diagnostic candidate | Fresh corrected diagnostic extraction | Management / representation | Assessment |
| --- | --- | --- | --- |
| Cross ALM GmbH | Cross ALM GmbH | Ali Hamoudi — Vertreten durch den Geschäftsführer | qualified |
| Bechtle IT-Systemhaus Berlin | Legal entity not established | Unknown | needs_review |
| Tk-konzept - Dipl.-ing. (fh) Mathias Zejewski Telekommunikation & It, Beratung - Planung - Service | Legal entity not established | Unknown | needs_review |

The role-label defect is fixed for new extraction, including “Vertreten durch den Geschäftsführer”. The retained original snapshot did not contain the real manager name, so revalidation removes the false name and leaves the field unknown instead of copying a newly observed name into old evidence. The extra diagnostic captures verify parser behaviour separately. This anomaly-selected sample is not a precision estimate for the whole city output.

The 50-candidate/20-site historical Berlin comparison and the new 200-candidate/80-site run are different samples. Larger source ceilings expose different row groups and candidates, OSM uses broader IT-office discovery tags, priority now uses source agreement and historical clues, and some sites vary over time. No matched-cohort causal improvement percentage is claimed. The structured field-completeness audit covers the historical eight; the additional targeted anomaly checks are separately described and are also biased samples. The new cities’ availability/yield figures are observed pipeline results, not an independent accuracy audit of every new company.

The results page retains its ten-result preview and full authenticated XLSX download. It now shows total qualified companies, companies with usable contact information, separate general email/telephone/management/management-email/owner/service-category counts and per-field completeness/missing percentages. It also shows discovery provenance, priority clues and specific review reasons. The Excel Quality metrics sheet uses the same pure availability definitions as the API; literal cells preserve leading zeroes and prevent spreadsheet formula execution. Metrics are recalculated from visible snapshots, including after suppression.

Availability is not email deliverability, telephone reachability, registry certification or independently confirmed accuracy. “Verified service categories” means company-site supporting evidence; candidate priority/taxonomy does not count as verification. Management and founder titles do not establish ownership. Missing fields remain unknown. Manual registry checks remain optional.

Resource measurements are sampled at approximately 0.5-second intervals while child processes run. Child CPU figures omit unsampled start/end intervals and parent extraction CPU; RSS peaks are observed samples, not a continuous host-wide maximum. Elapsed research time excludes queue wait and most XLSX generation. Existing process/container/request limits remained enforced; worker concurrency stayed one.

Discovery coverage remains incomplete. Overture is capped in regional row-group order; OSM has a separate 1,000-record audit ceiling and depends on community office/website tags. No source is a German company census. Mapped addresses may be stale, legal-company identity may differ from a trading brand, and a blocked or shallow site can leave genuine firms in review. Munich uses the official Geofabrik Oberbayern extract (259,514,187 bytes), below the unchanged 256 MiB download cap; Hamburg and Berlin use their respective regional extracts. Large other regions can exceed these limits and are not silently substituted.

Preserved attribution: © OpenStreetMap contributors under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), regional extracts from [Geofabrik](https://download.geofabrik.de/), Overture per-provider source notices and BKG geography attribution. Public distribution of derived database contents must retain applicable attribution, share-alike and machine-readable-access obligations. No external publication was performed. See [OSM copyright](https://www.openstreetmap.org/copyright) and the earlier [coverage report](COVERAGE_VALIDATION.md).

Remaining improvements should target independently sampled precision outside the original eight, stale-office reconciliation, clearly labelled contact/management layouts and better discovery coverage. Missing owners or direct emails should not be “fixed” by guessing. No extra feature or paid source is needed for these observations.

## Actual tests and reproducibility

- **Backend:** 87 passed with one existing Starlette/httpx deprecation warning, in a fresh PostgreSQL/Valkey project via scripts/validate-backend.ps1. Includes real RQ/auth/CSRF/export/suppression/checkpoint tests; PBF node/way/relation parsing; new address, email-association, phone, service-area, priority, role-label, compound-form, third-party identity and frozen-evidence regressions. Missing snapshots or a non-frozen replay dataset fail closed without crawling.
- **Frontend:** TypeScript check passed; Nuxt production build passed in 30.2 seconds. Final Docker API/worker/migration/web builds and normal-stack health checks passed.
- **Browser:** 2 Playwright Chromium flows passed in 40.6 seconds, including contact availability/completeness, provenance, source selection, specific review reasons, manual audit and XLSX download. The ten-record preview remains unchanged.
- **Controlled collection:** All three fresh city runs completed with 200 processed candidates and exactly 80 website attempts each. No global run/memory/request cap was raised. Evidence revalidation completed on the same cohorts with zero additional network calls.
- **Known failures found and fixed:** Diagnostic review exposed insurer/provider entity attribution, a management-role label treated as a name, and a mixed-case compound-form false negative in an intermediate policy check. These are reported rather than counted as validated successes. Earlier intermediate correction artifacts remain in data/quality-scale-validation/before-case-fix/. Final source-supported counts are produced by the corrected policy, not hand-edited.

- berlin: authenticated XLSX HTTP 200; 248,373 bytes; ZIP CRC valid; 8 sheets; Quality metrics and Discovery candidates present; no formula elements.
- hamburg: authenticated XLSX HTTP 200; 230,531 bytes; ZIP CRC valid; 8 sheets; Quality metrics and Discovery candidates present; no formula elements.
- munich: authenticated XLSX HTTP 200; 226,128 bytes; ZIP CRC valid; 8 sheets; Quality metrics and Discovery candidates present; no formula elements.

```powershell
docker compose run --rm --no-deps api python -m app.osm_discovery import hamburg
docker compose run --rm --no-deps api python -m app.osm_discovery import oberbayern
./scripts/validate-backend.ps1
./scripts/validate-browser.ps1 -Port 3101
./scripts/validate-quality-scale.ps1
# after any policy fixes: same frozen cohorts, retained snapshots, zero new crawls
./scripts/validate-quality-scale.ps1 -Revalidate
# from apps/web:
corepack pnpm typecheck
corepack pnpm build
# after real run reports and test outcomes exist:
.venv/Scripts/python.exe scripts/generate-quality-scale-report.py
```

The bounded audit/replay scripts are `scripts/audit-quality-sites.py`, `scripts/summarize-quality-audit.py` and `scripts/replay-quality-audit.py`. `scripts/validate-quality-scale.ps1 -Resume` reopens saved run IDs without starting duplicate crawls. Source captures, frozen baseline, all paginated candidate/results responses, manifests, XLSX files and test logs are retained in ignored local `data/quality-scale-validation/` and `data/quality-*.log`. Credentials are supplied only through stdin and are not saved in these reports. Browser fixtures and backend infrastructure tests use separate local projects; normal research uses the production worker.

**Validation status:** All three bounded city runs completed. Counts remain subject to the sample and evidence limitations above.