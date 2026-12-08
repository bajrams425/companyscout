"""Report only recorded production experiments and independently reviewed sources."""
import collections,json,re,sys,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'services/backend'))
from app.candidates import canonical_domain,website_info,profile_strength,priority
from app.quality import flags,quality_metrics,phone_key
ROOT=Path(__file__).resolve().parents[1];DATA=ROOT/'data/quality-scale-validation'
audit=json.loads((DATA/'audit-replay.json').read_text(encoding='utf-8'))
old=json.loads((ROOT/'data/coverage-validation/both.json').read_text(encoding='utf-8'))
reports={key:json.loads((DATA/f'{key}.json').read_text(encoding='utf-8')) for key in ('berlin','hamburg','munich')}
corrections={key:json.loads((DATA/f'{key}-corrected.json').read_text(encoding='utf-8')) for key in reports}
lines=[]
def add(s=''):lines.append(s)
def cell(v):return str(v if v is not None and v!='' else 'Unknown').replace('|','\\|').replace('\n',' ')
def table(headers,rows):
    add('| '+' | '.join(headers)+' |');add('| '+' | '.join('---' for _ in headers)+' |')
    for row in rows:add('| '+' | '.join(cell(x) for x in row)+' |')
    add()
def domains(records):return {canonical_domain(u) for c in records for u in website_info(c)[0]}-{None}
def raw(p):return [r for c in p['candidates'] for r in c['source_records']]
def percent(n,d):return f'{100*n/d:.1f}%' if d else 'N/A'
notes={
 'net-brain IT Consulting GmbH':('Company legal name/form and IT advice are explicit. Legal notice corroborates Cicerostraße 21, Berlin. Lorenz Buchberger and Daniela Thost are published representatives; no CEO or ownership inference.', 'Switchboard and support are distinct numbers; only formatting aliases are deduplicated. Bare register number 74154 has no published register type in the captured notice; type remains unknown.'),
 'pit services GmbH':('Legal notice corroborates Pichelsdorfer Straße 85, Berlin and Sebastian Pötter as representative. About page explicitly describes him as Geschäftsführer. Niclas Jüterbock is described as system administrator/web developer; he is not promoted to management.', 'Two map adapters corroborate the same office. Generic phone formatting was duplicated. No personal email or owner was established.'),
 'ONE Business & Technology GmbH':('Legal identity and IT/technology consulting are corroborated. Frankfurt is the published headquarters; the contact page separately publishes a Berlin office at Kronenstraße 63. Mike Lange and Marcus Seidel are published representatives.', 'Mapped Kemperplatz 1 is stale relative to the current company-published Berlin address. City match is supported, street match is not. The prior service-area string listed offices, not a geographic service commitment.'),
 'interroy healthcare GmbH':('Legal notice names the GmbH and representatives Christian Roy and Benjamin Zeising. The company site separately identifies headquarters in Celle and the Berlin office at Mühlenstraße 8A. Its advice concerns healthcare IT and digitalisation.', 'Headquarters and local office must remain separate. Founder wording does not establish ownership. No named-person email was published in the bounded capture.'),
 'Konnektiv Kollektiv GmbH':('Legal notice publishes the GmbH, Berlin address and Christoph Herbst as Geschäftsführung. Company pages offer IT-use/technology advice. konnekt@konnektiv.de is explicitly labelled as the legal company contact.', 'The nonstandard central mailbox was incorrectly left unattributed. Its privacy mailbox is not used to inflate general business-contact availability.'),
 'BNC Network Consult GmbH':('The legal notice corroborates the GmbH, Charlottenburg registration details, Seesener Straße 20 in Berlin and Sascha Eichelberg as representative. Service text explicitly describes IT advice.', 'info@ and sales@ are published shared company contacts, not named-person emails. No owner was established.'),
 'BLISSE Systemhaus GmbH':('The legal notice corroborates the GmbH, Habelschwerdter Allee 9 in Berlin and Hartmut Blisse as representative. The site describes advice on IT security and implementation.', 'Company email and phone are present. An individual’s appearance in the company name or representative field does not prove ownership.'),
 'BEDEROV GmbH':('The company legal notice names BEDEROV GmbH and Charlottenburg HRB 92666, and publishes Kurfürstendamm 11, Berlin. Technology advice includes blockchain/software-related work; this is contextual IT-advisory evidence, not a verbatim Softwareberatung label.', 'Mapped Linkstraße 2 is stale. A single labelled address block was missed by the parser. Denis Bederov is labelled Ansprechpartner; that does not establish manager, owner or a person-specific email. The published info@ and mobile number remain company contacts.'),
}

add('# CompanyScout quality and controlled scale validation\n')
add('Observed locally on **2026-10-30, Europe/Berlin**. All network discovery and company-page collection used free public sources and the production safety policies. No paid API, external AI model, subscription, email guessing, automated registry harvesting or access-control bypass was introduced.\n')
add('## Audit of the eight historical combined-Berlin companies\n')
add('Historical run `2f57d490-b82b-4e35-93fa-bfe2eb416c8a` is unchanged. Each of its eight qualified companies was independently checked against a new bounded capture of public company pages: at most eight successful pages and 30 transport attempts per site, one site at a time, using the same production crawler and robots policy. HTML, URL/time manifests and exact captures are retained locally under ignored `data/quality-scale-validation/audit/`. These captures are audit material, not injected production results.\n')
add('The review inspected the actual legal/contact/service text rather than accepting the pipeline’s outcome. The observed eight legal identities, GmbH forms, consulting activities and Berlin municipality matches are supported by the captured company pages. This is **8/8 source-supported company matches in this selected historical sample**, not an independently measured accuracy rate for all new candidates or a claim of registry verification. Two mapped street addresses are stale. Seven companies publish management/representation names; BEDEROV only publishes a contact-person label. No direct management email or explicit owner was established. Unknown does not mean the field does not exist on an unvisited page.\n')
captures=[json.loads(path.read_text(encoding='utf-8')) for folder in ('audit','scale-audit') for path in (DATA/folder).glob('*.json')]
add(f'Network accounting: the city research jobs made {sum(p["run"]["counters"].get("websites_attempted",0) for p in reports.values())} website attempts in total (80 each). Separate quality audits made {len(captures)} bounded site captures, returning {sum(len(c.get("pages",[])) for c in captures)} pages with {sum(c.get("requests",0) for c in captures)} transport attempts. The three anomaly captures could overlap city research against separately bounded transports; they were not a second research worker or a parallel city run. Evidence-only correction jobs made no company-site or discovery requests. No access failures were retried through alternate identities/proxies.\n')
table(['Audited dimension','Supported / assessed','Limits'],[
 ['Legal company identity and form','8/8','Company-site statements; optional official registry checks were not performed.'],
 ['Selected consulting profile','8/8','Seven clear IT-advice contexts; BEDEROV is broader technology/blockchain advice. Source taxonomy alone was not accepted as proof.'],
 ['Berlin municipality office','8/8','Company-site address/office statements corroborate the city; headquarters elsewhere are kept separate.'],
 ['Current mapped street address','6/8','ONE and BEDEROV source addresses differ from their current published addresses.'],
 ['Real Impressum/legal notice','8/8','Actual notice pages were inspected.'],
 ['Published management/representation names','7/8','Names and actual titles agree with the sources; no CEO/owner inference.'],
 ['Published general email','8/8','One association false negative in the original extraction; now fixed.'],
 ['Published telephone','8/8','Two duplicate-format records; switchboard and support extensions stay distinct.'],
 ['Published person-specific management email','0/8 found','No invented addresses or SMTP/deliverability testing.'],
 ['Explicit ownership','0/8 found','Management, founder and bank account-holder labels do not establish equity ownership.'],
 ['Unambiguous service-area statement','0/8 found','One office-list false positive was removed; service areas remain unknown.']])
for result in audit['results']:
    d=result['current'];before=result['historical'];name=d['legal_name'];assessment,defects=notes[name]
    add('### '+name+'\n')
    add(assessment+'\n\n'+defects+'\n')
    table(['Field','Observed extraction / assessment'],[
        ['Legal name / form',name+' / '+str(d['legal_form'])],['Business profile / service evidence',', '.join(d['profiles'])+'; '+', '.join(d['services'])],
        ['Published legal-notice address',d['registered_address']],['Impressum',', '.join(d['legal_notice_urls'])],
        ['Management / representation','; '.join(r['name']+' — '+r['title'] for r in d['roles'])],
        ['General company email','; '.join(c['value'] for c in d['contacts'] if c['kind']=='email' and c['association']=='company')],
        ['Published person-specific business email','; '.join(r['email'] for r in d['roles'] if r.get('email'))],
        ['Telephone','; '.join(c['value'] for c in d['contacts'] if c['kind']=='phone')],
        ['Service areas','; '.join(d['service_areas']) or 'Unknown; no unambiguous service-area claim established'],
        ['Register court / type / number',' / '.join(str(d.get(k) or 'Unknown') for k in ('register_court','register_type','register_number'))],
        ['Original source IDs',', '.join(before['candidate_ids'])],['Audit capture digest (SHA-256)',result['html_sha256']]])
    add('Supporting company pages: '+', '.join(f'[source {i+1}]({u})' for i,u in enumerate(dict.fromkeys([*d['legal_notice_urls'],*[e['url'] for e in d['evidence'] if e['field'] in ('profiles','contacts','roles','registered_address') and e['url'].startswith('http')]])))+'.\n')

add('## Field completeness and defects on identical source captures\n')
add('A frozen copy of the previous production extractor (`2026-10-30.1`) and the corrected extractor (`2026-10-30.4`) were replayed on identical real HTML with the same geography. The later attribution safeguards do not change the original eight outcomes. This isolates parser effects from crawl-depth, candidate-order and source-change effects. Eight-page audit captures differ from the historical six-page crawl; newly visited pages are not credited to parser improvements.\n')
table(['Field','Baseline available / 8','Baseline missing','Corrected available / 8','Corrected missing'],[
 [k,audit['baseline_metrics']['counts'][k],percent(8-audit['baseline_metrics']['counts'][k],8),audit['current_metrics']['counts'][k],percent(8-audit['current_metrics']['counts'][k],8)] for k in audit['current_metrics']['counts']])
add('Confirmed defects and fixes:\n\n- A labelled street/postcode/city in one DOM block was missed (BEDEROV). The parser now records that explicit address and its evidence.\n- A clearly labelled central mailbox with a nonstandard local part was left unattributed (Konnektiv). Explicit legal-company contact context now supports company association; known person names and specialist/privacy mailboxes remain guarded.\n- Duplicate telephone formats produced 12 telephone records for 10 distinct published numbers in this sample. Formatting aliases are deduplicated; distinct support extensions remain distinct. Canonical suppression also removes alternate-format evidence and annotations.\n- ONE’s list of offices was treated as a service-area statement. Office-only statements no longer become coverage claims. This corrects one false service-area assertion; it does not manufacture a replacement.\n\nThe audit established no company-level false positive among these eight within the inspected source evidence. That selected sample is too small and too biased toward prior successes to estimate general precision or recall. Owner/direct-email absence and the unpublished net-brain register type are insufficient-source-evidence cases, not extraction failures to fill by assumption.\n')

add('## Evidence-based priority before crawling\n')
add('Priority is computed before applying the processing ceiling. The persisted breakdown uses category match (up to 36), configured German/English keyword matches (up to 20), a usable company URL (25), agreement between both discovery adapters (10), mapped geographic evidence (9), cached legal-identity evidence (6), cached service evidence (8), and a recent actual failed crawl (-12). Closed listings and missing/unusable URLs are ordered last; stable source IDs break ties. Source agreement may share upstream origins and is not asserted to be independent confirmation. Social/search/link-directory URLs are retained with explicit rejection reasons and are not fetched as company sites.\n')
add('Cached clues require exact contributing source IDs and the same profile rules; conflicting identities do not gain positive cache scores. No domain-only identity reuse is introduced. During validation, refresh is enabled, so cached clues influence order but do not replace fresh website extraction. Qualification still requires identity, legal form, company-site services and geographic evidence. Missing websites, source omissions, deferred records and exact reasons remain available in the candidate audit and XLSX.\n')

add('## Three-city experiment and fair comparison\n')
add('### Fresh collection and subsequent evidence revalidation\n')
add('The fresh three-city passes used extractor `2026-10-30.2`. Review of the larger output found a third-party insurer attributed to a researched firm, a provider-credit sentence selected as a legal company name, a role label selected as a person, and unresolved group-branch identities. Three additional diagnostic sites were captured through the same bounded crawler to inspect these layouts; those captures are separate from the 80-site city budgets. No results were manually injected.\n')
add('Qualification/extraction revision `2026-10-30.4` adds legal-entity relationship checks, rejects role labels as names, handles the full German representation phrase, ignores Impressum-provider credits and recognises compound legal forms regardless of typographic case. The mixed-case discovery spelling `Gmbh & Co. Kg` / `GmbH & CO. KG` must not become an apparent conflict with the explicitly published `GmbH & Co. KG`. A regression covers that false negative.\n')
add('To avoid a second 240-site crawl and keep the cohorts fixed, three new production jobs revalidate the immutable retained source snapshots with the corrected production qualification function. Their source IDs, selected/deferred cohorts, profile rules, geography and legal forms are frozen to the original runs. Missing retained evidence fails closed; these jobs cannot fetch or fabricate replacement facts. They preserve source collection dates and leave the original snapshots intact. Final counts below come from these revalidation jobs; network/time/resource counts come from the corresponding fresh runs. The current application links historical runs to their newer revalidation. Newly recovered management names from a separate diagnostic capture are not copied into old snapshots: if the original retained facts lack the name, it remains unknown.\n')
add('Berlin, Hamburg and Munich run independently and sequentially using Both sources, the same saved IT consulting profile and the same seven allowed legal forms. Each run has a ceiling of 200 processed candidates, 80 website attempts, six successful pages per site and 24 transport attempts per site. Refresh is true. The existing 160-second company, 300-second discovery, 7,200-second research, 256 MiB download and 2 GiB worker limits remain unchanged. Scrapy uses one in-flight request, a 1.5-second initial delay with throttling, and the production fail-closed robots/crawl-delay/redirect/public-IP policies. No second live worker or parallel city crawl was started.\n')
city_rows=[]
for city,p in reports.items():
    run=p['run'];c=run['counters'];final=corrections[city];q=final['run']['quality'];records=raw(p)
    assert run['config']['source']=='both' and run['config']['max_candidates']==200 and run['config']['max_websites']==80 and run['config']['max_pages']==6
    assert c.get('processed',0)<=200 and c.get('websites_attempted',0)<=80
    assert not any(r['data'].get('cache_reused') for r in p['rows'])
    expected=quality_metrics(final['rows']);assert expected==q
    assert {x['source_id'] for x in p['candidates']}=={x['source_id'] for x in final['candidates']}
    assert final['run']['config']['evidence_replay_of']==run['id']
    assert final['run']['counters'].get('requests',0)==0 and final['run']['counters'].get('websites_attempted',0)==0
    assert all(r['data'].get('qualification_version')=='2026-10-30.4' for r in final['rows'])
    fc=final['run']['counters']
    fetched_domains={canonical_domain(website_info(x)[0][0]) for x in p['candidates'] if (x.get('crawl') or {}).get('attempted') and x['crawl'].get('page_count') and website_info(x)[0]}
    city_rows.append([city,run['status'],run['dataset']['raw_by_source']['overture'],run['dataset']['raw_by_source']['osm'],c['discovered'],len(domains(records)),c.get('processed',0),c.get('deferred',0),c.get('websites_attempted',0),c.get('websites_with_pages',0),len(fetched_domains),c.get('qualified',0),fc.get('qualified',0),fc.get('needs_review',0),fc.get('excluded',0),q['counts']['usable_contact'],c.get('elapsed_seconds')])
table(['City','Fresh status','Raw Overture','Raw OSM','Deduplicated pool','Usable website domains','Processed','Deferred','Site-crawl attempts','Attempts with pages','Unique domains accessed','Initial pipeline qualified','Final qualified','Final review','Final excluded','Qualified with usable contact','Fresh research seconds'],city_rows)
add('Counts of qualified/review/excluded refer to processed legal-company snapshots. The deduplicated discovery pool includes unverified hypotheses and deferred records; it is not a count of verified registered companies. “Usable website” means a permitted, syntactically valid company URL, not guaranteed reachability. All contact percentages below use qualified companies only. Review records caused by the 80-site budget are separated from actual failed attempts.\n')
add('Site-crawl attempts count initiated candidate crawls; distinct legal entities may share a domain and remain separate. Unique accessed domains are reported separately. Zero exclusions does not mean every discovered business was suitable: closed/suspect listings are deprioritised, missing/unknown legal forms stay in review, and deferred records are visible.\n')
contact_keys=['general_email','telephone','management_names','management_email','person_business_email','explicit_owners','verified_service_categories','usable_contact']
table(['City','Metric','Available / qualified','Present','Missing'],[[city,k,f'{p["run"]["quality"]["counts"][k]} / {p["run"]["quality"]["qualified"]}',str(p['run']['quality']['percentages'][k])+'%',str(p['run']['quality']['missing_percentages'][k])+'%'] for city,p in corrections.items() for k in contact_keys])
table(['City','Field','Missing among qualified'],[[city,k,str(v)+'%'] for city,p in corrections.items() for k,v in p['run']['quality']['missing_percentages'].items() if k not in contact_keys])

published_contacts=[]
for city,p in corrections.items():
    for row in p['rows']:
        if row['outcome']!='qualified':continue
        data=row['data']
        for role in data.get('roles',[]):
            if role.get('email'):
                proof=next((e for e in data['evidence'] if e['field']=='roles.email' and e['value']==role['email']),{})
                published_contacts.append([city,data['legal_name'],role['name'],role['title'],role['email'],proof.get('url'),proof.get('method')])
if published_contacts:
    add('Published management-contact examples (retained source evidence; no deliverability claim):\n')
    table(['City','Company','Person','Published legal-role title','Published email','Source','Association evidence'],published_contacts)

for city,p in reports.items():
    run=p['run'];c=run['counters'];add('### '+city+'\n')
    add(f'Run `{run["id"]}`. Started {run.get("started")}; finished {run.get("finished")}. Status `{run["status"]}`. Error: {run.get("error") or "none"}.\n')
    final=corrections[city]
    add(f'Corrected evidence run `{final["run"]["id"]}`: `{final["run"]["status"]}`, {final["run"]["counters"].get("elapsed_seconds")} seconds, zero new website attempts/requests. The cohort is unchanged; source extraction dates remain original. Resulting stored company/review snapshots: {len(final["rows"])}. Multiple places can converge on one legal identity; conversely an unproven old group identity is split into separate source review records.\n')
    table(['Resource / selection measure','Observed'],[[k,c.get(k)] for k in ('requests','pages','no_website','no_usable_website','closed_or_suspect','sampled_peak_child_rss_mb','sampled_peak_parent_rss_mb','sampled_child_cpu_seconds','elapsed_seconds')])
    add('Persisted prioritisation summary:\n\n```json\n'+json.dumps(run['dataset'].get('prioritisation',{}),indent=2)+'\n```\n')
    selection=json.loads((DATA/'selection-comparison.json').read_text(encoding='utf-8'))[city]
    add(f"Order/selection effect on this same discovered pool: {selection['overlap']} of {selection['actual_attempts']} actual attempted candidate IDs also fall in the previous category/confidence-first top-80 order. This calculation reads the full immutable candidate records, including OSM mapping strengths, rather than reconstructing missing fields from a reduced API response. The number of newly selected candidates is {selection['new_order_only']}; order within the set can also change. No causal qualified-yield improvement is inferred for unvisited counterfactual sites. Berlin has more historical cache clues than the new cities, and these samples are not identical.\n")
    table(['Actual attempt source group','Count'],list(selection['actual_attempt_source_groups'].items()))
    table(['Candidate decision','Count'],sorted(collections.Counter(x['processing_decision'] for x in p['candidates']).items()))
    table(['Exact corrected classification reason','Occurrences'],sorted(collections.Counter(reason for row in final['rows'] for reason in row['data'].get('reasons',[])).items()))
    changed=[]
    for original_row in p['rows']:
        if original_row['outcome']!='qualified':continue
        source_ids=set(original_row['data']['candidate_ids'])
        reconsidered=[r for r in final['rows'] if source_ids.intersection(r['data']['candidate_ids']) and r['outcome']!='qualified']
        for r in reconsidered:changed.append([original_row['data']['trading_name'],original_row['data']['legal_name'],r['outcome'],r['data'].get('entity_attribution_reason') or '; '.join(r['data']['reasons'])])
    if changed:table(['Discovered company','Previously attributed legal name','Corrected outcome','Attribution finding'],changed)
    failures=[x for x in p['candidates'] if (x.get('crawl') or {}).get('attempted') and not x['crawl'].get('page_count')]
    if failures:table(['Attempt without pages','Website','Saved error'],[[x['name'],', '.join(x['websites']),'; '.join(x['crawl'].get('errors',[]))] for x in failures])
    add('Pinned source metrics and licences:\n\n```json\n'+json.dumps(run['dataset'].get('source_metrics',{}),ensure_ascii=False,indent=2)+'\n```\n')

add('## Interpretation, UI and remaining limits\n')
add('Expanded diagnostic checks confirmed that a professional insurer (Gothaer) was not the researched TK-Konzept business, and that an Impressum-provider credit (janolaw) is not the Bits & Media operator. Generic group notices do not automatically identify local Bechtle subsidiaries. Those company attributions are no longer qualified. Other descriptive trading-name aliases (for example IT Systemhaus Berlin or a software-expert service name) are held in review when the retained facts do not establish the legal-operator relationship. These are uncertainty cases and possible recall losses, not assertions that the companies are invalid. The initial stricter check also exposed a case-sensitivity false negative for XAAS GmbH & Co. KG; canonical full-form recognition restores that supported company.\n')
diagnostics=json.loads((DATA/'scale-diagnostics.json').read_text(encoding='utf-8'))
table(['Targeted diagnostic candidate','Fresh corrected diagnostic extraction','Management / representation','Assessment'],[
 [r['candidate'],r['current']['legal_name'] or 'Legal entity not established','; '.join(role['name']+' — '+role['title'] for role in r['current']['roles']),r['current']['outcome']] for r in diagnostics])
add('The role-label defect is fixed for new extraction, including “Vertreten durch den Geschäftsführer”. The retained original snapshot did not contain the real manager name, so revalidation removes the false name and leaves the field unknown instead of copying a newly observed name into old evidence. The extra diagnostic captures verify parser behaviour separately. This anomaly-selected sample is not a precision estimate for the whole city output.\n')
add('The 50-candidate/20-site historical Berlin comparison and the new 200-candidate/80-site run are different samples. Larger source ceilings expose different row groups and candidates, OSM uses broader IT-office discovery tags, priority now uses source agreement and historical clues, and some sites vary over time. No matched-cohort causal improvement percentage is claimed. The structured field-completeness audit covers the historical eight; the additional targeted anomaly checks are separately described and are also biased samples. The new cities’ availability/yield figures are observed pipeline results, not an independent accuracy audit of every new company.\n')
add('The results page retains its ten-result preview and full authenticated XLSX download. It now shows total qualified companies, companies with usable contact information, separate general email/telephone/management/management-email/owner/service-category counts and per-field completeness/missing percentages. It also shows discovery provenance, priority clues and specific review reasons. The Excel Quality metrics sheet uses the same pure availability definitions as the API; literal cells preserve leading zeroes and prevent spreadsheet formula execution. Metrics are recalculated from visible snapshots, including after suppression.\n')
add('Availability is not email deliverability, telephone reachability, registry certification or independently confirmed accuracy. “Verified service categories” means company-site supporting evidence; candidate priority/taxonomy does not count as verification. Management and founder titles do not establish ownership. Missing fields remain unknown. Manual registry checks remain optional.\n')
add('Resource measurements are sampled at approximately 0.5-second intervals while child processes run. Child CPU figures omit unsampled start/end intervals and parent extraction CPU; RSS peaks are observed samples, not a continuous host-wide maximum. Elapsed research time excludes queue wait and most XLSX generation. Existing process/container/request limits remained enforced; worker concurrency stayed one.\n')
add('Discovery coverage remains incomplete. Overture is capped in regional row-group order; OSM has a separate 1,000-record audit ceiling and depends on community office/website tags. No source is a German company census. Mapped addresses may be stale, legal-company identity may differ from a trading brand, and a blocked or shallow site can leave genuine firms in review. Munich uses the official Geofabrik Oberbayern extract (259,514,187 bytes), below the unchanged 256 MiB download cap; Hamburg and Berlin use their respective regional extracts. Large other regions can exceed these limits and are not silently substituted.\n')
add('Preserved attribution: © OpenStreetMap contributors under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), regional extracts from [Geofabrik](https://download.geofabrik.de/), Overture per-provider source notices and BKG geography attribution. Public distribution of derived database contents must retain applicable attribution, share-alike and machine-readable-access obligations. No external publication was performed. See [OSM copyright](https://www.openstreetmap.org/copyright) and the earlier [coverage report](COVERAGE_VALIDATION.md).\n')
add('Remaining improvements should target independently sampled precision outside the original eight, stale-office reconciliation, clearly labelled contact/management layouts and better discovery coverage. Missing owners or direct emails should not be “fixed” by guessing. No extra feature or paid source is needed for these observations.\n')

add('## Actual tests and reproducibility\n')
tests=json.loads((DATA/'test-outcomes.json').read_text(encoding='utf-8'))
for k,v in tests.items():add(f'- **{k}:** {v}')
add()
ns={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
for city,p in corrections.items():
    with zipfile.ZipFile(DATA/f'{city}-corrected.xlsx') as z:
        assert z.testzip() is None
        sheets=[e.attrib['name'] for e in ET.fromstring(z.read('xl/workbook.xml')).findall('x:sheets/x:sheet',ns)]
        assert 'Quality metrics' in sheets and 'Discovery candidates' in sheets
        assert all(b'<f>' not in z.read(n) for n in z.namelist() if n.startswith('xl/worksheets/'))
        add(f'- {city}: authenticated XLSX HTTP {p["workbook"]["status"]}; {p["workbook"]["bytes"]:,} bytes; ZIP CRC valid; {len(sheets)} sheets; Quality metrics and Discovery candidates present; no formula elements.')
add('\n```powershell\ndocker compose run --rm --no-deps api python -m app.osm_discovery import hamburg\ndocker compose run --rm --no-deps api python -m app.osm_discovery import oberbayern\n./scripts/validate-backend.ps1\n./scripts/validate-browser.ps1 -Port 3101\n./scripts/validate-quality-scale.ps1\n# after any policy fixes: same frozen cohorts, retained snapshots, zero new crawls\n./scripts/validate-quality-scale.ps1 -Revalidate\n# from apps/web:\ncorepack pnpm typecheck\ncorepack pnpm build\n# after real run reports and test outcomes exist:\n.venv/Scripts/python.exe scripts/generate-quality-scale-report.py\n```\n')
add('The bounded audit/replay scripts are `scripts/audit-quality-sites.py`, `scripts/summarize-quality-audit.py` and `scripts/replay-quality-audit.py`. `scripts/validate-quality-scale.ps1 -Resume` reopens saved run IDs without starting duplicate crawls. Source captures, frozen baseline, all paginated candidate/results responses, manifests, XLSX files and test logs are retained in ignored local `data/quality-scale-validation/` and `data/quality-*.log`. Credentials are supplied only through stdin and are not saved in these reports. Browser fixtures and backend infrastructure tests use separate local projects; normal research uses the production worker.\n')
complete=all(p['run']['status'] in ('completed','completed_with_warnings') for p in [*reports.values(),*corrections.values()])
add('**Validation status:** '+('All three bounded city runs completed. Counts remain subject to the sample and evidence limitations above.' if complete else 'At least one city run did not complete. Its failure/status is reported above; the scale validation is incomplete.'))
(ROOT/'docs/QUALITY_AND_SCALE_VALIDATION.md').write_text('\n'.join(lines),encoding='utf-8')
print(json.dumps({'report':'docs/QUALITY_AND_SCALE_VALIDATION.md','all_cities_completed':complete,'qualified':{city:p['run']['quality']['qualified'] for city,p in corrections.items()}}))
