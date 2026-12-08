# Email origin and quality audit

Date: **20 November 2026**, Europe/Berlin. Focus: the exact **20 published individual-email records** in the final national benchmark, not another discovery experiment. No application accounts, research records, contacts, counters, suppressions or old exports were rewritten.

## Result

**20/20 addresses have strong explicit public person/email attribution, supported published roles and company association, valid conventional syntax and resolving domain mail routes.** Two are also printed on separate company biographies; 18 have one email-publication URL in the bounded sources checked. No email/name/role contradiction was found. This is source-quality evidence, not mailbox verification.

| Required classification | Addresses | Meaning |
|---|---:|---|
| Publicly attributed and corroborated | 2 | Team page plus separate biography from the **same company publisher** |
| Publicly attributed, single source | 18 | One distinct email-publication URL, also rechecked currently |
| Uncertain or conflicting | 0 | None found within the checked email/person/role evidence |
| Invalid format or domain configuration | 0 | All 20 conventional addresses and six mail domains passed the stated checks |
| Generated, unverified | 0 | None among the 20 or the current national cohort |

**Independent external-publisher corroboration: zero established; none was checked. Mailbox verification/deliverability tests: zero performed.** Two pages of the same company are not independent authority. Zero observed conflicts does not rule out unpublished employment changes, shared access or contradictions on uninspected pages.

The benchmark remains **75 identified relevant people:20 published (26.67%),0 generated and55 without an individual email**. The 20-address quality census is selected on existing availability and cannot estimate national prevalence or the missing 55 people's mailbox availability.

## Frozen cohort and public-source method

The prospective protocol and exact company/person/address IDs were frozen before inspecting completeness, DNS or current pages. Inputs are the immutable final `.9` dataset under `outputs/national-benchmark-20261120/`; there were no replacements, manually injected contacts or extra pattern requests. The 20 addresses span six qualified companies.

Retained raw crawler captures were SHA-256 checked and their DOM/card context reviewed first. Repeated captures of one URL, fragments and tracking links do not create additional corroboration. We then checked only eight predeclared URLs: the six original team/contact pages and two already linked ASTRAN biographies. The existing production `SafeHandler` enforced robots, redirects, pinned public-address transport and access restrictions.

Actual targeted public access: **8 permitted HTTP 200 pages, 14 HTTP requests including robots,1,164,141 response bytes, 20.765 seconds**. Limits were 30 HTTP requests total, at most three pages per company, one active request, at least 1.5 seconds/host, existing robots delays, 20-second request timeout and 120-second overall bound. No unrelated external domain, social profile, discovery provider, search engine, form, email service or broad company crawl was contacted.

Every address was compared with its full named card, literal role, first-party publisher identity and current checked page. Current means **currently published on that page**, not independently confirmed employment or registry status. All 20 email/name/role claims were unchanged between retained and current evidence. Three records retain non-email phone/switchboard warnings (Nele Frehse, Friederike Fröhling and Martin Feemers); these were not silently resolved or reclassified as email contradictions.

## Syntax, domain and DNS checks

All 20 addresses are conventional ASCII addr-specs and passed the local syntax checks. The helper rejects malformed/control-character input and leaves unsupported international-mailbox capability unknown. It performs no network or mailbox operation.

Nineteen email domains match their company website host after canonical www removal. Nele Frehse's **frehse@media4motion.com** uses a declared company mail domain while the website is `kiel-werbeagentur.de`. Its retained Impressum names media4motion Werbeagentur GmbH and separately lists the general `info@media4motion.com`; the employee card explicitly publishes `frehse@media4motion.com`. This supports the alternate mail-domain relationship without claiming independent domain ownership or exclusive inbox control.

Windows DNS-only lookups used the OS resolver: **24 recorded lookups** for the six exact mail domains and A/AAAA records of up to three advertised MX hosts/domain. No arbitrary mail-domain enumeration, guessed DKIM selectors or SMTP connection was made. All six returned MX records with at least one resolving mail-host address. No NXDOMAIN, null-MX or broken-route result occurred. DNS can change after collection.

| Mail domain | Selected addresses | Domain-routing result |
|---|---:|---|
| astran.de | 4 | MX plus resolving mail-host address; mailbox not tested |
| lefee.de | 5 | MX plus resolving mail-host address; mailbox not tested |
| media4motion.com | 1 | MX plus resolving mail-host address; mailbox not tested |
| medienhandwerk.com | 2 | MX plus resolving mail-host address; mailbox not tested |
| msh.net | 2 | MX plus resolving mail-host address; mailbox not tested |
| muenstermann.de | 6 | MX plus resolving mail-host address; mailbox not tested |

DNS results are routing configuration only. SPF/DKIM/DMARC, catch-all behavior, recipient existence, acceptance, inbox placement, monitoring, exclusive control and marketing permission were not verified. No field is labelled deliverable or mailbox-verified.

## Per-address findings

All rows below passed the stated syntax, DNS, person association and published-role checks. `Generate=false` means published origin, not technical verification. The workbook/JSON retain the full domain results, exact IDs, collection dates, bounded card context, source hashes, alias evidence and limitations.

| Company | Person | Actual published role | Email | Public corroboration | Primary evidence |
|---|---|---|---|---|---|
| ASTRAN Business Consulting GmbH | Celin Berg | Consultant | celin.berg@astran.de | Second company biography; same publisher | [Published card](https://astran.de/team/) |
| ASTRAN Business Consulting GmbH | Roland Franz Albert | Senior Consultant | roland.albert@astran.de | Single email-publication URL | [Published card](https://astran.de/team/) |
| ASTRAN Business Consulting GmbH | John-Lloyd Lüthen | IT-Consultant | john.luethen@astran.de | Single email-publication URL | [Published card](https://astran.de/team/) |
| ASTRAN Business Consulting GmbH | Nicolas Schuhen | IT-Consultant | nicolas.schuhen@astran.de | Second company biography; same publisher | [Published card](https://astran.de/team/) |
| media4motion Werbeagentur GmbH | Nele Frehse | Geschäftsführerin | frehse@media4motion.com | Single email-publication URL | [Published card](https://kiel-werbeagentur.de/agentur/) |
| medienhandwerk.com GmbH | Dennis Möller | Head of Digital // Webentwicklung | dm@medienhandwerk.com | Single email-publication URL | [Published card](https://www.medienhandwerk.com/ueber-uns) |
| medienhandwerk.com GmbH | Tim Hötzendorfer | Webentwicklung | th@medienhandwerk.com | Single email-publication URL | [Published card](https://www.medienhandwerk.com/ueber-uns) |
| LeFee Werbeagentur GmbH | Friederike Fröhling | Geschäftsführung | froehling@lefee.de | Single email-publication URL | [Published card](https://lefee.de/kontakt/) |
| LeFee Werbeagentur GmbH | Martin Feemers | Geschäftsführung | feemers@lefee.de | Single email-publication URL | [Published card](https://lefee.de/kontakt/) |
| LeFee Werbeagentur GmbH | Carina Möller | Beratung | moeller@lefee.de | Single email-publication URL | [Published card](https://lefee.de/kontakt/) |
| LeFee Werbeagentur GmbH | Julia Bechler | Beratung | bechler@lefee.de | Single email-publication URL | [Published card](https://lefee.de/kontakt/) |
| LeFee Werbeagentur GmbH | Myriam Bechtel | Beratung | bechtel@lefee.de | Single email-publication URL | [Published card](https://lefee.de/kontakt/) |
| MSH AND MORE Werbeagentur GmbH | Martin Klein | Geschäftsführer | m.klein@msh.net | Single email-publication URL | [Published card](https://msh.net/team-jobs/) |
| MSH AND MORE Werbeagentur GmbH | Phil Berger | Online Marketing Manager | p.berger@msh.net | Single email-publication URL | [Published card](https://msh.net/team-jobs/) |
| Münstermann GmbH | Daniel Neubauer | Leiter IT | d.neubauer@muenstermann.de | Single email-publication URL | [Published card](https://muenstermann.de/team/) |
| Münstermann GmbH | Dominik Münstermann | Vertreten durch / Geschäftsführender Gesellschafter | d.muenstermann@muenstermann.de | Single email-publication URL | [Published card](https://muenstermann.de/team/) |
| Münstermann GmbH | Michael Eberhardt | Vertreten durch / Geschäftsführer | m.eberhardt@muenstermann.de | Single email-publication URL | [Published card](https://muenstermann.de/team/) |
| Münstermann GmbH | Jenna Weigel | Leitung Vertriebsinnendienst & Marketing | j.weigel@muenstermann.de | Single email-publication URL | [Published card](https://muenstermann.de/team/) |
| Münstermann GmbH | Fabian Koch | IT Support | f.koch@muenstermann.de | Single email-publication URL | [Published card](https://muenstermann.de/team/) |
| Münstermann GmbH | Marcel Jänsch | IT Support | m.jaensch@muenstermann.de | Single email-publication URL | [Published card](https://muenstermann.de/team/) |

Celin Berg and Nicolas Schuhen are the two multi-page cases: their team addresses also appear on [Celin's company biography](https://astran.de/team/celin-berg/) and [Nicolas's company biography](https://astran.de/team/nicolas-schuhen/). Current and original collection dates remain separate. No management seniority, ownership percentage or employment continuity was inferred from a bare representation or an address pattern.

## Generation origin and the earlier five suggestions

The national benchmark contains **zero preferred generated suggestions and zero generated alternatives**, including all 206 person records and all 43 application workbooks. The qualified75-person UI/export scope is **20 false,0 true,55 unknown**. All 206 JSONL records are29 false/0 true/177 unknown; these broader records include review/non-decision/contact-type data and are not the 75-person denominator.

The retained actual workflow evaluated 54 distinct missing-email contacts. Every result was withheld:

| Actual reason | Contacts |
|---|---:|
| No supported named-person examples for an observed company pattern | 49 |
| Unresolved middle/compound-name transformation | 2 |
| Conflicting observed naming patterns | 3 |

One missing person, Egon Hesse, has no generation result because an intermediate Company-only cached publication pre-filter skipped it. Current effective UI/detail and canonical Excel correctly treat that address as general company contact, not his personal email. Therefore only 54/55 missing cases were evaluated; zero suggestions is not proof that every possible pattern was exhausted. This audit made **no new generation requests**.

The earlier 60-company audit is a different cohort/evidence/qualification scope:76 identified people,73 profile-relevant across all outcomes,7 published individual emails,5 unverified suggestions and 61 without either. The five proposals came from three companies: Eraneos Analytics(1), Eraneos Germany(2) and RA-MICRO(2), supported by observed named-example counts1/2/2/3/3. The one-example proposal was explicitly low-evidence. None of those three generating company IDs is in the current 68 qualified-company cohort. Two RA-MICRO-named candidates remain deferred by the website budget; this does not establish global discovery absence.

The earlier qualified-only scope was68 relevant people: 4 published, 3 suggested and 61 missing; the review-company RA-MICRO contributes the other two suggestions only to the broader legacy scope. These are retained historical proposals, not verified mailboxes. We did not recreate them or loosen criteria to make the national generation count positive.

| Actual workbook scope | Rows | Generate=false | Generate=true | Blank/unknown |
|---|---:|---:|---:|---:|
| Final national styled Kontakte, all 43 workbooks | 108 | 22 | 0 | 86 |
| National qualified own-decision-maker subset | 75 | 20 | 0 | 55 |
| National legacy Contacts, person rows | 204 | 29 | 0 | 175 |
| Earlier60-company styled Kontakte | 95 | 4 | 3 | 88 |
| Earlier60-company legacy Contacts | 101 | 7 | 5 | 89 |

The two extra published styled national rows are non-decision-makers, not extra covered people among75. Broader legacy views include review/non-decision records; apparent generic aliases outside the 20-address census were not validated as individual emails in this task. No whole-installation quality claim is made for unreviewed historical addresses.

## Database, UI and Excel flag reconciliation

The database stores address origin/kind/status and dated evidence; Generate is a derived tri-state, not an independently trusted verification bit. Twenty-two historical `origin=published` Address rows belong to the 75-person cohort, including the two previously corrected company mailboxes. Their preserved historical origin is not a current count of 22 individual emails.

A fresh READ ONLY database transaction ran the production dashboard presenter on all 75 exact company/person pairs: **20 Generate=false,0 true,55 unknown**, with exact equality to canonical individual-email values. The two historical company mailbox rows remain stored but do not appear as current individual-email claims. No auth session was created. The existing Vue presenter maps booleans exactly to true/false/unknown; table labels and Excel preserve that distinction. False establishes neither deliverability nor permission.

All 43 existing national XLSX hashes/tri-state values were checked read-only. The new audit workbook has the 20 selected addresses, typed boolean false for all 20, Generate immediately after Email and separate public-attribution/DNS/corroboration/review fields. Historical generated proposals keep true; absent/unresolved cases stay empty/unknown.

## Paid-provider evidence and comparison

The user supplied updated aggregates, not a source export:

| Reported paid-provider statistic | Count |
|---|---:|
| Companies collected | 44,825 |
| People identified | 3,808 |
| People with checked individual professional emails | 1,723 |
| Campaign-ready contacts | 1,338 |
| Campaign-ready companies | 1,336 |

The reported checked-email rate is **1723/3808=45.2468487395%, rounded 45.25%**, assuming all identified people were in scope. This supersedes use of the previously quoted unconfirmed 59.9% for this new audit; old dated benchmark artifacts are preserved.

The bounded local inventory examined 1863 directory entries across the project, parent Crawler folder, Desktop and Downloads to depth 2; no truncation. It identified 104 tables: 100 known CompanyScout exports and 4 unrelated filenames whose private contents were not inspected. **No authorised paid-provider reference export was identified in those locations**. This is not proof that no such file exists elsewhere.

Without row-level origin/status fields, the following counts are **unknown, not zero**: generated addresses, public-source addresses, positive provider-verified addresses and checked-but-rejected addresses. Neither 1723 checked nor its difference from 1338 campaign-ready establishes those categories. The 385-contact readiness gap must not be called rejected; the 2085 identified people without a checked address must not be called failed verification.

| Measurement | CompanyScout | Paid provider | Comparability |
|---|---|---|---|
| Identified people | 75 in the qualified benchmark scope | 3808 reported | Unmatched populations, different selection/qualification scopes |
| Explicit public individual-email attribution | 20/75=26.67% | Unknown | Only CompanyScout public-origin evidence inspected |
| Provider-reported checked individual emails | Not a performed provider verification | 1723/3808=45.25%, assuming scope | Checking method/outcomes and origin unknown |
| Syntax plus domain routing checks | 20/20 available published addresses | Unknown | Selected-address technical audit; not mailbox verification |
| Generated suggestions | 0 in current benchmark;5 historical in broader earlier scope | Unknown | Do not infer from checked or ready totals |
| Positive mailbox verification / rejected after check | Not performed | Unknown | No supported comparable measurement |
| Campaign readiness | Not assessed; sender disabled | 1338 contacts/1336 companies reported | Qualification/publication is not permission or campaign readiness |

There is no supported head-to-head verified-email rate or matched-company/person comparison. A future authorised provider file needs company/person IDs, original email, origin/generation indicators, actual check method/date/result and campaign-ready definition, including missing/rejected rows. Existing offline comparison instructions remain in [BENCHMARK.md](BENCHMARK.md); no platform API or scraping was used.

## Tests, preservation and deliverables

- Audit-helper boundary/semantics tests: **16 passed**; malformed syntax, unknown international capability, DNS-only/generated/uncertain states and duplicate-page corroboration controls. An initial malformed-address test exposed an unhandled parser exception in the new audit utility; the helper was corrected and the final 16 passed. No production parser was changed.
- Existing applicable backend suggestion/attribution tests: **71 passed**, one unrelated isolated-database profile-edit test explicitly deselected, one existing TestClient warning. Command: `python -m pytest -q -p no:cacheprovider tests/test_email_suggestions.py tests/test_decision_suggestions.py tests/test_testimonial_affiliation.py -k "not older_profile_edit_preserves_role_weights_and_explicit_null_resets"` in the pinned backend image with networking disabled, read-only source,384MiB/0.5CPU and delivery flags false.
- Retained/current DOM proof controls: **6 passed**, network disabled; an email localpart cannot create a separately published person name and partial names cannot be expanded.
- Live read-only DB/UI presenter reconciliation: **75/75 exact pairs matched**,20 false/55 unknown/0 true; no data or session writes.
- Existing43 national workbook hashes/values verified; new styled audit workbook: **383 saved-file/roundtrip/security checks passed**,20 typed false flags, all required columns and no macros/external workbook links. Native Excel 16 opened read-only with macros disabled/link updates off, recalculated 8 formulas, found zero errors and kept file bytes unchanged; seven rendered views were visually inspected.
- The preferred artifact runtime was unavailable; the skill's fallback used existing pinned XlsxWriter 3.3.1 without installing/upgrading dependencies. Initial host QA lacked IANA timezone data; the same validator passed in the existing Linux runtime. Times displayed in the workbook use Europe/Berlin. The operation marker ran exactly once.

Before/after read-only fingerprints matched **all 18 tables and 80 cache/export files in the original installation, plus 18 tables and 204 files in the benchmark copy**, with application/configuration hashes unchanged. The sender remains paused, emergency stop enabled, mailbox disconnected and every delivery/access flag false. Original accepted history remains 3, unsubscribe/suppression and counters unchanged; all queues/runs/outbox were idle. No new mailbox authentication, generation endpoint, message, retry, scheduled sending, recipient probe or form submission occurred.

Actual requested files:

- [Styled20-address audit workbook](../outputs/email-origin-quality-20261120/CompanyScout-Email-Origin-and-Quality-Audit.xlsx).
- [Complete per-address audit JSON](../outputs/email-origin-quality-20261120/email-quality-audit.json).
- [File/evidence manifest](../outputs/email-origin-quality-20261120/manifest.json).
- Raw retained/current proof, prospective URL/DNS records, origin inventory, test logs and preservation fingerprints remain under `data/email-origin-quality-20261120/`.

**No real email was sent. No mailbox was reconnected or probed.** Mailbox existence, recipient acceptance, catch-all status, inbox/spam placement, bounce behavior, exclusive control, actual monitoring, current employment and permission to contact remain unverified. Publication, DNS and naming patterns cannot answer those questions. No live mailbox check was performed or enabled.
