# CompanyScout free discovery coverage validation

Observed locally on **2026-10-30, Europe/Berlin**. These are bounded development measurements, not a census, registry verification or a claim of complete German company coverage. No paid service, search-engine scraping, external AI or automated Handelsregister access was introduced.

**Result:** Overture 5 qualified; OpenStreetMap 4 qualified; combined 8 qualified, each with a maximum of 20 website attempts. Accessible additional candidates and qualified yield are reported separately below.

## Controlled comparison and denominators

All three runs use the same imported BKG Berlin municipality (`municipality:110000000000`), saved IT consulting profile, seven allowed legal forms, target 50, processing ceiling 50, website-attempt ceiling 20 and six successful pages per website. Refresh is enabled: no collected-company facts were reused. Each site remains limited to 24 transport attempts, one request at a time, public-IP transport, same-site redirects and fail-closed robots enforcement. Each three-mode comparison permits at most 60 website attempts and 360 successful pages across three sequential runs. No extraction thresholds were weakened.

| Mode | Run ID | Raw candidates | Unique company hypotheses | Unique websites (domains) | Selected for processing | Deferred | Websites attempted | Attempts returning pages | Unique domains fetched | Qualified | Review | Excluded |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| overture | 984b39ba-b6bc-456a-9af5-5bf25f54251e | 50 | 50 | 35 | 50 | 0 | 20 | 19 | 19 | 5 | 39 | 6 |
| osm | 35d0473f-b20f-44b4-8d6d-c09eeb89868e | 213 | 212 | 176 | 50 | 162 | 20 | 16 | 16 | 4 | 46 | 0 |
| both | 2f57d490-b82b-4e35-93fa-bfe2eb416c8a | 263 | 261 | 210 | 50 | 211 | 20 | 19 | 19 | 8 | 42 | 0 |

“Unique company hypotheses” means conservative pre-crawl groups, including unverified records. Qualified results have company-site legal-identity evidence; review records are not verified legal companies. Classification counts describe processed snapshots only. A website means a canonical hostname with `www.` removed, not a legal entity; shared-hostname companies stay separate unless independent identity evidence agrees. A syntactically usable URL is not proof that a site is reachable.

Overture stops at its 50-record discovery ceiling in overlapping regional Parquet row groups; it does not scan all Berlin matches. OSM must scan its entire local regional file to filter it, and retains a separate bounded audit pool (up to 1,000 matching source records) before the 50-record processing ceiling. Thus the pool-size comparison reflects different source mechanics, not a claim that Overture has only 50 companies in Berlin. Missing-site and deferred records remain visible in the authenticated candidate audit and XLSX Discovery candidates sheet.

## Incremental OSM coverage and conservative overlap

The OSM pool contains 213 mapped records with 181 usable URLs and 176 canonical domains. 1 domain overlaps the bounded Overture pool. Conservative merging identifies 1 cross-source company group(s). It retains **211 additional OSM candidate groups, 179 with usable URLs**, and 175 additional domains. This is incremental coverage against this Overture sample only; absence from the full Overture release was not established.

| Merged name | Contributing source IDs | Independent corroboration |
| --- | --- | --- |
| Pit Services | 3d909e12-f76d-4236-921a-0a8bb9dcf400, osm:node:5191728943 | Exact normalised name plus canonical domain and matching address or mapped distance ≤100 m |

OSM-only yielded 4 qualified legal-company identities absent from the Overture-only qualified output. Combined yielded 3 such identities. These are output comparisons, not proof those companies are absent from Overture’s full dataset. Combining sources under the same website budget can displace candidates; it does not guarantee a larger qualified count.

### Larger discovery-only overlap check

To test whether the increment was merely an artefact of Overture’s 50-record cutoff, a separate discovery-only query used the same pinned release, Berlin polygon and profile with a 1,000-record source ceiling. No company websites were requested. The ceiling was not reached. This examines the adapter’s regional category matches, not all German companies or every potentially relevant Overture category.

| Regional measurement | Observed |
| --- | --- |
| release | 2026-10-21.0 |
| source_ceiling | 1000 |
| overture_candidates | 389 |
| overture_unique_domains | 280 |
| osm_candidates | 213 |
| osm_unique_domains | 176 |
| overlapping_domains | 9 |
| additional_osm_domains | 167 |
| cross_source_groups | 5 |
| osm_only_groups | 207 |
| osm_only_usable_groups | 175 |
| osm_groups_with_usable_unseen_domains | 171 |

OSM therefore adds **167 usable canonical website domains absent even from the larger 389-candidate Overture regional query**. There are 171 OSM candidate groups with usable URLs and no known website-domain overlap in that query. Names/locations remain provisional until qualification; neither a new domain nor an unmerged brand proves a distinct legal entity. Shared-domain records that fail independent identity checks are retained separately, rather than counted as domain increments.

Larger Overture query resource measurements:

```json
{
  "bytes_downloaded": 36988597,
  "range_requests": 118,
  "stac_assets": 1,
  "row_groups": 29,
  "seconds": 30.25,
  "cache_hit": false,
  "selection": "Bounded regional row groups; websites then source confidence then stable ID. Not a city census.",
  "candidate_limit_reached": false
}
```

## Pinned source data and resource measurements

### overture

Run status: `completed_with_warnings`. Started 2026-10-29T23:32:20.814173+00:00; finished 2026-10-29T23:34:42.290492+00:00. Actual transport attempts 113; successful pages 50.

```json
{
  "overture": {
    "bytes_downloaded": 8050166,
    "range_requests": 22,
    "stac_assets": 1,
    "row_groups": 5,
    "seconds": 7.35,
    "cache_hit": false,
    "selection": "Bounded regional row groups; websites then source confidence then stable ID. Not a city census.",
    "candidate_limit_reached": true
  }
}
```

### osm

Run status: `completed_with_warnings`. Started 2026-10-29T23:34:44.340107+00:00; finished 2026-10-29T23:38:51.566400+00:00. Actual transport attempts 100; successful pages 65.

```json
{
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
    "seconds": 99.61,
    "network_requests": 0,
    "cache_hit": false,
    "adapter": "geofabrik-pbf-2",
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

### both

Run status: `completed_with_warnings`. Started 2026-10-29T23:38:52.827906+00:00; finished 2026-10-29T23:41:22.273408+00:00. Actual transport attempts 118; successful pages 62.

```json
{
  "overture": {
    "bytes_downloaded": 8050166,
    "range_requests": 22,
    "stac_assets": 1,
    "row_groups": 5,
    "seconds": 7.35,
    "cache_hit": true,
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
    "seconds": 99.61,
    "network_requests": 0,
    "cache_hit": true,
    "adapter": "geofabrik-pbf-2",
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

Geofabrik import is a separate administrator operation. The Berlin PBF was downloaded once from its public official host; subsequent research uses the local pinned file and records its SHA-256, source data timestamp and object versions. The download was 99,884,745 bytes (below the 256 MiB cap). “Latest” redirected on the same approved HTTPS host to the dated extract. There were no Overpass/Nominatim requests. Overture cache metrics report the original extract-creation transfer when `cache_hit` is true; they are not newly transferred bytes.

An initial three-mode comparison was followed by a source-evidence audit, two metadata fixes and a final repeat with the same limits. Initial reports remain in `data/coverage-validation/before-field-fixes/`. A separate three-site CSV field-control run supplied only names and URLs. Across all six discovery runs plus that control, actual website attempts were 123, transport attempts 689, and successful pages 372. The final comparison table above uses the corrected extractor only; its per-mode processing and crawl caps did not increase.

## Previous 30 unattempted candidates and seven failed attempts

Historical run `a851af04-56cd-4ba9-b3cf-df434d9f3d41` is unchanged. Classification is derived from each retained raw record and crawl manifest, not inferred from its final review label. The mutually exclusive primary causes are **15 missing websites, 13 website-attempt limit, two source-closed listings with websites**. Four of the missing-site records also report permanent closure. There were zero URL rejections, dedup skips, geography/profile-filter skips or other causes among these 30. Seven actual attempts failed: one DNS error and six robots redirect loops.

| Candidate | Overture ID | Website | Primary cause | Exact saved detail | Old transport attempts | New Overture observation |
| --- | --- | --- | --- | --- | --- | --- |
| Berlix Gmbh - Ingenieurbüro | 01760e78-d41b-428c-b6b4-886e42297929 | No URL | Missing website | Source supplied no URL. | 0 | 0 pages; needs_review |
| Projekt.it - Günter Harke | 078ab803-36c0-49ed-83e4-c8a0e08fee56 | No URL | Missing website | Source supplied no URL. | 0 | 0 pages; needs_review |
| Edv-dienstleistungen Frank Hirtz | 0cc639f4-74ac-4201-8aba-8d63549fa2c7 | No URL | Missing website | Source supplied no URL. | 0 | 0 pages; needs_review |
| Lingo It | 0f86171f-9354-42e2-a4b0-afca9a427269 | https://www.lingo-it.de/ | Attempt failed | [Errno -2] Name or service not known | 1 | 0 pages; needs_review |
| Aspeo Gmbh | 168ede9f-6830-49c6-8456-b68f2fe0f7fc | https://www.aspeo.de/ | Attempt failed | Robots redirect limit. | 4 | 1 pages; needs_review |
| Hybridsoft Gmbh L Finkcompliance.com | 1aadab28-a2b9-4db2-82f8-f33c990c585c | https://finkcompliance.com/ | Filtering: source closed | Overture permanently_closed; website withheld. | 0 | 0 pages; excluded |
| Bnc Network Consult Gmbh | 1db04139-84b2-49a1-98b6-e9dad4317811 | https://www.bnc.info/ | Attempt failed | Robots redirect limit. | 4 | 3 pages; qualified |
| Krönert Consulting | 1fed9a8a-e9df-4048-853a-608c08e11cc9 | No URL | Missing website | Source supplied no URL. Also source-closed. | 0 | 0 pages; excluded |
| Roland Kuesters | 25be3e8a-ae31-431c-992a-b06c5755b579 | No URL | Missing website | Source supplied no URL. | 0 | 0 pages; needs_review |
| It-service Now | 28c057e7-da7a-44c6-972f-9f4233d4c768 | https://www.it-service-now.de/ | Attempt failed | Robots redirect limit. | 4 | 2 pages; needs_review |
| Andreas Küst – It Systemberatung | 2a11d5a3-a679-48f5-8dc5-ed0d2d0420ef | http://kuest-it.de/ | Attempt failed | Robots redirect limit. | 7 | 3 pages; needs_review |
| Canary-it | 2f6d751e-a1e3-4725-afb7-5d1dc05003ab | No URL | Missing website | Source supplied no URL. | 0 | 0 pages; needs_review |
| Thomas Feierabend | 421a449e-62a9-42da-b4e8-34e331967967 | No URL | Missing website | Source supplied no URL. | 0 | 0 pages; needs_review |
| Sysping Network Gmbh | 54219169-f109-48ac-bc22-dd73d65c913c | No URL | Missing website | Source supplied no URL. Also source-closed. | 0 | 0 pages; excluded |
| Secotrust It Gmbh & Co. Kg | 6a0ddbdd-4406-4e10-ab0e-78288b603672 | http://www.secotrust.de/ | Attempt failed | Robots redirect limit. | 6 | 2 pages; needs_review |
| Bitlane | 6d362a42-9223-42fa-a8a9-8252292417b3 | https://bitlane.net/ | Attempt failed | Robots redirect limit. | 4 | 3 pages; needs_review |
| It-center.berlin | 83b8b509-6ed8-4e3c-95ff-c0bc8e31001a | http://it-center.berlin/ | Filtering: source closed | Overture permanently_closed; website withheld. | 0 | 0 pages; excluded |
| Motivo1 Ug (haftungsbeschränkt) | 96f723d6-2c9d-4041-b446-aa18a3aec206 | No URL | Missing website | Source supplied no URL. Also source-closed. | 0 | 0 pages; excluded |
| Jim Schaedla | 996f6a94-36b2-45a1-b26a-7fb3768934a6 | http://schaedla.net/ | Run budget | 20-website attempt ceiling reached. | 0 | 0 pages; needs_review |
| Ingenieurbüro Blaschke - Comos Customizing | 9ab5523c-47a2-4b6e-adfb-e0bd14f5c822 | http://www.cae-edv.de/ | Run budget | 20-website attempt ceiling reached. | 0 | 0 pages; needs_review |
| Dipl. Kfm. Frank Dietrich Datentechnik | 9fecc8e0-5b3e-463c-9d8b-3a9102d3f9da | http://www.dd-tech.de/ | Run budget | 20-website attempt ceiling reached. | 0 | 0 pages; needs_review |
| Biermann + Siems Gbr (neu) | a704157a-4b21-44a0-9471-ecd8d91cc283 | No URL | Missing website | Source supplied no URL. Also source-closed. | 0 | 0 pages; excluded |
| Fstream | abfb16a0-86a2-43db-89dd-c9f684b612b2 | https://www.fstream.io/ | Run budget | 20-website attempt ceiling reached. | 0 | 0 pages; needs_review |
| Selgri | c677bf86-9158-410e-a377-93bc766c2b61 | No URL | Missing website | Source supplied no URL. | 0 | 0 pages; needs_review |
| Hanse Development Gmbh | c948c218-2bc1-4e14-acf6-ecb2b47413d5 | No URL | Missing website | Source supplied no URL. | 0 | 0 pages; needs_review |
| Öbuv Edv/it Sachverständiger Norbert Vogel | c964507c-5869-4a43-95df-4a2d348654aa | http://www.sv-norbert-vogel.de/ | Run budget | 20-website attempt ceiling reached. | 0 | 0 pages; needs_review |
| Planetary Systems It Gmbh | c98ca3e3-7aef-4433-9f6f-fadb302774ed | https://www.planetary-systems.de/ | Run budget | 20-website attempt ceiling reached. | 0 | 0 pages; needs_review |
| Open-eye | c99a0d42-c33e-490c-a664-eb15f9b1eee3 | http://elmar-eigner.de/ | Run budget | 20-website attempt ceiling reached. | 0 | 0 pages; needs_review |
| Schmidt Edv-beratung | cce4c28b-9877-4554-ace6-54b233f59db6 | https://schmidt-edv-beratung.de/ | Run budget | 20-website attempt ceiling reached. | 0 | 0 pages; needs_review |
| Dwf Datenverarbeitung Wirtschaft Finanzdienstleistungen Gmbh | d0ecc96a-dc0f-48da-922a-779f89e3c5e6 | http://www.dwf-berlin.de/ | Run budget | 20-website attempt ceiling reached. | 0 | 0 pages; needs_review |
| Lahr Edv-systeme | d62b7c09-0818-4bb7-b1cb-78e2ee5e97aa | http://www.lahr-edv.de/ | Run budget | 20-website attempt ceiling reached. | 0 | 0 pages; needs_review |
| Dsvb Gmbh | dcbe38b1-6109-45b6-b050-1f37c47a6b7d | No URL | Missing website | Source supplied no URL. | 0 | 0 pages; needs_review |
| 3t-it-service | de54557d-81a3-4476-87c7-7edf4cf64c65 | No URL | Missing website | Source supplied no URL. | 0 | 0 pages; needs_review |
| It4u Berlin | e665e423-f9cc-48be-95a7-15119dbf888b | http://it4u-berlin.com/ | Run budget | 20-website attempt ceiling reached. | 0 | 0 pages; needs_review |
| Wedoit Opensource | ee2076c8-7720-4014-8943-4ef2a695fb4f | https://wedoit-opensource.com/ | Run budget | 20-website attempt ceiling reached. | 0 | 0 pages; needs_review |
| Phlux Gmbh | fd4dc2df-9c50-4b19-888e-0b1d1733f918 | http://www.phlux.de/ | Run budget | 20-website attempt ceiling reached. | 0 | 0 pages; needs_review |
| Myitsolutions Gmbh | fe8b5549-1515-4d08-8f81-30f1988cb441 | No URL | Missing website | Source supplied no URL. | 0 | 0 pages; needs_review |

The same 20 source IDs were attempted before and after the transport fix. All six former robots-loop sites now return company pages; Lingo IT still fails DNS. The previous TLS transport inherited HTTPConnection’s port-80 default and automatically emitted `Host: hostname:443`; some canonical-host servers repeatedly redirected to the identical URL. Explicitly retaining the original canonical hostname in Host fixes this while preserving checked-IP binding, TLS SNI/certificate checks and all robots restrictions. BNC now qualifies. Aspeo returns a homepage but its bounded `/impressum` attempt is 404; access alone does not establish legal identity.

## Current processing decisions and exact classification reasons

### overture

| Candidate processing decision | Count |
| --- | --- |
| missing_website | 15 |
| source_closed | 2 |
| website_attempt_failed | 1 |
| website_fetched | 19 |
| website_limit | 13 |

| Exact reason on processed company snapshots | Count |
| --- | --- |
| Allowed legal form not explicitly established from company legal identity. | 33 |
| Candidate-to-website identity is insufficiently corroborated. | 27 |
| Conflicting company identity evidence requires review. | 1 |
| Discovery reports permanently closed; this is not registry status. | 6 |
| No Impressum/legal notice fetched within the crawl limits. | 29 |
| No selected business-profile evidence found on the visited company pages: IT consulting. | 34 |
| No website URL supplied by the discovery source. | 11 |
| Website not attempted: configured website-attempt limit reached. | 13 |
| Website unavailable: [Errno -2] Name or service not known | 1 |

| Attempted candidate without pages | Website | Actual saved errors |
| --- | --- | --- |
| Lingo It | https://www.lingo-it.de/ | [Errno -2] Name or service not known |

| Partial crawl | Website | Actual saved errors |
| --- | --- | --- |
| Hasocon Dipl.-inform. Stefan Rughöft | http://www.hasocon.de/ | HTTP 404: https://www.hasocon.de/impressum |
| Befo-berlin Forum E. K. | http://www.befo.de/ | HTTP 404: https://befo.de/kontakt.html |
| Aspeo Gmbh | https://www.aspeo.de/ | HTTP 404: https://www.aspeo.de/impressum |
| Harz Data | http://harzdata.de/ | HTTP 404: https://harzdata.de/impressum |
| Graphics & Technology | http://www.gtberlin.de/ | HTTP 404: http://www.gtberlin.de/impressum |

### osm

| Candidate processing decision | Count |
| --- | --- |
| candidate_limit | 162 |
| website_attempt_failed | 4 |
| website_fetched | 16 |
| website_limit | 30 |

| Exact reason on processed company snapshots | Count |
| --- | --- |
| Allowed legal form not explicitly established from company legal identity. | 39 |
| Candidate-to-website identity is insufficiently corroborated. | 37 |
| No Impressum/legal notice fetched within the crawl limits. | 35 |
| No selected business-profile evidence found on the visited company pages: IT consulting. | 45 |
| Website not attempted: configured website-attempt limit reached. | 30 |
| Website unavailable: Cross-site robots redirect refused. | 2 |
| Website unavailable: HTTP 403: https://netshop.de.com/ | 1 |
| Website unavailable: Path disallowed by robots.txt. | 1 |

| Attempted candidate without pages | Website | Actual saved errors |
| --- | --- | --- |
| SAP Office BER01 | https://www.sap.com/germany/ | Path disallowed by robots.txt. |
| globits GmbH | https://www.globits.de/ | Cross-site robots redirect refused. |
| Netshop IT-Support & IT-Consulting in Berlin | https://www.netshop.de.com/ | HTTP 403: https://netshop.de.com/ |
| digitastic | https://digitastic.de/ | Cross-site robots redirect refused. |

| Partial crawl | Website | Actual saved errors |
| --- | --- | --- |
| Login Software & Systeme GmbH | https://login-systeme.de/ | HTTP 404: https://login-systeme.de/impressum |

### both

| Candidate processing decision | Count |
| --- | --- |
| candidate_limit | 211 |
| website_attempt_failed | 1 |
| website_fetched | 19 |
| website_limit | 30 |

| Exact reason on processed company snapshots | Count |
| --- | --- |
| Allowed legal form not explicitly established from company legal identity. | 39 |
| Candidate-to-website identity is insufficiently corroborated. | 32 |
| Conflicting company identity evidence requires review. | 1 |
| No Impressum/legal notice fetched within the crawl limits. | 34 |
| No selected business-profile evidence found on the visited company pages: IT consulting. | 37 |
| Website not attempted: configured website-attempt limit reached. | 30 |
| Website unavailable: [Errno -2] Name or service not known | 1 |

| Attempted candidate without pages | Website | Actual saved errors |
| --- | --- | --- |
| Lingo It | https://www.lingo-it.de/ | [Errno -2] Name or service not known |

| Partial crawl | Website | Actual saved errors |
| --- | --- | --- |
| Aspeo Gmbh | https://www.aspeo.de/ | HTTP 404: https://www.aspeo.de/impressum |
| Harz Data | http://harzdata.de/ | HTTP 404: https://harzdata.de/impressum |
| Graphics & Technology | http://www.gtberlin.de/ | HTTP 404: http://www.gtberlin.de/impressum |

## Verified extraction examples and field availability

| Observed in | Published legal name | Form | Court / type / number | Management from company evidence | Company email / phone | Legal notice |
| --- | --- | --- | --- | --- | --- | --- |
| overture | net-brain IT Consulting GmbH | GmbH | Charlottenburg / Unknown / 74154 | Lorenz Buchberger — Vertreten durch; Daniela Thost — Vertreten durch | email: info@net-brain.it; phone: +49308099720; phone: +493080997250; phone: +49 30 809972-0 | https://net-brain.it/impressum/ |
| overture | pit services GmbH | GmbH | Charlottenburg / HRB / 203631B | Sebastian Pötter — Vertreten durch | phone: +49303619099; email: info@pitservices.de; phone: +49 (0) 30 3619099 | https://www.pitservices.de/imprint |
| overture | interroy healthcare GmbH | GmbH | Lüneburg / HRB / 209655 | Christian Roy — Vertreten durch; Benjamin Zeising — Vertreten durch | phone: 05141 27 81 66; email: info@interroy-healthcare.de; phone: 030 549 09 630 | https://www.interroy-healthcare.de/impressum.html |
| overture | BNC Network Consult GmbH | GmbH | Charlottenburg / HRB / 117887B | Sascha Eichelberg — Vertreten durch | email: info@bnc.info; phone: 00493020181700; email: sales@bnc.info | https://www.bnc.info/impressum/ |
| overture | BLISSE Systemhaus GmbH | GmbH | Charlottenburg / HRB / 43090 | Hartmut Blisse — Vertreten durch | phone: 030 399 922-0; email: info@blisse.de | https://blisse.de/impressum/ |
| osm | mindsquare AG | AG | Charlottenburg / HRB / 216452B | Unknown | phone: 0521 560 645 – 0; email: info@mindsquare.de; phone: 0521-560 645-0; phone: 0521 560 645 %E2%80%93 0; phone: 0521 560 645; email: laura.feldkamp@mindsquare.de; phone: +495215606450; phone: +49211 175 403 – 0; phone: +49521 560 645 – 0; phone: 0211 175 403; email: klempien@mindsquare.de; phone: 0211 9462 8572-45; email: biermann@erlebe-software.de; phone: 0211 9462 8572-15; email: harmes@rz10.de; phone: 0211 9462 8572-25; email: magnucki@mindsquare.de; email: girke@mindforms.de; phone: 0211 9462 8572-35; email: lambertz@maint-care.de; phone: 0211 9462 8572-95; email: kellmann@innotalent.de; phone: 0211 9462 8572-10; email: deobald@compamind.de; phone: 0211 9462 8572-30; email: lutz@mind-logistik.de; phone: 0211 946 285 72-40; email: Cesljar@customer-first-cloud.de; phone: 0211 9462 8572-51; email: info@gesundheit-digitalisieren.de; phone: 0211 9462 857272 | https://mindsquare.de/impressum/ |
| osm | ONE Business & Technology GmbH | GmbH | Frankfurt am Main / HRB / 113560 | Mike Lange — Vertreten durch; Marcus Seidel — Vertreten durch | email: info@one-bt.de; phone: +49 69 348 720 66; email: vertrieb@one-bt.de | https://one-bt.de/impressum/ |
| osm | Konnektiv Kollektiv GmbH | GmbH | Charlottenburg / HRB / 181867B | Christoph Herbst — Geschäftsführung | email: konnekt@konnektiv.de; phone: +49 30 5770 576 20 | https://konnektiv.de/legal-notice-impressum/ |
| osm | BEDEROV GmbH | GmbH | Unknown / HRB / 92666 | Unknown | phone: +491725129846; email: info@bederov.de | https://www.bederov.de/impressum |

| Mode | Field | Present / all processed | Missing (all) | Present / qualified | Missing (qualified) |
| --- | --- | --- | --- | --- | --- |
| overture | Legal name | 11/50 | 78.0% | 5/5 | 0.0% |
| overture | Legal form | 11/50 | 78.0% | 5/5 | 0.0% |
| overture | Registered address | 13/50 | 74.0% | 5/5 | 0.0% |
| overture | Register court | 10/50 | 80.0% | 5/5 | 0.0% |
| overture | Register type | 8/50 | 84.0% | 4/5 | 20.0% |
| overture | Register number | 9/50 | 82.0% | 5/5 | 0.0% |
| overture | Legal notice | 15/50 | 70.0% | 5/5 | 0.0% |
| overture | Management / representative | 8/50 | 84.0% | 5/5 | 0.0% |
| overture | Email | 18/50 | 64.0% | 5/5 | 0.0% |
| overture | Phone | 14/50 | 72.0% | 5/5 | 0.0% |
| overture | Direct person email | 0/50 | 100.0% | 0/5 | 100.0% |
| overture | Direct person phone | 0/50 | 100.0% | 0/5 | 100.0% |
| overture | Published owner | 1/50 | 98.0% | 0/5 | 100.0% |
| osm | Legal name | 11/50 | 78.0% | 4/4 | 0.0% |
| osm | Legal form | 11/50 | 78.0% | 4/4 | 0.0% |
| osm | Registered address | 8/50 | 84.0% | 3/4 | 25.0% |
| osm | Register court | 8/50 | 84.0% | 3/4 | 25.0% |
| osm | Register type | 11/50 | 78.0% | 4/4 | 0.0% |
| osm | Register number | 11/50 | 78.0% | 4/4 | 0.0% |
| osm | Legal notice | 15/50 | 70.0% | 4/4 | 0.0% |
| osm | Management / representative | 8/50 | 84.0% | 2/4 | 50.0% |
| osm | Email | 12/50 | 76.0% | 4/4 | 0.0% |
| osm | Phone | 10/50 | 80.0% | 4/4 | 0.0% |
| osm | Direct person email | 0/50 | 100.0% | 0/4 | 100.0% |
| osm | Direct person phone | 0/50 | 100.0% | 0/4 | 100.0% |
| osm | Published owner | 1/50 | 98.0% | 0/4 | 100.0% |
| both | Legal name | 11/50 | 78.0% | 8/8 | 0.0% |
| both | Legal form | 11/50 | 78.0% | 8/8 | 0.0% |
| both | Registered address | 12/50 | 76.0% | 7/8 | 12.5% |
| both | Register court | 10/50 | 80.0% | 7/8 | 12.5% |
| both | Register type | 10/50 | 80.0% | 7/8 | 12.5% |
| both | Register number | 11/50 | 78.0% | 8/8 | 0.0% |
| both | Legal notice | 16/50 | 68.0% | 8/8 | 0.0% |
| both | Management / representative | 9/50 | 82.0% | 7/8 | 12.5% |
| both | Email | 17/50 | 66.0% | 8/8 | 0.0% |
| both | Phone | 14/50 | 72.0% | 8/8 | 0.0% |
| both | Direct person email | 0/50 | 100.0% | 0/8 | 100.0% |
| both | Direct person phone | 0/50 | 100.0% | 0/8 | 100.0% |
| both | Published owner | 2/50 | 96.0% | 0/8 | 100.0% |

Roles retain their actual published titles and person/organisation association. Generic company contact details are not assigned to a manager. Missing ownership, direct contacts and register facts stay unknown. Manual Handelsregister checks remain optional; no automated lookup was made. Company-site data may be incomplete or stale.

## Implementation and source limitations

The initial new-source audit found ONE’s customer testimonial being misread as an additional supplier manager, and an inline “Anbieter” label included in BEDEROV’s legal name. Extractor `2026-10-30.1` requires explicit first-party person-card context on management pages for non-legal role claims, and separates marked-up provider labels from names. Legal-notice management remains authoritative company-site evidence, not registry verification. Cache reuse now also retains newly contributing map provenance without changing website-evidence dates. Final real discovery runs use these metadata fixes.

The dedicated field-control run `f09683c4-6b7f-4257-b903-8d5b1b3f276e` fetched all three sites through normal authenticated CSV research: 0 qualified, 3 review. It was a field-attribution check, not an independent Berlin office-discovery test. No mapped office coordinates were injected; missing company-published Berlin-office evidence correctly remains a review reason even when an OSM discovery run can use an actual mapped office.

| Field-control company | Actual management output | Exact qualification reasons |
| --- | --- | --- |
| mindsquare AG | Unknown | No evidenced business office in the selected areas; an uncorroborated CSV location is insufficient. |
| ONE Business & Technology GmbH | Mike Lange — Vertreten durch; Marcus Seidel — Vertreten durch | No evidenced business office in the selected areas; an uncorroborated CSV location is insufficient. |
| BEDEROV GmbH | Unknown | No evidenced business office in the selected areas; an uncorroborated CSV location is insufficient. |

- Added a separate Geofabrik PBF adapter; Overture remains available. Nodes, ways and multipolygon relations carry mapped-location evidence; non-area relation types are unsupported. No guessed domains or harvested source contacts are injected.
- OSM maps `office=it` as a broad IT-office discovery hint and consulting offices with explicit IT context as stronger matches. Business/management and marketing mappings are implemented; unsupported custom/industrial mappings fail with a specific message. Website consulting evidence and allowed legal form are still required.
- Added stable prioritisation by operating-state risk, syntactically usable URL, explicit profile clues, source confidence and source ID. Missing websites remain in the candidate audit/counts. Both combines independently bounded source pools, deduplicates before applying the processing cap and records deferred candidates.
- Deduplication requires complete matching register identity where available; otherwise exact normalised company name plus canonical domain and corroborating address or mapped distance ≤100 m. Conflicting known register identities remain separate. Every member must agree with every other member, preventing transitive bridges. Source IDs, per-source records, locations, timestamps and licence notices survive merges and suppression. Names with differing legal forms are not collapsed. This intentionally under-merges some brands, renamed firms and distant offices.
- Fixed the HTTPS Host header and added a regression that reproduces canonical redirect behaviour. No robots or access restrictions were bypassed.
- Added Overture/OpenStreetMap/Both filters, available-local-region notices, specific URL/processing reasons, an authenticated paginated candidate audit and a literal-text XLSX Discovery candidates sheet. Existing evidence, login/CSRF, optional manual checks, suppression and Excel workflow remain in place.
- Only Berlin was imported and validated here. Other regional IDs can be imported explicitly if within the 256 MiB/300-second download budget. Large states need smaller official extracts; lack of imported coverage gives an actionable error. The app does not pretend one Berlin file covers Germany. OSM-only research uses local data and stored profile mappings without requiring an Overture release/taxonomy request.
- Community tagging is incomplete, uneven and often broad: an IT office may be a software vendor rather than a consulting firm. Missing office/website/name tags, stale offices, unsupported relation geometries, aliases and unvisited service/legal pages limit recall. Neither a mapped office nor an Overture status is authoritative registry status.

## Attribution and reuse

The UI credits **© OpenStreetMap contributors · ODbL** with a copyright link. OSM records retain their ODbL notice, object URL/version/update time and Geofabrik extract URL/SHA-256; XLSX includes attribution, a direct licence link and machine-readable discovery rows, including deferred records. Overture provider-specific notices and BKG attribution remain separate.

OSM data is licensed under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Preserve attribution and licence notices when redistributing. Public use of a derivative database carries share-alike and access obligations, including an appropriate machine-readable database or alteration file under sections 4.4–4.6. Keep OSM-derived discovery data identifiable; an internal-only use does not itself require publishing the private database. Exported spreadsheets can contain database contents: do not assume a spreadsheet is exempt as a Produced Work or that adding attribution alone satisfies every distribution obligation. Before external distribution, supply the applicable ODbL-derived database/alterations and retain other source notices. No external publication was performed. See [OSM copyright](https://www.openstreetmap.org/copyright) and [OSMF attribution guidance](https://osmfoundation.org/wiki/Licence/Attribution_Guidelines).

Source/mapping references: [Geofabrik Berlin download](https://download.geofabrik.de/europe/germany/berlin.html), [regional index](https://download.geofabrik.de/index-v1.json), [pyosmium geometry support](https://docs.osmcode.org/pyosmium/latest/user_manual/03-Working-with-Geometries/), [`office=it`](https://wiki.openstreetmap.org/wiki/Tag:office%3Dit), [`office=consulting`](https://wiki.openstreetmap.org/wiki/Tag:office%3Dconsulting).

## Tests and reproducibility

- **Backend:** 67 passed, one upstream Starlette/httpx deprecation warning, 15.29 seconds. Fresh PostgreSQL/Valkey project via scripts/validate-backend.ps1; its own volumes/network were removed afterwards.
- **Frontend TypeScript:** corepack pnpm typecheck passed (exit 0).
- **Frontend production build:** corepack pnpm build passed; Nuxt build complete in 24.0 seconds. Docker API/worker/migration/web builds passed; normal stack healthy on localhost:3100.
- **Browser:** 2 Playwright Chromium flows passed in 17.9 seconds on a fresh isolated fixture stack: source options, research/evidence/manual audit/XLSX, and missing-site reasons/candidate audit.
- **Failures found during verification:** The first browser run had 1 pass/1 fail: an exact getByLabel selector included option text; fixed by selecting the combobox by accessible role. An attempted backend run against persisted browser fixtures had 62 passes/5 failures from identity/suppression fixture collisions. Added a fresh, dedicated backend test runner and isolated the new cache fixture; final 67 tests pass. These were test-isolation/locator failures, not discarded live company results.
- **Real discovery:** Final Overture, OSM and Both runs completed through normal authenticated APIs, real production worker, crawler, extractor, qualification and authenticated XLSX download; refresh true and no injected results. Initial comparison and three-site field controls are retained separately.
- **Broader overlap:** Discovery-only Overture scan completed with 389 candidates, no candidate cap reached: 36,988,597 Parquet bytes, 118 range requests, 29 regional row groups, 30.25 seconds; no website requests.

- overture XLSX: authenticated HTTP 200; 79,933 bytes; ZIP CRC valid; 7 sheets; no formula elements; discovery and licence sheets present.
- osm XLSX: authenticated HTTP 200; 96,542 bytes; ZIP CRC valid; 7 sheets; no formula elements; discovery and licence sheets present.
- both XLSX: authenticated HTTP 200; 118,114 bytes; ZIP CRC valid; 7 sheets; no formula elements; discovery and licence sheets present.

Commands executed (PowerShell from repository root):

```powershell
docker compose build api worker migrate web
docker compose up -d
docker compose run --rm --no-deps api python -m app.osm_discovery import berlin
./scripts/validate-backend.ps1
./scripts/validate-browser.ps1 -Port 3101
./scripts/validate-coverage.ps1
./scripts/validate-coverage.ps1 -FieldControls
# from apps/web:
corepack pnpm typecheck
corepack pnpm build
# after reports and test outcomes are saved:
.venv/Scripts/python.exe scripts/generate-coverage-report.py
```

Real API reports, all paginated candidates/results, XLSX downloads and test logs are in ignored `data/coverage-validation/` and `data/coverage-*.log`; they contain no login credentials. `scripts/validate-coverage.ps1 -Resume` reopens saved run IDs instead of starting duplicate crawls. The browser worker uses explicit offline fixtures in the separate companyscout-test project; normal research uses the unmodified production worker. Previous discovery/control snapshots remain unchanged.
