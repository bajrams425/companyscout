# CompanyScout release acceptance and business validation

Observed **2026-11-01, Europe/Berlin**. The application remains free and self-hosted. No discovery provider, paid API, external AI model, subscription, paid-platform scraping or automated Handelsregister collection was added. The existing IT consulting profile and seven-form allowlist were retained.

## Acceptance decision

**Ready for controlled internal daily research on the existing loopback instance, with human review of shortlisted evidence and uncertain contacts.** This is conditional acceptance for assisted research, not an unattended verified-contact database, registry certification or an approved broad-network deployment. The bounded full run completed and functional/export checks passed. Known frontend build-dependency advisories remain documented below; that audit is not clean. Optional paid-crawler business validation remains pending because no input file was supplied.

Historical snapshots remain unchanged. The review audit examines their recorded facts and reasons, while current presentation separates unassessed candidates. Fresh sample captures are audit material, not manual backfills into historical companies. The new full run uses the corrected production extractor.

## The 529 historical review records

These are the corrected cohorts from the three-city validation: Berlin `a08ae0f3-6636-4ba5-b95f-6069ae0aa586`, Hamburg `edc4846c-96f1-4081-92fa-2b890d2c144e`, Munich `d1108875-f7aa-49cc-a379-2d75fc2a46ec`. All 529 records were inspected programmatically with their retained crawl flags, page counts, errors and exact decision reasons. Their per-record audit is retained locally in `data/release-acceptance/historical-audit.json` and `review-records.csv`, including the original reasons.

| City | Review records | Website budget / unassessed | No website | Rejected URL | No permitted page | Pages returned; evidence insufficient |
| --- | --- | --- | --- | --- | --- | --- |
| Berlin | 174 | 120 | 0 | 0 | 10 | 44 |
| Hamburg | 172 | 120 | 0 | 0 | 21 | 31 |
| Munich | 183 | 120 | 0 | 0 | 18 | 45 |
| Total | 529 | 360 | 0 | 0 | 49 | 120 |


**360/529 (68.1%) were not company validations at all.** Each city reached its 80-website budget and recorded 120 remaining selected candidates without visiting them. Current UI, detail responses and Excel label these as not assessed and show the budget reason without presenting untested legal/profile/Impressum fields as extraction failures. The stored historical verdict/reason audit is preserved.

There were zero missing-site/rejected-URL cases within these selected 600 records because prioritisation selected usable websites first. They were not removed from discovery: the wider pools retained 83/55/78 candidates without usable URLs for Berlin/Hamburg/Munich, and 208/101/159 additional candidate-cap deferrals. Candidate-cap deferrals do not create company result snapshots. These counts are not website failures and must not be used to inflate success percentages.

Among the **120 accessed-but-unqualified** records, the following gaps overlap; they must not be added as mutually exclusive failures. Gaps in the 360 budget skips or 49 inaccessible sites are not counted as independently observed extraction defects.

| Evidence gap | Berlin | Hamburg | Munich | Total |
| --- | --- | --- | --- | --- |
| No Impressum/legal notice | 8 | 12 | 15 | 35 |
| Legal form unknown | 35 | 23 | 39 | 97 |
| Insufficient selected profile evidence | 24 | 24 | 28 | 76 |
| Geographic mismatch/uncertainty | 0 | 0 | 0 | 0 |
| Conflicting or insufficient company identity | 13 | 9 | 13 | 35 |
| Other extraction/source-state reason | 0 | 0 | 0 | 0 |


Zero geographic-review reasons reflects the selected mapped-office policy and pool, not an independent assertion that every map address is current. Identity uncertainty includes insufficient corroboration as well as explicit conflicts. Missing legal/profile information is uncertainty; it is not proof that a company is ineligible.

The identity union separates into **17 explicit conflict records** (Berlin 8, Hamburg 3, Munich 6) and **30 insufficient-identity records** (9/9/12); 12 have both, giving 35 unique accessed review records. These are evidence reasons, not proof that a legal company does not exist.

| Exact retained access error (49 inaccessible records) | Occurrences |
| --- | --- |
| Cross-site robots redirect refused. | 11 |
| Robots URL returned an HTML/login page; crawling withheld. | 8 |
| [Errno -2] Name or service not known | 5 |
| CAPTCHA/blocking page; no bypass attempted. | 3 |
| Robots unavailable (403); crawling withheld. | 3 |
| Robots unavailable (429); crawling withheld. | 2 |
| Path disallowed by robots.txt. | 2 |
| Response exceeds HTML size limit. | 2 |
| HTTP 404: http://www.itsparrow.com/ | 1 |
| [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: unable to get local issuer certificate (_ssl.c:1010) | 1 |
| The read operation timed out | 1 |
| HTTP 403: https://www.keding-direct.de/ | 1 |
| [SSL: SSLV3_ALERT_HANDSHAKE_FAILURE] ssl/tls alert handshake failure (_ssl.c:1010) | 1 |
| [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: Hostname mismatch, certificate is not valid for 'wachstumsengel.com'. (_ssl.c:1010) | 1 |
| Robots unavailable (503); crawling withheld. | 1 |
| [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: self-signed certificate (_ssl.c:1010) | 1 |
| timed out | 1 |
| No permitted page returned; no additional error detail retained. | 1 |
| [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: Hostname mismatch, certificate is not valid for 'www.hscom.one'. (_ssl.c:1010) | 1 |
| Robots unavailable (420); crawling withheld. | 1 |
| [SSL: TLSV1_ALERT_INTERNAL_ERROR] tlsv1 alert internal error (_ssl.c:1010) | 1 |


The crawler did not bypass robots, CAPTCHA, certificate failures or access restrictions. A legal notice not reached within a six-page crawl is not proof that no legal notice exists. The 35 no-notice cases above actually returned other pages; the 49 access failures never supplied enough permitted page evidence to evaluate Impressum extraction.

## Why all three cities had zero exclusions

The allowlist contained every legal form recognised by this application: GmbH, UG (haftungsbeschränkt), AG, OHG, KG, GmbH & Co. KG and e.K. The saved IT consulting profile had **no exclusion keywords**. Permanently closed discovery records were ranked after open records and did not enter the 200-record cohorts. Thus no positive exclusion rule fired. Unknown/unrecognised forms, missing profile evidence, uncertain geography and identity conflicts deliberately remain review cases. An unrecognised GbR/e.V. is not automatically asserted to be a proven disallowed company.

Eight controlled classification cases verify: published allowed form + identity/profile/geography → qualified; known published disallowed form → excluded; explicit configured exclusion keyword → excluded; source permanently closed → source-status exclusion; unknown legal form, missing profile, missing geography or conflicting identity → review. Three further budget/missing/rejected tests confirm that unattempted candidates do not acquire failed-evidence reasons. No qualification requirement was weakened.

## Contact quality of the 69 usable-contact results

The 71 run results represent **70 distinct stored legal-company IDs**, because ONE Business & Technology appears in two cities. Rates below retain the requested run-result denominator. “Usable” is published general company email, general company telephone or a published named-person business email. A website URL, manager name alone, guessed email, founder title or management title alone cannot satisfy it. Usable means available, not deliverable or independently correct.

| Field | Within 69 usable results | Percent of 69 | Within all 71 qualified | Missing percent of 71 |
| --- | --- | --- | --- | --- |
| General company email | 63 | 91.3 | 63 | 11.3 |
| General company telephone | 61 | 88.4 | 61 | 14.1 |
| Named management / representation | 48 | 69.6 | 48 | 32.4 |
| Explicitly titled managing director | 25 | 36.2 | 25 | 64.8 |
| Published director-specific business email | 2 | 2.9 | 2 | 97.2 |
| Explicitly identified owner/shareholder | 1 | 1.4 | 1 | 98.6 |
| Published owner-specific business email | 0 | 0.0 | 0 | 100.0 |


48 management/representation results must not be described as 48 managing-director results: only 25 have an explicit director title in the frozen fields. All 69 contact-bearing results have retained company-site URL/time evidence for their extracted contact values; all three published director email addresses additionally have the person name in the bounded-card evidence. This checks provenance, not source truth. Ambit Deutschland GmbH and SoluBase GmbH have no usable contact and are not counted.

The two director-email companies are separate Eraneos legal entities on one shared website: Germany GmbH (Bodo Forstmann, Daniel Dede) and Analytics GmbH (Claudia Schulze). Their published contact cards and legal-director lists were inspected. SustainIT Automation GmbH explicitly lists Eric Sporns and Christian Kordilla as shareholders; the differently spelled founder name elsewhere is not used to fabricate an ownership correction or email. No owner-specific email was established. No email pattern generation, SMTP check or registry ownership verification occurred.

The contact audit found source/extraction defects, so **69 available contacts does not mean 69 verified accurate contact records**. In particular Unicode-dash extensions were truncated; malformed/inconsistent tel targets on some sources still require human checking. Restricted privacy/compliance/jobs mailboxes are not counted as general usable contacts.

## Reproducible independent source check

Selection is frozen before reviewing outcomes: SHA-256 of `CompanyScout release acceptance v1|city|company_id`, four lowest hashes per city from the 26/28/17 qualified cohorts. This yields 12 sampled company results. Five separately labelled risk cases test ownership, director emails, a false role heading and a suspicious legal-name prefix; they are not pooled into the sample accuracy. The audit was performed separately from the classifier by inspecting original published text and retained evidence; it was not performed by an independent registry auditor.

The 17 company checks used 16 distinct sequential site captures (Eraneos shared one capture), 82 successful pages and 143 transport attempts, at most eight pages/30 transport attempts per site with the production robots/crawl policy. These captures completed before the large city job. Original HTML, URL/retrieval manifests and SHA-256 digests are retained locally in `data/release-acceptance/captures/`; `sample-source-text.json` and `sample-replay.json` support review. Replays made zero network requests. The historical-versus-current comparison spans different collection dates and is not a randomized extractor trial.

| Dimension in reproducible sample | Observed assessment |
| --- | --- |
| Legal entity and legal form | 12/12 supported by company publications; 11 GmbH, one OHG. No registry certification. |
| Business profile | 12/12 have company-site advisory context within the broad IT consulting profile; M&U is document-management advisory. |
| Geographic match | 12/12 have a company-published selected-city business location; Bristol is a training centre, IT-Nunweiler has separate Hamburg contact evidence. |
| Email | 11/11 historically populated company emails source-supported; one available email missed. Current capture extraction finds 12/12. |
| Telephone quality | Four historical records have truncated/invalid variants; eight have no identified phone defect. Current extraction repairs extensions; two source-conflict cases remain human-check items. |
| Management / representation | Nine historical records contain names; those names are source-supported, but three other companies and one joint shareholder were missed. Current captures recover them. |
| Invented identity/contact fields | No guessed email or owner claim found in the 12. Numeric name-prefix and heading-as-person errors were found in the separately targeted cases. |
| Overall population accuracy | Unknown. The sample is small; contact problems prevent a claim of fully correct records or all-cities accuracy. |


### Berlin: THE BRISTOL GROUP Deutschland GmbH

Sample hash `0ca0b84f1600a6b1bf4780fc2412bda5e521f92b380f15f857f877971b7cc3d7`; company ID `0211a010-7ad0-4339-a88a-1af7d1dc4874`. Legal notice identifies THE BRISTOL GROUP Deutschland GmbH in Langen, Ruth Townsend and Susanne Daum. The contact page separately publishes a Berlin training centre at Budapester Straße 39. IT security advisory services are explicit. This is a business location, not Berlin registered headquarters.

Inspected supporting pages: [company source 1](https://www.bristol.de/about/impressum/), [company source 2](https://www.bristol.de/kontakt/), [company source 3](https://www.bristol.de/leistungen/beratung/), [company source 4](https://www.bristol.de/leistungen/).

| Current capture field | Observed extraction |
| --- | --- |
| Legal name / form | THE BRISTOL GROUP Deutschland GmbH / GmbH |
| Published business address | Robert-Bosch-Straße 13, 63225 Langen |
| General email | info@bristol.de; sales@bristol.de |
| Company telephone | +49 (0) 61 03/20 55 300 |
| Management/explicit ownership roles | Ruth Townsend — Geschäftsführung; Susanne Daum — Geschäftsführung |
| Human verification | Registry state, deliverability and continued location existence unverified; phone variants require checking where noted. |


### Berlin: GOHA Systems GmbH

Sample hash `0e15f6eddb1013d5d52917777cee27959fdbd1d2a6a1c7ed046404cf676f20f8`; company ID `46de77fb-2847-4ec2-8ee6-2763b6fcf40e`. GOHA Systems GmbH, Kurfürstendamm 14, Berlin; Hakan Uluer is labelled representative. Software/IT advisory context is explicit. Representation is not an inferred director or owner title.

Inspected supporting pages: [company source 1](https://goha-systems.de/impressum), [company source 2](https://goha-systems.de/), [company source 3](https://goha-systems.de/kontakt).

| Current capture field | Observed extraction |
| --- | --- |
| Legal name / form | GOHA Systems GmbH / GmbH |
| Published business address | Kurfürstendamm 14, 10719 Berlin |
| General email | info@goha-systems.de |
| Company telephone | 030 2201 195 22 |
| Management/explicit ownership roles | Hakan Uluer — Vertreten durch |
| Human verification | Registry state, deliverability and continued location existence unverified; phone variants require checking where noted. |


### Berlin: solutionsense OHG

Sample hash `1098bde3d95ec37a18056290c55e00115b8352ecf815162e1bfdf7018199c8f5`; company ID `2d3bb96b-3a29-4b20-945c-8f39680a607a`. solutionsense OHG, Wundtstr. 10, Berlin. The legal notice explicitly names Sebastian Boelter and Jan Gabriel as representing shareholders. The historical extraction missed Sebastian and the ownership label. A visible number ending 16–00 differs from a published tel link ending 160: human phone confirmation remains required; neither variant was guessed.

Inspected supporting pages: [company source 1](https://www.solutionsense.de/impressum.html), [company source 2](https://www.solutionsense.de/).

| Current capture field | Observed extraction |
| --- | --- |
| Legal name / form | solutionsense OHG / OHG |
| Published business address | Wundtstr. 10, 14059 Berlin |
| General email | info@solutionsense.de |
| Company telephone | +493060980160; +49 (30) 60 980 16 – 00 |
| Management/explicit ownership roles | Sebastian Boelter — Vertreten durch Die vertretungsberechtigten Gesellschafter; Jan Gabriel — Vertreten durch Die vertretungsberechtigten Gesellschafter |
| Human verification | Registry state, deliverability and continued location existence unverified; phone variants require checking where noted. |


### Berlin: Leicht Digital GmbH

Sample hash `29dd7af17f26e13019bf96f66203cf88e4eb9d358ce0ba2b1a94034ddf6dcebd`; company ID `65060eca-6155-4a51-8a7a-e7145e0f01d1`. Leicht Digital GmbH, Innsbrucker Str. 37, Berlin. The site publishes Kevin Leicht and Maximilian Schröder under Geschäftsführung, get@leicht.digital and a telephone. The old extraction missed the role wording and plain nonstandard central email. Advisory services are described on the IT consulting page.

Inspected supporting pages: [company source 1](https://leicht.digital/impressum), [company source 2](https://leicht.digital/), [company source 3](https://leicht.digital/leistungen), [company source 4](https://leicht.digital/leistungen/it-beratung), [company source 5](https://leicht.digital/leistungen/alle), [company source 6](https://leicht.digital/leistungen/ki-tools).

| Current capture field | Observed extraction |
| --- | --- |
| Legal name / form | Leicht Digital GmbH / GmbH |
| Published business address | Innsbrucker Str. 37, 10825 Berlin |
| General email | get@leicht.digital |
| Company telephone | 030 2332 7087 |
| Management/explicit ownership roles | Kevin Leicht — Vertreten durch die Geschäftsführung; Maximilian Schröder — Vertreten durch die Geschäftsführung |
| Human verification | Registry state, deliverability and continued location existence unverified; phone variants require checking where noted. |


### Hamburg: Mittermeier & Ungelenk GmbH

Sample hash `06843a84b55ade97899970f7e7e1804c7d960337a1c976038715f10ed7f70fad`; company ID `d0ffbe29-b5db-479a-aa7c-493633d2c3bd`. Mittermeier & Ungelenk GmbH, Papenreye 21, Hamburg, Thorsten Delfs and Jörn Instinske. Company email is correct. The old +49 (0) 40 was a truncated prefix, not a usable full telephone. Document-management/software advisory is within this broad IT consulting profile; a narrower pure-consultancy buying list needs human screening.

Inspected supporting pages: [company source 1](https://m-u.de/impressum), [company source 2](https://m-u.de/).

| Current capture field | Observed extraction |
| --- | --- |
| Legal name / form | Mittermeier & Ungelenk GmbH / GmbH |
| Published business address | Papenreye 21, 22453 Hamburg |
| General email | info@m-u.de |
| Company telephone | +49 (0) 40 – 589 757 0 |
| Management/explicit ownership roles | Thorsten Delfs — Geschäftsführer; Jörn Instinske — Geschäftsführer |
| Human verification | Registry state, deliverability and continued location existence unverified; phone variants require checking where noted. |


### Hamburg: IT-Nunweiler GmbH

Sample hash `0b2011f8d9760a0432c522c3193185949037d33301fa1a2974cc5e98a579263c`; company ID `ddc0de21-f7f1-4698-adea-907b7ae4909e`. IT-Nunweiler GmbH is registered/published in Hannover; its separate Hamburg contact page publishes Hans-Henny-Jahnn-Weg 9, Hamburg and a local phone. Marcel Nunweiler is labelled representative. The city match is not inferred from a Hamburg SEO page alone.

Inspected supporting pages: [company source 1](https://it-nunweiler.de/impressum-hamburg/), [company source 2](https://it-nunweiler.de/it-dienstleister-hamburg/).

| Current capture field | Observed extraction |
| --- | --- |
| Legal name / form | IT-Nunweiler GmbH / GmbH |
| Published business address | Rendsburger Str. 18, 30659 Hannover |
| General email | info@it-nunweiler.de |
| Company telephone | 0511 51 51 69 14; 040 238 307 85 |
| Management/explicit ownership roles | Marcel Nunweiler — Vertreten durch |
| Human verification | Registry state, deliverability and continued location existence unverified; phone variants require checking where noted. |


### Hamburg: Inveos GmbH

Sample hash `14228bf9dcce43c264c10353476933e1c0faeb5ad35c206ebc389d301b9cfecc`; company ID `36e6d727-60c9-497b-a17c-729bdbd90646`. Inveos GmbH, Herbert-Weichmann-Straße 47, Hamburg. Michael Bosselmann, Bertrand Scheller and Torsten Ullrich are explicitly listed under Geschäftsführung. Repeated representation/management role claims refer to the same people. Software advisory for insurance/leasing is explicit.

Inspected supporting pages: [company source 1](https://inveos.com/impressum/), [company source 2](https://inveos.com/ueber-uns/).

| Current capture field | Observed extraction |
| --- | --- |
| Legal name / form | Inveos GmbH / GmbH |
| Published business address | Herbert-Weichmann-Straße 47, 22085 Hamburg |
| General email | info@inveos.com |
| Company telephone | +49 (0)40 88 13 09-0 |
| Management/explicit ownership roles | Bertrand Scheller — Vertreten durch; Torsten Ullrich — Vertreten durch; Michael Bosselmann — Geschäftsführung; Bertrand Scheller — Geschäftsführung; Torsten Ullrich — Geschäftsführung |
| Human verification | Registry state, deliverability and continued location existence unverified; phone variants require checking where noted. |


### Hamburg: siQnet Consulting GmbH

Sample hash `2a2372764f71c75bddb5048bd44d828684a4bf399a7103017a0c3eede3f841ca`; company ID `ac31a8d6-4520-4366-a573-74ef844c2515`. siQnet Consulting GmbH, Wendenstr. 279, Hamburg, Mario Schoof and Joachim Schneider. Published info@ mailbox is correct. A +490… tel target is malformed and a Unicode dash previously truncated a visible number; the new parser retains the full visible extension. Human phone confirmation remains required for contradictory/malformed source variants.

Inspected supporting pages: [company source 1](https://siqnet.de/impressum/), [company source 2](https://siqnet.de/ueber-uns/), [company source 3](https://siqnet.de/).

| Current capture field | Observed extraction |
| --- | --- |
| Legal name / form | siQnet Consulting GmbH / GmbH |
| Published business address | Wendenstr. 279, 20537 Hamburg |
| General email | info@siQnet.de |
| Company telephone | +490405897580; +49 (0) 40 58 97 58 – 0; +494058975838 |
| Management/explicit ownership roles | Mario Schoof — Geschäftsführer; Joachim Schneider — Geschäftsführer |
| Human verification | Registry state, deliverability and continued location existence unverified; phone variants require checking where noted. |


### Munich: CLB-IT GmbH

Sample hash `2b406b6a749c7fb2df247d1b65a04604cea0d1d21759190658c332962bc54db9`; company ID `73243ee9-a131-40d3-87d8-4acc8bd19dd4`. CLB-IT GmbH, Landsberger Str. 396, München; Lars Beitlich is explicitly the authorised managing director. The old extraction missed the extended role heading and truncated the phone extension. The services page describes IT consulting.

Inspected supporting pages: [company source 1](https://clb-it.de/impressum.htm), [company source 2](https://clb-it.de/leistungen.htm).

| Current capture field | Observed extraction |
| --- | --- |
| Legal name / form | CLB-IT GmbH / GmbH |
| Published business address | Landsberger Str. 396, 81241 München |
| General email | info@clb-it.de |
| Company telephone | (089) 51 61 64 – 0 |
| Management/explicit ownership roles | Lars Beitlich — Vertretungsberechtigter Geschäftsführer |
| Human verification | Registry state, deliverability and continued location existence unverified; phone variants require checking where noted. |


### Munich: Cloutomate GmbH

Sample hash `3e52389439c128eede92de6b60900511d0ee9092fa6d43b53abaf313bad59066`; company ID `3d3654e8-a4f0-47e1-b609-b3f253256acb`. Cloutomate GmbH, Zielstattstr. 13, München; Willi Eggeling and Jakob Niederbacher are labelled Managing Director. Published company email/telephone and cloud/IT consulting agree. Compliance/privacy mail is not counted as general usable contact.

Inspected supporting pages: [company source 1](https://cloutomate.de/en/imprint/), [company source 2](https://cloutomate.de/services/).

| Current capture field | Observed extraction |
| --- | --- |
| Legal name / form | Cloutomate GmbH / GmbH |
| Published business address | Zielstattstr. 13, 81379 München |
| General email | info@cloutomate.de |
| Company telephone | +49894132977-00 |
| Management/explicit ownership roles | Willi Eggeling — Managing Director; Jakob Niederbacher — Managing Director |
| Human verification | Registry state, deliverability and continued location existence unverified; phone variants require checking where noted. |


### Munich: softbox GmbH

Sample hash `434dec8d8970f628991808cb0161e70598c87e8a1e39ad82805cbd6272c87921`; company ID `9e049f76-c389-4080-8d85-471fbfa21fff`. softbox GmbH, Ottobrunner Str. 1, München. Thilo Weinzierl and Oliver Kaspar are published representatives; a split inline “v ertreten” heading caused the old omission. The current parser recovers the names while preserving the representation title. IT advisory services and company contacts are explicit.

Inspected supporting pages: [company source 1](https://softbox.de/impressum/), [company source 2](https://softbox.de/), [company source 3](https://softbox.de/it-consulting-2/), [company source 4](https://softbox.de/ueber-uns/), [company source 5](https://softbox.de/ueber-uns-2/).

| Current capture field | Observed extraction |
| --- | --- |
| Legal name / form | softbox GmbH / GmbH |
| Published business address | Ottobrunner Str. 1, 81737 München |
| General email | info@softbox.de |
| Company telephone | +49 (0) 89 4111 200 |
| Management/explicit ownership roles | Thilo Weinzierl — Vertreten durch; Oliver Kaspar — Vertreten durch |
| Human verification | Registry state, deliverability and continued location existence unverified; phone variants require checking where noted. |


### Munich: KCS9 IT&Consulting GmbH

Sample hash `7c0e9621f9c011bbe2f5b73c3bc89c0588f413f6dc657bedf9bc991f7a297a4d`; company ID `c504bbd8-c463-46a8-bda5-eb4d87aadbb6`. KCS9 IT&Consulting GmbH, Treffauerstraße 3, München; Alexander Sesselmann is representative. The company email, telephone and IT advisory services agree. No owner or personal email is inferred.

Inspected supporting pages: [company source 1](https://www.kcs9-it.de/impressum/), [company source 2](https://www.kcs9-it.de/), [company source 3](https://www.kcs9-it.de/kontakt/), [company source 4](https://www.kcs9-it.de/consulting/).

| Current capture field | Observed extraction |
| --- | --- |
| Legal name / form | KCS9 IT&Consulting GmbH / GmbH |
| Published business address | Treffauerstraße 3, 81373 München |
| General email | info@kcs9-it.de |
| Company telephone | +49 89 904225990 |
| Management/explicit ownership roles | Alexander Sesselmann — Vertreten durch |
| Human verification | Registry state, deliverability and continued location existence unverified; phone variants require checking where noted. |


### Separately targeted findings

- Layer-X: “Rechtliche Angaben” was a heading, not a person. It is rejected in fresh extraction and requalification of retained facts. The two actual published managers remain.

- sbt solutions: a CMS ISO timestamp produced “00 sbt solutions GmbH”. Full timestamp separation now extracts the actual sbt solutions GmbH; Paul Liese is recovered from the published extended role heading. No expected name was injected.

- SustainIT: explicit shareholder labels support two owner names. A founder label elsewhere does not establish ownership or an email. The single-block published address is now extracted.

- Eraneos: distinct legal entities remain separate; company legal scopes prevent borrowing another subsidiary’s contacts. A longer bounded manager-list scan recovers additional explicitly published names. Unicode-dash phone extensions remain intact. Published director emails were checked against the same person’s contact card.

Remaining manual items include conflicting visible/tel phone values, source freshness, narrower buying-list relevance and current legal/ownership status. The sample checks an Impressum and company pages; it does not establish independently verified Handelsregister status.

## Controlled full-run acceptance

Collection run `dbb381e5-c80b-4008-a0ec-fc3a2df999e4`, **completed_with_warnings**, started 2026-11-01T21:30:04.147883+00:00, finished 2026-11-01T22:00:13.908433+00:00 (stored UTC timestamps). Berlin municipality, Both sources, existing IT consulting profile, all seven supported legal forms, target/max processed 500, website attempts capped at 200, six pages/site, normal cache (`refresh=false`). There was one large research job, no parallel city job.

The larger run exposed percent-encoded telephone URIs retained as literal text and a court clause ending in ‘unter’. Qualification `2026-11-01.4` decodes and trims only published URI notation backed by retained URL evidence, deduplicates the resulting phone, withholds malformed/incomplete values and stops the court at the published clause boundary. A separate production revalidation `16df207a-5350-424e-a4d3-2dfc2ed53896` processed the **same frozen candidate cohort** with **zero fresh website/discovery requests**, preserving original source dates. Collection snapshots remain immutable and linked to the correction. An intermediate zero-request correction was retained under `data/release-acceptance/before-uri-whitespace/`; the final pass also handles a leading encoded space found during workbook inspection. This is evidence correction after collection, not a second live discovery experiment or manually inserted company/contact data. Final outcome/contact and Excel counts below refer to the correction; network/time/resources refer to the single collection run.

| Metric | Actual |
| --- | --- |
| Raw Overture candidates | 389 |
| Raw OSM candidates | 213 |
| Raw combined / deduplicated | 602 / 596 |
| Processed candidates / remaining candidate-cap deferrals | 500 / 96 |
| Discovery candidates without usable websites | 137 |
| Website attempts / attempts returning pages | 200 / 171 |
| Fresh successful pages / company transport attempts | 589 / 1132 |
| Original collection qualified / review / excluded snapshots | 57 / 441 / 0 |
| Final corrected qualified / review / excluded snapshots | 57 / 441 / 0 |
| Qualified with usable contact | 51 |
| Qualified snapshots / processed candidate percent | 11.4 |
| Qualified snapshots / website-attempt percent (different denominators) | 28.5 |
| Elapsed processing seconds | 1809.9 |
| Sampled peak child / parent RSS MiB | 349.7 / 224.9 |
| Sampled child CPU seconds | 248.56 |
| Overture discovery seconds / bytes / range requests | 38.82 / 36988597 / 118 |
| OSM regional query seconds / network requests | 20.22 / 0 |
| Collection cache-reused result snapshots | 1 |
| Correction elapsed seconds / fresh requests | 14.23 / 0 |


Per-qualified-snapshot availability and missing-field rates from the actual full run:

500 processed candidate groups yield **498 unique company snapshots**: two post-crawl merges are supported by the same published legal identity, rather than by a shared website alone. The two itacs GmbH places publish Charlottenburg (Berlin), HRB 76296 B ([legal notice](https://www.itacs.de/impressum/)); Nox-edv/Klar NoX publish nox-edv GmbH, Charlottenburg HRB 121180 B ([legal notice](https://nox-edv.de/impressum.html)). Both resulting company snapshots remain review cases. The 57 qualified plus 441 review snapshots therefore reconcile with 500 processed candidates.

The final semantic check removed `bewerbung@digital73.de` from a named representative: a recruiting mailbox is not a person-specific management email. Its original publication is retained as a restricted business contact, with no replacement email invented. The 51 usable-contact companies are unchanged; final management/director-specific email counts in this Berlin cohort are both zero. Intermediate zero-request outputs before this correction are retained under `data/release-acceptance/before-role-mailbox/`, and older correction runs link to the final results.

| Field | Companies | Available percent | Missing percent |
| --- | --- | --- | --- |
| general_email | 49 | 86.0 | 14.0 |
| telephone | 48 | 84.2 | 15.8 |
| management_names | 39 | 68.4 | 31.6 |
| management_email | 0 | 0.0 | 100.0 |
| director_names | 18 | 31.6 | 68.4 |
| director_email | 0 | 0.0 | 100.0 |
| person_business_email | 0 | 0.0 | 100.0 |
| explicit_owners | 2 | 3.5 | 96.5 |
| owner_business_email | 0 | 0.0 | 100.0 |
| verified_service_categories | 57 | 100.0 | 0.0 |
| usable_contact | 51 | 89.5 | 10.5 |
| legal_name | 57 | 100.0 | 0.0 |
| legal_form | 57 | 100.0 | 0.0 |
| legal_notice | 57 | 100.0 | 0.0 |
| registered_address | 48 | 84.2 | 15.8 |
| geographic_evidence | 57 | 100.0 | 0.0 |
| service_areas | 3 | 5.3 | 94.7 |


Review assessment coverage (not-assessed statuses are not failed company validations):

| Status | Review snapshots |
| --- | --- |
| assessed | 113 |
| not_assessed_budget | 242 |
| access_failed | 29 |
| not_assessed_no_website | 56 |
| not_assessed_rejected_url | 1 |


| Review category (overlapping) | Snapshots |
| --- | --- |
| conflicting_or_uncertain_identity | 34 |
| no_legal_notice | 28 |
| unknown_legal_form | 88 |
| insufficient_profile | 78 |
| not_attempted_budget | 242 |
| blocked_or_inaccessible | 29 |
| no_website | 56 |
| rejected_url | 1 |


| Retained full-run crawl error (can coexist with returned pages) | Occurrences |
| --- | --- |
| [Errno -2] Name or service not known | 11 |
| Cross-site robots redirect refused. | 6 |
| [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: certificate has expired (_ssl.c:1010) | 2 |
| [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: unable to get local issuer certificate (_ssl.c:1010) | 2 |
| HTTP 404: https://rightpeoplegroup.com/impressum | 1 |
| HTTP 404: https://cloudsecurityalliance.org/impressum | 1 |
| HTTP 500: https://parsa-plm.de/impressum | 1 |
| HTTP 404: https://www.devitech.de/impressum | 1 |
| HTTP 404: https://www.hasocon.de/impressum | 1 |
| HTTP 404: https://software.productions/impressum | 1 |
| HTTP 404: https://www.occami.de/impressum | 1 |
| HTTP 404: https://befo.de/kontakt.html | 1 |
| HTTP 404: https://www.liwa.de/impressum | 1 |
| HTTP 404: https://partnercare.de/impressum | 1 |
| HTTP 404: https://zentso.com/impressum | 1 |
| Path disallowed by robots.txt. | 1 |
| HTTP 404: https://www.aspeo.de/impressum | 1 |
| HTTP 404: https://bits.berlin/impressum | 1 |
| HTTP 404: http://stefanimation.com/impressum | 1 |
| HTTP 404: http://beifischer.de/impressum | 1 |
| HTTP 404: http://www.graf-systemberatung.de/impressum | 1 |
| HTTP 404: https://harzdata.de/impressum | 1 |
| HTTP 404: http://vionai.com/impressum | 1 |
| HTTP 404: https://www.bechtle.com/ueber-bechtle/unternehmen/standorte/%7B%7BrenderedUrl%7D%7D | 1 |
| HTTP 404: http://friedrich-tontsch.de/impressum | 1 |
| HTTP 404: http://www.berlinhbf.de/impressum | 1 |
| HTTP 404: http://www.gtberlin.de/impressum | 1 |
| HTTP 404: https://st20.de/impressum | 1 |
| Robots unavailable (522); crawling withheld. | 1 |
| HTTP 404: https://sesolution.online/impressum | 1 |
| HTTP 404: http://go.eaberlin.eu/impressum | 1 |
| HTTP 404: http://www.tbk.berlin/impressum | 1 |
| The read operation timed out | 1 |
| timed out | 1 |
| HTTP 404: http://weidmannedv.de/impressum | 1 |
| Robots unavailable (403); crawling withheld. | 1 |
| HTTP 404: http://www.edvberatung-berlin.de/impressum | 1 |
| Robots unavailable (500); crawling withheld. | 1 |
| HTTP 404: http://www.m-dv.de/impressum | 1 |
| Robots URL returned an HTML/login page; crawling withheld. | 1 |
| HTTP 500: https://leanpower.de/ | 1 |
| Robots unavailable (406); crawling withheld. | 1 |


No server ceiling was raised: one research advisory lock/worker, one crawler connection, initial 1.5-second delay plus autothrottle and robots crawl delays, 20-second request timeout, 160-second company deadline, 300-second/256-MiB discovery limits, 7,200-second run deadline and 10,000 company transport requests. At six pages the crawler additionally caps a site at 24 transports; 200 sites therefore cannot consume more than 4,800 company transports. Robot failures remain fail-closed. The worker container retains its 2-GiB ceiling. Resource sampling is per child/parent, not continuous host-wide profiling; elapsed time excludes queue delay and most export work.

The new Berlin sample differs from the earlier 200/80 cohort: the larger Overture query produced a different candidate pool, 219 historical cache-priority clues were present, and the attempt ceiling increased. Updated extraction versions intentionally prevent stale parser facts from being reused. These are observational yields, not a causal priority/city comparison. Pinned regional OSM data and Overture provenance are retained. No city or German-company completeness claim is made.

## Excel acceptance

The authenticated full download returned HTTP 200 (484633 bytes). `scripts/verify-release-excel.py` checked the actual workbook: 57 Companies rows exactly match all qualified snapshots, 441 review rows remain separate, 855 company-field equalities passed, eight worksheets, ZIP CRC valid and zero formula cells.

Legal names/forms, explicitly labelled managers/owners, company email/telephone, published named contacts, activities, explicit service areas, legal-notice/source URLs, collection dates and published verification status are included. Unknown address, role, email and service-area fields are blank rather than `[]`, `null`, a guessed value or a generated address. Sources retain URL/time/method/context. The Companies sheet never includes review/excluded rows even when Needs review is enabled. Quality metrics use the same qualified-only helper as the API. Formula-like scraped values remain literal strings.

This verifies fidelity to frozen source-derived fields. It cannot certify the accuracy of every source statement. Historical workbooks may contain the previously documented extraction defects; no old snapshot was silently rewritten. Current manual registry checks remain an optional separate audit rather than being copied into a frozen result as automatic verification.

## Optional business benchmark

No authorised external benchmark export was supplied. Actual company overlap, paid-crawler unique yield, duplicate accuracy and relative business relevance therefore remain **pending**. [The optional offline utility](BENCHMARK.md) accepts CSV/XLSX, uses conservative legal/name/domain/address matching, reports unresolved links and row/group contact completeness, validates bounded non-executing input and accepts optional human labels. It never matches distinct companies by a shared domain alone. Synthetic tests verify mechanics, not comparative business performance.

## Security, reliability and remaining limits

Authentication, strict same-site/HTTP-only sessions, CSRF/origin rejection, protected exports, suppression and snapshot isolation, public-address/DNS-rebinding checks, fail-closed robots, process budgets, cancellation/resume and literal XLSX fields remain covered by backend/browser tests. The default web port binds to loopback; API/PostgreSQL/Valkey are not published. Accounts share an internal workspace; per-customer tenancy is not claimed. HTTP loopback sessions are not a substitute for TLS/network controls on another host. No penetration test or backup-restore drill was performed during this acceptance.

`pnpm audit --prod --json` exited 1: one low and five moderate dependency instances, zero high/critical; 606 dependency entries. The three advisory families are [deepmerge prototype poisoning](https://github.com/TehShrike/deepmerge/issues/273), [minimatch pattern amplification](https://github.com/isaacs/minimatch/security/advisories/GHSA-g3hv-75wg-m249) and [glob cancellation bypass](https://github.com/isaacs/node-glob/security/advisories/GHSA-3g3m-2fjr-6pw4). Paths are through Nuxt/Nitro build tools. The final `.output/server/package.json` does not list these packages, and inspection found none of the three relevant code signatures in shipped `.mjs` files. This is evidence of build-tool scope, not proof that no bundled vulnerability exists. No untrusted glob/configuration inputs are accepted by CompanyScout. Deepmerge has no registry-listed patch; fixing the glob/minimatch findings needs a separately verified upstream/major dependency update. Findings were not suppressed or reclassified as a passing audit. Raw audit and runtime-inspection logs are retained. Controlled loopback use is accepted with this known build-environment limitation; broader deployment needs its own security review.

The source audit found errors despite qualification acceptance. Conservative attribution can also defer legitimate trading-name/group relationships. Contacts may be missing, stale or malformed on the original website; availability is not deliverability. Owner/director emails are rare and must not be inferred. The 12-company stratified sample and five targeted checks do not estimate all German-company accuracy, recall or market coverage. OSM/Overture mapped offices may be outdated and their data can share upstream origins. A narrower sales buying list needs explicit business relevance review. No benchmark advantage, comprehensive coverage or registry correctness is claimed.

Audit JSON/HTML/CSV/XLSX artifacts contain public business contacts and are retained only in ignored local `data/`; they are not automatically served by the web application. Restrict host/backup access and apply the organisation’s retention policy. Existing suppression covers production snapshots/exports; separately downloaded audit or Excel copies require local retention handling.

## Exact validations executed

| Command | Actual result |
| --- | --- |
| ./scripts/validate-backend.ps1 | 110 passed, one upstream Starlette/httpx deprecation warning; fresh isolated PostgreSQL/Valkey project. Final log: data/release-backend-final.log. |
| docker compose run --rm --no-deps -v <repo>/services/backend/app:/app/app:ro -v <repo>/services/backend/tests:/app/tests:ro api python -m pytest -q -p no:cacheprovider tests/test_release_acceptance.py | 21 passed; classification matrix, no-attempt presentation, extraction regressions, contact semantics, recruiting-mailbox attribution, URI normalisation/suppression, benchmark and Excel acceptance. data/release-excel-benchmark-tests.log. |
| cd apps/web; corepack pnpm typecheck | Passed; data/release-typecheck.log. |
| cd apps/web; corepack pnpm build | Passed, 19.0 seconds; data/release-web-build.log. |
| ./scripts/validate-browser.ps1 -Port 3101 | 2 Playwright flows passed in 18.1 seconds on the final repeat; authenticated research, source filters, ten-result workflow, evidence/manual audit, XLSX download, contact/completeness/provenance and not-assessed missing-site presentation. data/release-browser-final.log. Fixture stack stopped afterward. |
| docker compose exec -T api python -m pip check | Passed: no broken requirements. Dependency consistency only, not a vulnerability audit. |
| cd apps/web; corepack pnpm audit --prod --json | Nonzero exit, known six dependency-instance findings described above; data/release-dependency-audit.json. |
| python scripts/audit-release-records.py | Read-only 529-record audit and frozen 12-company sample; successful. |
| docker compose run --rm --no-deps -v <repo>/data/release-acceptance:/reports -v <repo>/scripts:/work:ro api python /work/capture-release-sample.py | 16 actual bounded captures, 82 returned pages, 143 transport attempts; successful. |
| docker compose run --rm --no-deps -v <repo>/services/backend/app:/app/app:ro -v <repo>/data/release-acceptance:/reports -v <repo>/scripts:/work:ro api python /work/replay-release-sample.py | 17 source-evidence extractions through the real current production parser/qualification; all completed. No manual facts injected, no replay network calls. |
| ./scripts/validate-release.ps1 | One real full run completed_with_warnings; checkpoint at data/release-acceptance/full-run-id.json. Use -Resume to inspect/download, not duplicate crawling. |
| ./scripts/validate-release.ps1 -Revalidate | Frozen-evidence correction completed; zero fresh requests, original collection dates preserved. -Revalidate -Resume reopens the correction without new crawling. |
| python scripts/verify-release-excel.py | Passed: 855 frozen-field checks, qualified-only Companies, blank unknowns, source references, metrics equality, CRC and formulas. |
| python services/backend/app/benchmark.py --companyscout data/quality-scale-validation/berlin-corrected.xlsx --output data/release-acceptance/benchmark-pending.json | Succeeded with pending_no_benchmark_supplied; no paid-platform comparison claimed. |
| git diff --check | Passed. |


## Changes implemented

- Separate assessment coverage from evidence outcomes; budget/missing/rejected candidates no longer show fictitious failed-evidence reasons, including current presentation of legacy snapshots.

- Preserve Unicode-dash phone extensions and decode evidence-backed published telephone URIs; retain literal notation in source evidence, preserve suppression across format changes and allow suppression of known historical contacts. Recognise explicit joint shareholders, split representation headings and extended management wording; stop names at known legal headings; separate complete CMS timestamps from legal names; parse published single-block addresses and plain labelled central mailboxes.

- Add explicit director/director-email and owner-email metrics without inferring titles, ownership or email patterns. Keep preview at ten and existing extraction provenance, authentication and Excel workflows.

- Export blank unknowns, explicit contact/role/legal-notice/status fields and assessment categories; distinguish manager/owner arrays, retain original skip decisions during evidence replays, and regenerate old workbook formats through the authenticated export endpoint. Recruiting mailboxes are not published person-specific contacts. Rejected discovery URLs stay distinct from absent sites.

- Provide a bounded checkpointed one-city validator, offline optional comparison utility, field/source workbook verifier and reproducible read-only audit/report scripts. No new provider or public service was introduced.
