# Discovery optimisation

Validation date: **2026-11-02, Europe/Berlin**. Source/evidence timestamps remain UTC. Real production discovery, RQ processing, deterministic extraction/qualification, authenticated API previews and downloaded XLSX files were used. No target name, domain or register number was passed to a discovery query or production ranking rule.

## Acceptance decisions

| Check | Decision | Observed result |
| --- | --- | --- |
| Ranking reproducibility | PASS | Original target rank 397; 119 on the identical frozen pool; 218 on the larger fresh Both-source pool. These populations are not conflated. |
| Ordinary continuation reaches PolePosition | PASS | Saved queue rank 218; actually attempted without inserting its website/identity. |
| Automatic primary-domain extraction/qualification | FAIL / REVIEW | Actual outcome: needs_review; crawl: {'errors': ['Cross-site robots redirect refused.'], 'requests': 1, 'attempted': True, 'url_rejections': [], 'page_count': 0}. Access policy remains enforced. |
| Prior accessible-domain direct extraction | PASS, separate historical decision | The automation-domain control remains documented separately in POLEPOSITION_VALIDATION.md; it is not an automatic-discovery success. |
| Hannover OSM availability | PASS | A bounded cached regional preparation now supplies the normal OSM discovery adapter. |
| OSM discovery of PolePosition | NOT FOUND IN SUPPORTED QUERY | No target match among the 125 supported-profile Hannover matches. This does not establish absence from the entire OSM database. |
| Saved evidence/order and XLSX | PASS | All completed downloaded stages pass the offline field, preview, queue-invariance, CRC and formula checks. |
| Universal ranking superiority / complete German coverage | NOT ESTABLISHED | Retrospective cohorts and bounded fresh city experiments do not establish population-wide recall or accuracy. |

## Root cause of original rank

The original independent run retained 498 deduplicated candidates from an Overture source cap of 500. PolePosition was discovered as **PolePosition Solutions GmbH**, primary taxonomy **marketing_agency**, hierarchy `['services_and_business', 'professional_service', 'marketing_agency']`, basic category `professional_service`. Its original website was `https://polepositionsolutions.de/`, map coordinates `[9.733230590820312, 52.41639709472656]`, address `[{'freeform': 'Vahrenwalder Str. 269 A', 'locality': 'Hannover', 'postcode': '30179', 'region': None, 'country': 'DE'}]`. Its point lay in the imported Hannover municipality. The category therefore matched the selected marketing-agency profile correctly. There was no supplied Overture automation-service classification; the selected profiles are alternatives, not an AND requirement.

| Old signal | Points |
| --- | --- |
| business_category | 24 |
| profile_keywords | 0 |
| usable_company_url | 25 |
| source_agreement | 0 |
| mapped_geography | 9 |
| cached_identity | 0 |
| cached_service_evidence | 0 |
| recent_failed_crawl | 0 |

The total was **58**. No selected marketing/automation keyword occurred in its published map name/description. Related websites and service knowledge from the later direct test were not in the unseeded discovery record. Geography and website availability were already positive; neither caused rejection. Of the 396 candidates ahead, 14 had a higher score and 382 had the same score; 382 tied on score but had higher Overture confidence than **0.29623958468437195**. The old deterministic tie-break used descending source confidence, then ID. Source confidence is not consulting relevance, legal identity, website accessibility or likelihood of qualification.

The original adapter also stopped when its result cap was reached in the first scanned row groups. This was a discovery-pool selection effect, separate from crawl ordering. The fresh experiment increases the retained cap to 1,000 and scans all intersecting row groups within the unchanged byte/time limits, so it contains more candidates than the historical 500-cap query.

## Generic ranking changes

Version `2026-11-02.1` separates direct primary taxonomy (32), alternate taxonomy (24), inherited taxonomy (12), and the OSM mapping strengths (10/24/32). An old aggregate `discovery_profile_strength` cannot manufacture category points. This fixes possible category/keyword double counting; it was not evidence that PolePosition’s original category was wrong. Selected keywords contribute at most 12 points, with bounded matching of hyphenated versus compound multiword spelling. Missing names/descriptions are not filled in.

Usable company URL (25), mapped geography (9), corroborated source agreement (10), exact-ID cached identity/service clues (6/8) and recent failed crawl (-12) remain transparent. A complete mapped address adds 3 and explicit legal-form wording in a map name adds 12 as a prioritisation clue. A branded name without a form stays visible and can still qualify from its website. The clue does not set legal_form, prove a legal entity, change the legal-form allowlist, resolve conflicts, or count as qualification evidence. This deliberate ordering tradeoff can push valid branded records down; examples below show both rises and falls. Source confidence remains a tie-break, rather than a business-qualification score.

Overture now applies the generic relevance order to a bounded in-memory reservoir **before** its source cap, across all intersecting row groups that fit the existing transport/time/memory budgets. The cache key includes profile terms and adapter version. A budget failure still fails explicitly rather than silently scanning Germany or presenting partial coverage as complete.

| Population | Old rank | New rank | New score |
| --- | --- | --- | --- |
| Identical historical Hannover pool (498) | 397 | 119 | 81 |
| Fresh Hannover Both pool (982) | Different population | 218 | 81 |

## Fair old/new budget comparison

These are **retrospective retrieval counts on fixed real discovery cohorts and frozen accepted/review labels**, not independently verified registry accuracy and not two randomized live samples. Each old/new comparison uses the same candidate pool, profile rules and cached clues. A website-attempt slot means a usable, non-closed, non-cached candidate in the prefix; original cached results consume no attempt and are tracked separately in ranking-comparison.json. Cache decisions come from the original parent run, not the later offline replay flag. Duplicate legal-company outcomes count once. Historical later evidence may already be reflected in the frozen company verdict. Unknown unattempted results remain unknown. No unseen candidate is labelled excluded or treated as a failure. The fully observed Berlin release prefixes allow exact retrieval comparisons at all requested budgets; other cells show lower bounds and missing observations.

| Fixed cohort | Website slots | Old qualified | New qualified |
| --- | --- | --- | --- |
| Quality and scale · München · evidence revalidation | 20 | 8 | 9 |
| Quality and scale · München · evidence revalidation | 50 | 13 | >=14; 20 unobserved |
| Quality and scale · München · evidence revalidation | 100 | >=17; 20 unobserved | >=17; 31 unobserved |
| Quality and scale · Berlin · evidence revalidation | 20 | 11 | 16 |
| Quality and scale · Berlin · evidence revalidation | 50 | 20 | >=25; 8 unobserved |
| Quality and scale · Berlin · evidence revalidation | 100 | >=26; 20 unobserved | >=26; 24 unobserved |
| Quality and scale · Hamburg · evidence revalidation | 20 | 9 | 13 |
| Quality and scale · Hamburg · evidence revalidation | 50 | 21 | >=22; 9 unobserved |
| Quality and scale · Hamburg · evidence revalidation | 100 | >=28; 20 unobserved | >=25; 42 unobserved |
| Release acceptance · Berlin · 500 / 200 · evidence revalidation | 20 | 17 | 20 |
| Release acceptance · Berlin · 500 / 200 · evidence revalidation | 50 | 29 | 34 |
| Release acceptance · Berlin · 500 / 200 · evidence revalidation | 100 | 39 | 51 |
| PolePosition validation · unseeded-overture | 20 | 5 | >=3; 15 unobserved |
| PolePosition validation · unseeded-overture | 50 | >=5; 30 unobserved | >=3; 45 unobserved |
| PolePosition validation · unseeded-overture | 100 | >=5; 80 unobserved | >=3; 95 unobserved |

The Berlin release result of **17→20 / 29→34 / 39→51** at 20/50/100 slots is a sample result. Hamburg and Munich illustrate incomplete historical coverage and displaced branded companies. It is not evidence that the new order always wins; no weights were tuned to a particular company or to maximize these reported labels.

## Known-company rankings across cities

| Frozen cohort | Known map/company name | Old rank | New rank | Overture | OSM | Original collection decision | Current facts requalification |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Quality and scale · München · evidence revalidation | ONE Business & Technology GmbH | 1 | 62 | Not seen in retained pool | Observed | website_fetched | qualified |
| Quality and scale · München · evidence revalidation | Abiona It Solutions | 3 | 64 | Observed | Observed | website_fetched | qualified |
| Quality and scale · München · evidence revalidation | Crossx-it \| Managed Services Und It Consulting | 5 | 66 | Observed | Not seen in retained pool | website_fetched | qualified |
| Quality and scale · München · evidence revalidation | Clb-it Gmbh | 12 | 1 | Observed | Observed | website_fetched | qualified |
| Quality and scale · München · evidence revalidation | Netdescribe Gmbh \| It Consulting \| Security Analytics \| Netzwerk Monitoring | 13 | 3 | Observed | Not seen in retained pool | website_fetched | qualified |
| Quality and scale · München · evidence revalidation | Acit Gmbh - It Beratung | 16 | 4 | Observed | Not seen in retained pool | website_fetched | qualified |
| Quality and scale · Berlin · evidence revalidation | ONE Business & Technology GmbH | 1 | 4 | Not seen in retained pool | Observed | website_fetched | qualified |
| Quality and scale · Berlin · evidence revalidation | Bederov GmbH | 2 | 6 | Not seen in retained pool | Observed | website_fetched | qualified |
| Quality and scale · Berlin · evidence revalidation | Konnektiv | 3 | 13 | Not seen in retained pool | Observed | website_fetched | qualified |
| Quality and scale · Berlin · evidence revalidation | net-brain IT Consulting GmbH | 4 | 1 | Observed | Not seen in retained pool | website_fetched | qualified |
| Quality and scale · Berlin · evidence revalidation | Pit Services | 5 | 5 | Observed | Observed | website_fetched | qualified |
| Quality and scale · Berlin · evidence revalidation | Blisse Systemhaus Gmbh | 7 | 2 | Observed | Not seen in retained pool | website_fetched | qualified |
| Quality and scale · Hamburg · evidence revalidation | valantic | 2 | 165 | Not seen in retained pool | Observed | website_fetched | qualified |
| Quality and scale · Hamburg · evidence revalidation | Eraneos Germany GmbH | 4 | 85 | Not seen in retained pool | Observed | website_fetched | qualified |
| Quality and scale · Hamburg · evidence revalidation | Eraneos Analytics Germany GmbH | 5 | 86 | Not seen in retained pool | Observed | website_fetched | qualified |
| Quality and scale · Hamburg · evidence revalidation | Infinit Gmbh | 10 | 2 | Observed | Observed | website_fetched | qualified |
| Quality and scale · Hamburg · evidence revalidation | Xaas Gmbh & Co. Kg | 13 | 3 | Observed | Observed | website_fetched | qualified |
| Quality and scale · Hamburg · evidence revalidation | Oestmann Gmbh | 16 | 5 | Observed | Not seen in retained pool | website_fetched | qualified |
| Release acceptance · Berlin · 500 / 200 · evidence revalidation | ONE Business & Technology GmbH | 1 | 22 | Not seen in retained pool | Observed | website_fetched | qualified |
| Release acceptance · Berlin · 500 / 200 · evidence revalidation | Bederov GmbH | 2 | 25 | Not seen in retained pool | Observed | website_fetched | qualified |
| Release acceptance · Berlin · 500 / 200 · evidence revalidation | Konnektiv | 3 | 39 | Not seen in retained pool | Observed | website_fetched | qualified |
| Release acceptance · Berlin · 500 / 200 · evidence revalidation | net-brain IT Consulting GmbH | 4 | 2 | Observed | Not seen in retained pool | website_fetched | qualified |
| Release acceptance · Berlin · 500 / 200 · evidence revalidation | Ict Berlin Gmbh | 5 | 1 | Observed | Observed | website_fetched | qualified |
| Release acceptance · Berlin · 500 / 200 · evidence revalidation | E-company Consultants It Beratung Gmbh | 6 | 3 | Observed | Not seen in retained pool | website_fetched | qualified |
| PolePosition validation · unseeded-overture | Leineglück Online-marketing | 1 | 122 | Observed | Not queried | website_fetched | qualified |
| PolePosition validation · unseeded-overture | KONTOR4 GmbH \| Internetagentur & Online-Marketing | 2 | 1 | Observed | Not queried | website_fetched | qualified |
| PolePosition validation · unseeded-overture | Webexperten Online-marketing Gmbh | 13 | 4 | Observed | Not queried | website_fetched | qualified |
| PolePosition validation · unseeded-overture | Aufgesang | 16 | 133 | Observed | Not queried | website_fetched | qualified |
| PolePosition validation · unseeded-overture | Look//one Gmbh | 17 | 6 | Observed | Not queried | website_fetched | qualified |
| PolePosition validation · unseeded-overture | Rock-u-online | 19 | 135 | Observed | Not queried | website_fetched | qualified |
| PolePosition validation · unseeded-overture | PolePosition Solutions GmbH | 397 | 119 | Observed | Not queried | website_limit | needs_review |

These names are post-query audit lookups, not discovery seeds. The final column passes retained facts through current production qualification offline, without new website requests or registry verification. Original source/attempt decisions come from the parent collection run, not the later evidence-replay flag. The retrospective yield table retains its explicitly frozen labels; current requalification checks are reported separately. For source presence and legal/contact evidence of the fresh cohort, see the examples below. A missing company outside a capped source pool cannot be claimed absent from its source. “Not seen” also does not merge differently named records just because a domain happens to match.

## Continuation and live Hannover experiment

Run `d326669a-dca5-4331-87be-3d3e243bf530` uses the same imported Hannover municipality, existing marketing-agency and automation/IT-consulting profiles, and all seven existing allowed legal forms as the earlier validation. Both sources were selected. Maximum retained/processed candidates: 1,000; six pages per website; cumulative website ceilings 20, 50, 100, 200, 250. Each continuation adds at most 200 attempts and keeps the global 10,000-request ceiling. Refresh was false, so valid recent exact-ID/profile/version cache facts can be reused without a new website attempt. Only one real research job was active. No company-specific website was inserted.

| Source | Raw profile/municipality matches | Source bytes / requests | Notes |
| --- | --- | --- | --- |
| Overture | 874 | 13468380 bytes / 34 Range requests | Pinned release 2026-10-21.0 |
| OpenStreetMap | 125 | 0 network requests during discovery | Local office-based city extract; attribution retained |
| Deduplicated | 982 | Strong evidence; domain alone never merges | 17 record merges |

Fresh OSM mapping support includes the selected existing marketing-agency taxonomy and explicitly described process automation in IT/consulting offices. Advertising/IT office tags remain broad discovery clues, not website qualification. The municipal cache includes all office tags and referenced members, while the adapter still selects only supported profiles.

| Cumulative actual attempts | Websites with pages | Qualified companies | Review records | Excluded | Unprocessed/deferred | Cache reuse | Transports | Last completed batch seconds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 20 | 20 | 10 | 177 | 30 | 764 | 1 | 146 | 3.3 |
| 50 | 45 | 19 | 197 | 30 | 734 | 1 | 326 | 301.29 |
| 100 | 73 | 28 | 236 | 30 | 685 | 1 | 567 | 257.06 |
| 200 | 146 | 49 | 308 | 30 | 585 | 1 | 1098 | 716.54 |
| 250 | 181 | 56 | 350 | 30 | 535 | 1 | 1374 | 358.27 |

Final Hannover review records are broken down below. Evidence-gap categories are non-exclusive; none includes the separate 535 unprocessed/deferred candidates.

| Assessment status | Review records |
| --- | --- |
| assessed | 115 |
| access_failed | 68 |
| not_assessed_no_website | 164 |
| not_assessed_rejected_url | 3 |

| Evidence-gap category (non-exclusive) | Review records |
| --- | --- |
| unknown_legal_form | 58 |
| insufficient_profile | 85 |
| conflicting_or_uncertain_identity | 40 |
| no_legal_notice | 17 |
| blocked_or_inaccessible | 68 |
| no_website | 164 |
| conflicting_contacts | 5 |
| rejected_url | 3 |

Discovered/deduplicated candidates are map records, not guaranteed unique legal companies. Result counts are legal-identity snapshots and can be lower after post-crawl register-linked merging. Missing/rejected website records remain visible and explicitly not assessed. Budget-deferred candidates have no company-validation snapshot or verdict. The workbook includes every retained contributing source record, including deferred candidates.

`POST /api/runs/{id}/continue` admits explicit additional candidate/website budgets for a stopped saved discovery pool. It freezes numeric queue order and priority/source evidence, leaves completed candidates done, reuses the discovery checkpoint, and promotes waiting candidates in order. Legacy website-limit review placeholders alone are reopened; actual access failures are not silently recrawled. Global requests, attempt counts, suppression, cancellation, generation guards and worker recovery remain in force. Existing exports are versioned/invalidated before a new processing generation; downloaded validation checkpoints preserve each measured stage.

The first live 20-attempt generation exposed a real scaling defect: repeated full company-cache scans and no heartbeat while marking hundreds of deferrals caused the status API to declare an interruption. Completed website work was retained. The same run was resumed after fixing one exact-ID cache index per batch, heartbeat updates during metadata work, and stale-generation guards. Recovery retained **20 attempts and 146 requests**, adding no website recrawl; remaining metadata work finished in **3.3 seconds**. A timed integration regression simulates more than 90 seconds of deferral work and asserts a live heartbeat and a single company-cache SELECT. This incident is not hidden as a successful uninterrupted run.

A later generation also suffered an **unexpected RQ workhorse termination**. RQ recorded start 2026-11-02 00:08:56 UTC, end 06:26:06 UTC, a configured 7,320-second timeout, and “Work-horse terminated unexpectedly; waitpid returned None”. Logs/polling have large wall-clock gaps; the underlying host/VM or termination cause was not established, and an OOM or sleep event is not asserted. The saved status was interrupted with 59 attempts started and 58 candidate attempts completed. The unfinished candidate alone was eligible for retry. One orphan temporary stats file recorded four transport attempts and 76,093 bytes; no complete page result remained, so no company facts were injected from it.

Generic durability fixes now persist in-flight request limits and minimal request telemetry in the shared data volume, settle interrupted attempts from those counters, and retain a conservative request ceiling where legacy telemetry cannot be linked durably. This experiment reserves **24 requests** for its one legacy unfinished attempt; the reported transport counter excludes that uncertainty. Both the counter and uncertainty consume the unchanged global budget. Normal completed candidates remain skipped, while an unfinished attempt can be repeated. The interrupted transport ceiling is not a guessed contact or an extraction result. This second incident remains a reliability limitation in interpreting the experiment.

PolePosition’s fresh discovery audit: queue **218**, priority **81**, sources `['8639ff9a-f514-4a95-84f3-1b14e32ace98']`, decision **website_attempt_failed**, crawl `{'errors': ['Cross-site robots redirect refused.'], 'requests': 1, 'attempted': True, 'url_rejections': [], 'page_count': 0}`. Actual result reasons: `['Website unavailable: Cross-site robots redirect refused.', 'Candidate-to-website identity is insufficiently corroborated.', 'No selected business-profile evidence found on the visited company pages: Validation · Marketing agencies, Validation · Process automation.', 'Allowed legal form not explicitly established from company legal identity.', 'No Impressum/legal notice fetched within the crawl limits.']`. The target is selected and attempted by ordinary continuation. Robots/access failure is separate from source presence or ranking; no cross-site robots redirect or related-site fallback was allowed.

### Fresh qualified examples and evidence

| Queue rank | Extracted legal name | Form | Discovered source(s) | Selected profile / published service terms | Published legal address | Published company contacts | Evidence URLs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | KONTOR4 GmbH | GmbH | overture | Validation · Marketing agencies / Online-Marketing; SEO | Georgstraße 48, 30159 Hannover | +49 511-99 99 58 90; info@kontor4.de | https://www.kontor4.de/; https://www.kontor4.de/digitalagentur-hannover/; https://www.kontor4.de/impressum/; https://www.kontor4.de/kontakt/; https://www.kontor4.de/ueber-uns/ |
| 2 | WebExperten Online-Marketing GmbH | GmbH | overture | Validation · Marketing agencies / Online-Marketing; Suchmaschinenoptimierung; SEO | Karmarschstraße 50,, 30159 Hannover | +49 (0) 511 16 59 78 031; info@webexperten.net | https://www.leineglueck.de/; https://www.leineglueck.de/impressum/; https://www.leineglueck.de/kontakt/; https://www.leineglueck.de/marketingberatung-hannover/; https://www.leineglueck.de/ueber-uns/; https://www.webexperten.net/; https://www.webexperten.net/impressum/; https://www.webexperten.net/kontakt/ |
| 3 | LOOK//one GmbH | GmbH | overture | Validation · Marketing agencies / Online-Marketing; Suchmaschinenoptimierung; SEO | Unknown | +49 (0)511 399 397 - 0 / | https://www.look-one.de/; https://www.look-one.de/impressum_haftungsausschluss.php; https://www.look-one.de/kompetenzen/beratung/index.php; https://www.look-one.de/kontakt_anfahrt.php; https://www.look-one.de/leistungen/branding/index.php; https://www.look-one.de/leistungen/index.php |
| 4 | HUisHU. Digitale Kreativagentur GmbH | GmbH | osm, overture | Validation · Marketing agencies; Validation · Process automation / Online-Marketing; IT-Beratung | Deisterstraße 32, 30449 Hannover | info@huishu-agentur.de | https://www.huishu-agentur.de/impressum/; https://www.huishu-agentur.de/leistungen/; https://www.huishu-agentur.de/team/ |
| 9 | wendweb GmbH | GmbH | osm, overture | Validation · Marketing agencies; Validation · Process automation / Online-Marketing; Suchmaschinenoptimierung; SEO; Digitalisierungsberatung | Werftstraße 17, D-30163 Hannover | 4905115547460; + 49 (0)511 55 47 46-0; info@wendweb.de | https://www.wendweb.de/; https://www.wendweb.de/impressum; https://www.wendweb.de/kontakt; https://www.wendweb.de/leistungen; https://www.wendweb.de/leistungen/beratung-strategie; https://www.wendweb.de/leistungen/webentwicklung |
| 27 | IP SYSCON GmbH | GmbH | overture | Validation · Process automation / IT-Beratung | Unknown | +49 511 850303-0; info@ipsyscon.de; +49 951 917688-0; +49 421 16879-0; +49 201 8579638-0; +49 541 200788-10 | https://www.ipsyscon.de/impressum-1; https://www.ipsyscon.de/kontakt; https://www.ipsyscon.de/netzinformation/services; https://www.ipsyscon.de/services/beratung |

Geography is the mapped office point within the selected polygon plus retained site/address evidence under existing rules; it is not a claim that every headquarters or service area lies in Hannover. “Process automation” is the existing inclusive automation/IT-consulting validation profile; a match on IT-Beratung does not by itself establish process-automation services. No management title establishes ownership and no website-only register publication is independent registry verification. Names, role titles, person-specific contacts, services and source dates remain in the actual Sources/Contacts worksheets; unavailable fields are blank.

### Qualified contact availability

| Field | Qualified companies with field | Missing percent |
| --- | --- | --- |
| general_email | 47 | 16.1 |
| telephone | 49 | 12.5 |
| usable_contact | 53 | 5.4 |
| management_names | 42 | 25 |
| director_email | 2 | 96.4 |
| explicit_owners | 0 | 100 |
| owner_business_email | 0 | 100 |
| verified_service_categories | 56 | 0 |
| registered_address | 43 | 23.2 |
| service_areas | 3 | 94.6 |

Denominator: qualified snapshots only. Usable contact means published accepted email and/or telephone, never just a URL or guessed address. Availability is not deliverability or independent accuracy verification.

## Separate fresh Berlin check

Run `dd7e3ea0-f1b5-48f6-814d-d03110505f80` started only after Hannover finished, with Both, the existing consulting profiles/forms from the frozen Berlin release cohort, a 1,000-candidate ceiling, six pages/site, normal cache and **20** actual website attempts. No company was seeded. This is an additional prospective check; it is not the same selected sample as the retrospective table.

| Metric | Actual |
| --- | --- |
| Raw Overture / OSM candidates | {'overture': 389, 'osm': 213, 'csv': 0} |
| Deduplicated candidates | 596 |
| Unique usable website domains | 447 |
| Actual website attempts / sites with pages | 20 / 20 |
| Qualified / review / excluded | 19 / 124 / 30 |
| Remaining unprocessed | 423 |
| Cache reuse | 0 |
| Recorded transports / pages | 151 / 100 |
| Elapsed seconds | 271.91 |
| Sampled child / parent peak MiB | 350 / 212.5 |
| Sampled child CPU seconds | 52.28 |

The actual selected set overlaps the frozen new-order first 20 by **12/20** candidates. Newly selected: Assecor GmbH; Quintessenz It Consulting Gmbh; Growify GmbH; Itfinity Gmbh; Alice&Bob.Company GmbH; Musceteers It Gmbh; Heinlein Support Gmbh; Holert GmbH - Microsoft und Atlassian Berlin. Displaced: Alphainsights Gmbh; Blisse Systemhaus Gmbh; Leicht Digital Gmbh; Techlister Gmbh; Bnc Network Consult Gmbh; Solubase Gmbh; The Bristol Group Deutschland Gmbh; Interroy Healthcare Gmbh. Changes in available cached evidence, discovery-pool selection and fresh extraction mean that 19/20 here is not a controlled causal comparison against 20/20 in the retrospective cohort.

**Observed quality difference: Uckert Technology Service Gmbh** changed from frozen qualified to fresh needs_review. Actual conflict: `[{'field': 'contacts.email', 'url': 'https://www.uckert.de/impressum/', 'context': 'Published email link target differs from its visible address; no mailbox was silently selected.', 'target': 'tjameshagen@gmail.com', 'visible': ['info@uckert-technology.com']}]`. The Impressum visible company email differs from its mailto target, so the generic conflict guard correctly prevents clean qualification. No mailbox was guessed or silently selected. Specific field/context/source reasons are now presented instead of calling every contact conflict an identity conflict; classification thresholds and stored evidence remain unchanged.

| Fresh legal identity | Form | Observed contributing sources | Published matched profile | Published company contacts | Legal-notice evidence |
| --- | --- | --- | --- | --- | --- |
| Holert GmbH | GmbH | overture | IT consulting | info@holert.com; +49 89 599974700 | https://www.holert.com/impressum |
| ICT Berlin GmbH | GmbH | osm, overture | IT consulting | +49 (0) 30 / 224 940 – 45; info@ict-berlin.de | https://ict-berlin.de/impressum/ |
| net-brain IT Consulting GmbH | GmbH | overture | IT consulting | info@net-brain.it; +49 30 809972-0; +49 30 809972-50 | https://net-brain.it/impressum/ |
| GOHA Systems GmbH | GmbH | overture | IT consulting | info@goha-systems.de; 030 2201 195 22 | https://goha-systems.de/impressum |
| Heinlein Support GmbH | GmbH | overture | IT consulting |  | https://www.heinlein-support.de/impressum |

All fresh Berlin qualified rows are checked against the actual preview and workbook by the same verifier as Hannover. Missing sites remain unassessed review records and unprocessed candidates remain deferred; these are not failed company validations.

## OSM regional preparation and resources

| Item | Actual result |
| --- | --- |
| Official pinned file | https://download.geofabrik.de/europe/germany/niedersachsen-261031.osm.pbf |
| Published size | 509241627 |
| SHA-256 | f96fb6df24adcd03ecb13ab381203b08a01bb15b355caad61f7d2c42a6c410d3 |
| Published MD5 validated | 8b21740a48c9d7de1cac2284bea9fa0b |
| Download + extended PBF scan seconds | 68.47 |
| PBF scan sampled peak MiB | 91.9 |
| Office-filter bytes | 1356975 |
| Office-filter seconds / peak MiB | 52.71 / 2113.1 |
| Municipal PBF bytes / SHA-256 | 155798 / 954cc2af4677746266b41e7b21f079d5e62048c875e88869ff36508683d05f1a |
| Smart city extraction seconds / peak MiB | 9.54 / 2580.3 |
| Way-reference check | PASS; {'seconds': 3.02, 'sampled_peak_rss_mb': 1370.0, 'sampled_cpu_seconds': 2.37} |
| Repeated preparation | 1.36 seconds; regional and city cache reused; 0 PBF bytes downloaded |
| Host storage before preparation | 155,813,666,816 bytes free on Windows C:; Docker volume also reported sufficient storage |
| Docker memory available at feasibility check | 6,571,352,064 bytes |
| Regional preparation limits | {'regional_bytes': 805306368, 'download_seconds': 900, 'tool_seconds': 600, 'tool_rss_bytes': 3221225472, 'work_disk_bytes': 2147483648, 'min_free_bytes': 4294967296} |
| Container limits | 4 GiB memory; 1 CPU; 128 PIDs |
| Unchanged normal discovery/import cap | 268,435,456 bytes / 300 seconds / 1,536 MiB discovery child |

Exactly one regional PBF was downloaded. The full regional PBF is retained outside the normal discovery catalog. Two initial 1.5 GiB tool attempts stopped at the explicit memory guard (full geographic cut, then reference-preserving tag filtering); neither triggered a new download. The explicit administrator ceiling was then set to 3 GiB inside a 4 GiB container after the resource check. Successful filtering/cutting stayed under that ceiling. Temporary outputs were removed on failure. Missing resources, bad checksums, changed cache hashes, incomplete polygon coverage and reference-check failures fail closed. Refresh is deliberate, not per search.

A separate bounded **post-query** scan of the full cached regional PBF inspected name, official_name, brand, operator, website and contact:website, after ordinary production discovery had completed. It visited 46,209,093 nodes, 8,109,173 ways and 113,721 relations; matches for the compacted PolePosition name/domain: **0**. Runtime **212.54 seconds**, measured peak **175.75 MiB**, ceilings 300 seconds / 768 MiB / one CPU; network requests zero. No candidates or company facts were written. This supports a name/domain coverage gap in the pinned regional snapshot, rather than an extraction failure, while absent tags, aliases and unidentifiable records remain unknown. This diagnostic lookup was never a discovery seed or ranking rule.

This is an office-filtered city discovery extract, not a general-purpose complete municipal OSM extract. Untagged companies and businesses outside supported office tags are out of scope. The Geofabrik date is pinned and visible; the city release timestamp falls back to the provider file Last-Modified when no replication header survives extraction, and is not an OSM-object survey/update date. Individual source object update_time values are retained. No claim is made that OSM or Overture contains every company. © OpenStreetMap contributors; ODbL 1.0; regional extract by Geofabrik. Preserve attribution and applicable derivative-database share-alike/machine-readable access obligations when distributing OSM-derived data. The source URL, parent/city hashes, filter, geometry and licence remain in manifests and exported source notices. See [Geofabrik Niedersachsen](https://download.geofabrik.de/europe/germany/niedersachsen.html), [Osmium extract documentation](https://docs.osmcode.org/osmium/latest/osmium-extract.html) and [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).

Live research wall clock from original start to final completion: **31136.39 seconds**, including both interruptions, fix/deployment and recovery intervals and large unexplained wall-clock gaps. Recorded successful batch seconds after recovery: **1636.46**. Interrupted generations did not persist complete active elapsed counters; do not interpret the latter as total wall/CPU time. Sampled research child peak RSS: **298.9 MiB**; parent peak: **251.9 MiB**; sampled child CPU: **255.59 seconds**; recorded company transport attempts **1374**, additional unknown transport ceiling **24**, pages **653**. Started website attempts include one interrupted/uncheckpointed attempt; unique completed candidate attempts are 249, with 1 separate cache reuse. RSS/CPU are sampled approximations and omit unsampled process tails; whole-server CPU, TLS bytes and exact CPU during interrupted segments were not measured. The recorded transports plus the uncertainty ceiling remain below the global limit.

## Export and regression validation

| Actual downloaded stage | Qualified rows | Review rows | Source-record rows | Preview rows | Qualified field assertions | Frozen queue assertions |
| --- | --- | --- | --- | --- | --- | --- |
| berlin-both-20.json | 19 | 124 | 602 | 10 | 266 | 0 |
| hannover-both-20.json | 10 | 177 | 999 | 10 | 140 | 0 |
| hannover-both-50.json | 19 | 197 | 999 | 10 | 266 | 982 |
| hannover-both-100.json | 28 | 236 | 999 | 10 | 392 | 982 |
| hannover-both-200.json | 49 | 308 | 999 | 10 | 686 | 982 |
| hannover-both-250.json | 56 | 350 | 999 | 10 | 784 | 982 |

The verifier checks every qualified legal name/form, address, selected profile, services, explicit service areas, role attribution, company contacts, ownership email, source dates/status and evidence URLs against the actual API snapshot. It checks preview IDs against the first ten qualified Companies rows, default Companies qualification-only status, empty unknowns, all retained source IDs, saved ordering, unchanged evidence/priorities and no repeat of completed candidates across continuations. Every downloaded ZIP passes CRC; formula cells: zero. The conflicted/inaccessible automatic target stays in Needs review, not Companies. This is export/data consistency validation, not independent validation of every published claim.

| Check | Command / actual outcome |
| --- | --- |
| Backend | ./scripts/validate-backend.ps1 — 133 passed, one upstream Starlette/httpx deprecation warning; final log data/optimisation-backend-tests-final.log |
| Frontend typecheck | apps/web: corepack pnpm typecheck — passed; data/optimisation-typecheck-final.log |
| Frontend production build | apps/web: corepack pnpm build — passed; data/optimisation-web-build-final.log |
| Browser | ./scripts/validate-browser.ps1 — 3 passed, including continuation; data/optimisation-browser-tests-final.log |
| Actual Excel / queue | scripts/verify-discovery-optimisation.py — all retained downloaded stages passed; data/optimisation-excel-tests.log |
| Ranking comparison | scripts/compare-discovery-rankings.py — frozen real cohorts; unknown labels retained |
| Live experiment | ./scripts/validate-discovery-optimisation.ps1 -City Hannover — saved run, recovery and bounded continuations |
| Regional preparation | python -m app.osm_regional niedersachsen municipality:032410001001 — real cached PBF, checksum/structure/city references and repeat-cache checks |
| Whitespace / target-specific rules | git diff --check passed; no PolePosition/domain/register/person literal in services/backend/app |

New fictional regressions cover category/keyword separation, compound keyword boundaries, unknown names, immutable ordering, explicit continuation ceilings, supported OSM mappings, real Osmium city cuts/cache/tamper/storage checks, authenticated continuation without repeat crawls or fake review records, legacy budget recovery, timed metadata heartbeat/single-cache-query behaviour, idempotent interrupted-request accounting with known or missing telemetry, and specific contact-conflict presentation without changing the verdict or stored facts. All earlier extraction, legal-form, identity-conflict, robots/network, suppression, authentication and export regressions remain in the suite.

## Remaining limitations and reproduction

- Ranking clues do not establish qualification. Explicit legal-form name preference can disadvantage branded entities; no universal improvement is claimed. Incomplete retrospective cells are not exact yields. Cached facts, cap/order effects and source agreement can bias samples; shared source upstreams are not independent corroboration.
- OSM coverage here is municipal and office-tag based; unsupported/missing tags remain gaps. The regional preparer is administrator-invoked and bounded, not an automatic Germany-wide download. Large regions above 768 MiB or without resource headroom remain unavailable until deliberately prepared under an appropriate policy.
- The automatic PolePosition primary URL remains subject to the original robots/access restriction; known accessible related sites were not silently substituted. Its prior legal-name/address conflicts remain unresolved. Manual registry verification is optional and was not performed.
- Website metadata/access failures, missing Impressums, weak profile evidence, unknown forms and company conflicts still produce explicit review reasons. Deferred candidates have no company verdict. No guessed contacts, inferred ownership percentages, automated Handelsregister requests, paid services or external AI were introduced.
- Local validation artifacts are in ignored data/discovery-optimisation; source snapshots, run IDs, requests, actual workbooks and checkpoint files are retained. Re-running the wrapper reopens those checkpoints; it does not create a fresh experiment or repeat completed crawls. Historical snapshots were audited read-only, not reordered in place.

Read-only audit: `scripts/audit-discovery-optimisation.py`; frozen comparison: `scripts/compare-discovery-rankings.py`; regional preparation: the explicit Compose administrator command in README; live runs: `scripts/validate-discovery-optimisation.ps1`; export verification: `scripts/verify-discovery-optimisation.py`; this report: `scripts/generate-discovery-optimisation-report.py`. No background daily schedule is installed.
