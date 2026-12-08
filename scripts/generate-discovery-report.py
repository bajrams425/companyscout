"""Generate the requested Markdown report from real persisted-run artifacts only."""
import json
import re
from collections import Counter
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data'/'discovery-validation'
def read(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def md(value):return str(value if value is not None else 'Unknown').replace('&','&amp;').replace('<','&lt;').replace('>','&gt;').replace('|','\\|').replace('\n',' ')
def joined(values):return '; '.join(md(x) for x in values) or 'None collected'
original=read(ROOT/'data'/'previous-run-diagnosis.json')
baseline=read(DATA/'control-baseline.json')
controls=read(DATA/'control-fixed.json')
before=read(DATA/'overture-before-evidence-audit.json')
city=read(DATA/'overture.json')
candidates=read(DATA/'final-candidates.json')
assert city['run']['id']==read(DATA/'overture-run.json')['id']==candidates['run']['id'],'Final run artifacts do not match'
assert city['run']['status'] in ('completed','completed_with_warnings'),'Final run did not finish'
old_ids={sid for r in before['rows'] for sid in r['data']['candidate_ids']}
new_ids={c['raw']['source_id'] for c in candidates['candidates']}
assert old_ids==new_ids and len(new_ids)<=50,'Discovery set expanded or changed'
for file in ['overture-after-profile-audit.json','overture-after-role-audit.json']:
    assert {sid for r in read(DATA/file)['rows'] for sid in r['data']['candidate_ids']}==new_ids,'Intermediate candidate set changed'
workbooks={}
ns={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
for phase,report in [('control-baseline',baseline),('control-fixed',controls),('overture',city)]:
    with ZipFile(DATA/(phase+'.xlsx')) as book:
        assert book.testzip() is None
        names=[s.attrib['name'] for s in ET.fromstring(book.read('xl/workbook.xml')).find('x:sheets',ns)]
        counts={name:len(ET.fromstring(book.read(f'xl/worksheets/sheet{i+1}.xml')).findall('x:sheetData/x:row',ns))-1 for i,name in enumerate(names)}
        assert counts['Companies']==sum(r['outcome']=='qualified' for r in report['rows'])
        assert counts.get('Needs review',0)==sum(r['outcome']=='needs_review' for r in report['rows'])
        assert all(b'<f>' not in book.read(n) for n in book.namelist() if n.startswith('xl/worksheets/'))
        workbooks[phase]={'bytes':(DATA/(phase+'.xlsx')).stat().st_size,'sheets':counts,'crc':'valid','formulas':0}

lines=['# CompanyScout discovery diagnosis and controlled validation','',
'Validated locally on 2026-10-29 (Europe/Berlin). These are observed development results, not a production-readiness or completeness claim. No paid API, AI service, registry automation, proxy rotation or access-control bypass was added.','',
'## Observed result','',
f"The independent extraction control improved from {baseline['run']['counters'].get('qualified',0)}/4 qualified to {controls['run']['counters'].get('qualified',0)}/4 qualified. The final Berlin IT-consulting test processed {len(candidates['candidates'])} candidates: **{city['run']['counters'].get('qualified',0)} qualified, {city['run']['counters'].get('needs_review',0)} needs review, {city['run']['counters'].get('excluded',0)} excluded**. It attempted {city['run']['counters'].get('websites_attempted',0)} websites; {city['run']['counters'].get('websites_with_pages',0)} returned pages. A nonzero result demonstrates the pipeline working on this controlled sample; source coverage and yield remain limited.",
'', '## Original ten-candidate run: diagnosis','',
'Run `4447bf62-c80c-46a8-a1f3-ef98599f7d65`, release `2026-10-21.0`, small Berlin Mitte bounding box, four consulting profiles, ten candidates/five websites/three pages per site. Historical snapshots and their original errors are preserved. The original crawler did not retain per-request HTTP status or a page manifest. Impressum discovery below is established from retained company-site evidence URLs; absent evidence is reported as unknown, not as proof a legal notice did not exist. Request aggregates were unreliable across HTTP→HTTPS handlers and failed connections, so they are not reconstructed as exact physical request counts.','',
'Every candidate had a discovered point inside the requested geography. Of five supplied websites all five were attempted: three returned pages and two failed. Five candidates had no supplied website. All three fetched websites yielded legal-notice evidence, but none yielded a selected consulting-profile match. Owner/CEO email absence and optional manual registry verification did not disqualify anyone.','']
for i,c in enumerate(original['candidates'],1):
    raw=c['raw'];d=c['results'][0]
    urls=raw.get('websites') or []
    site_urls=list(dict.fromkeys(e['url'] for e in d.get('evidence',[]) if e.get('method')!='discovery record'))
    notice=[u for u in site_urls if re.search(r'impressum|imprint|legal.notice',u,re.I)]
    roles=[r['name']+' — '+r['title']+' ('+r['entity_type']+')'+(' — '+r['email'] if r.get('email') else '') for r in d.get('roles',[])]
    contacts=[v['kind']+': '+v['value'] for v in d.get('contacts',[])]
    errors=list(dict.fromkeys(d.get('crawl',{}).get('errors',[])))
    lines += [f"### {i}. {md(raw.get('name'))}",'',
      f"- Overture category: `{md((raw.get('taxonomy') or {}).get('primary'))}`. Source ID: `{raw['source_id']}`.",
      '- Candidate website: '+joined(urls)+'. Attempted: '+(('yes; the saved connection failure establishes the attempt despite the old zero counter' if raw.get('name')=='Aurea Wirtschaftsdienste' else 'yes') if urls else 'no — source supplied no website')+'.',
      '- Crawl: '+('website pages returned' if site_urls else 'no company-site evidence returned')+'. HTTP/access errors as saved: '+joined(errors)+'. Individual HTTP statuses were not recorded.',
      '- Impressum/legal notice: '+(joined(notice) if notice else 'none collected; no claim about whether a page exists')+'.',
      f"- Extracted legal name/form, as originally stored: **{md(d.get('legal_name'))} / {md(d.get('legal_form'))}**. Registered address: {md(d.get('registered_address'))}.",
      '- Register court/type/number: '+joined([d.get('register_court') or 'unknown',d.get('register_type') or 'unknown',d.get('register_number') or 'unknown'])+'.',
      '- Management/ownership roles: '+joined(roles)+'. Contacts: '+joined(contacts)+'. No direct person email/phone was established.',
      f"- Decisions: geography={d.get('geographic_match')}; identity={d.get('identity_match')}; matched profiles={joined(d.get('profiles',[]))}.",
      f"- Final classification: **{d['outcome']}**. Exact original reasons:",*['  - '+md(reason) for reason in d['reasons']], '']
    if raw['name'].startswith('BGZ'):
        lines += ['The stored `Amtsgericht Berlin, AG` company name/AG form is erroneous: a court abbreviation was misread. `HRB 21 292` was truncated to `21`. `Land Berlin` and `Handwerkskammer Berlin` were incorrectly typed as people. Court-line exclusion, spaced-number parsing and organisation-role typing are fixed; the historical snapshot is not silently rewritten.','']
    if raw['name'].startswith('Jump Parks'):
        lines += ['The directory/brand description did not establish the selected consulting services. A plausible operator name alone would not make this a consulting-company match. No identity threshold was lowered to force acceptance.','']

lines += ['## Root-cause assessment','',
'| Possible cause | Finding |','|---|---|',
'| Overture coverage | Material: 5/10 original candidates lacked URLs; category noise and one closed record. This bounded sample cannot establish how complete Overture is for Berlin. |',
'| Incorrect taxonomy mapping/schema | No evidence of a key/schema error. Official keys, actual v2 taxonomy structs, spatial predicates and saved categories were checked. Provider classifications are candidate hints, not final service evidence. |',
'| Missing websites | Direct cause for five original records; no guessed domains were added. |',
'| Access restrictions/timeouts | Two original attempts failed: robots redirect limit and unreachable network. Public IPv4 preference was already fixed; fail-closed robots and network restrictions remain. |',
'| Impressum discovery | Not the cause for the three originally fetched sites: all yielded legal evidence. Controls exposed a static-homepage legal-link omission and early page-budget reservation that prevented later legal-link discovery. |',
'| HTML extraction | Confirmed: inline elements split names/roles, document-title/comments contaminated identity, and ordinary legal-address paragraphs were ignored as offices. Multiple legal operators were mixed. |',
'| Legal-form/register parsing | Confirmed: court AG false match, spaced HR B/HRB numbers truncated, bare labelled number discarded. Missing register type remains unknown; no HRB is inferred. |',
'| Geography matching | All original candidates passed geography. Controls revealed a CSV false negative when a published business address lacked JSON-LD/address markup. Own legal-business address evidence now matches the imported municipality, with duplicate-name disambiguation. Headquarters and office claims remain separate. |',
'| Profile matching | Confirmed recall and precision issues: service pages lost out to unrelated links/languages; Unicode hyphens and inline layout were missed. Technical advice may now be evidenced in a single bounded service block. Company branding, generic consultation CTAs and the substring “IT” inside “mit” cannot qualify a profile. |',
'| Legitimately insufficient evidence | Still material: unreachable/no-URL/unattempted sites, no published allowed legal identity, suspect/closed source records, ambiguous identity, or absent consulting-service evidence remain review/excluded records. |','',
'## Independent real extraction controls','',
'The four names and homepage URLs were supplied through the authenticated CSV import. No expected legal form, management, address, register facts or qualification was injected. All positive facts came from real permitted website responses through the normal RQ job, Scrapy child, production extractor/qualifier, snapshot and XLSX path. The allowed form was strictly GmbH. The geography was a union of the imported Berlin, Karlsruhe, Gummersbach and Monheim am Rhein municipalities, without supplied coordinates.','',
'Per-run limits: four websites, six accepted HTML pages per site, one request at a time, conservative delay, robots/redirect/DNS checks and deadlines. Several diagnostic repair iterations revisited these same four domains; this was not an expansion to more control companies. All run IDs/counts below are retained for audit.','',
'| Run | Qualified / review / excluded | Websites / pages |','|---|---|---|']
with_reports=[baseline]
for filename in ['control-fixed-attempt1.json','control-fixed-attempt2.json','control-fixed-before-advisory-tightening.json']:
    if (DATA/filename).exists():with_reports.append(read(DATA/filename))
with_reports.append(controls)
seen=set()
for r in with_reports:
    if r['run']['id'] in seen:continue
    seen.add(r['run']['id']);v=r['run']['counters']
    lines.append(f"| `{r['run']['id']}` | {v.get('qualified',0)} / {v.get('needs_review',0)} / {v.get('excluded',0)} | {v.get('websites_attempted',0)} / {v.get('pages',0)} |")
lines+=['','Final control details (company-published facts, not official verification):','',
'| Company | Legal notice | Court / type / number | Published management | Company email / phone | Result |','|---|---|---|---|---|---|']
for r in controls['rows']:
    d=r['data'];generic=[c['value'] for c in d.get('contacts',[]) if c.get('association')=='company']
    email=[c for c in generic if '@' in c][:1];phone=[c for c in generic if '@' not in c][:1]
    lines.append('| '+md(d['legal_name'])+' | '+joined(d.get('legal_notice_urls',[]))+' | '+joined([d.get('register_court'),d.get('register_type'),d.get('register_number')])+' | '+joined(p['name']+' — '+p['title'] for p in d['roles'])+' | '+joined(email+phone)+' | '+r['outcome']+' |')
lines += ['',
'INNOQ’s German and Swiss operator sections are now separated: only the German legal identity, German HRB record and its published management are used for the German company. No Swiss support is implied. Neofonie’s service pages and OPITZ’s explicit service metadata provide direct consulting evidence. INNOQ’s service cards explicitly discuss technical architecture/cloud and advice; inovex’s service card explicitly offers digital strategy advice with digitalisation context. This is not inferred from a generic software-development claim or a free consultation button.','',
'The final precision audit narrowed the advisory rule after the controls; the positive control evidence above meets the tightened rule. The final city run also verifies the later representative-title and bare-register-number fixes on real pages. Control snapshots keep their original extractor version; they were not backfilled.','',
'## Controlled Berlin Overture validation','',
f"Final run: `{city['run']['id']}`. Imported Berlin municipality, one `IT consulting` profile mapped to `it_consultant`; original supported legal-form allowlist. Published STAC release `{city['run']['dataset']['release']}`. Maximum 50 candidates, 20 website attempts, six accepted HTML pages per website. The shared HTTP/HTTPS request budget is at most 24 transport attempts per website (including robots/redirects/retries), hence at most 480 for this run. Browser rendering stayed disabled.",
'',
f"An initial validation run `{before['run']['id']}` reported six qualified records. Evidence audit found weak branding/CTA matches and template-like legal data. The corrected run reuses **exactly the same {len(new_ids)} source IDs**, confirmed by set equality; discovery breadth was not expanded. An intermediate precision pass and the final field-parsing pass are preserved below. These were repeated requests to the bounded set, not a claimed single crawl.",
'','| Run | Qualified / review / excluded | Attempts / sites with pages / pages |','|---|---|---|']
for report in [before,read(DATA/'overture-after-profile-audit.json'),read(DATA/'overture-after-role-audit.json'),city]:
    c=report['run']['counters']
    lines.append(f"| `{report['run']['id']}` | {c.get('qualified',0)} / {c.get('needs_review',0)} / {c.get('excluded',0)} | {c.get('websites_attempted',0)} / {c.get('websites_with_pages',0)} / {c.get('pages',0)} |")
c=city['run']['counters']
missing=sum(not x['raw'].get('websites') for x in candidates['candidates'])
attempted=[r for r in city['rows'] if r['data'].get('crawl',{}).get('request_manifest') or r['data'].get('crawl',{}).get('requests',0)]
returned=[r for r in city['rows'] if r['data'].get('crawl',{}).get('page_count',0)>0]
unattempted=sum(x['data'].get('crawl',{}).get('skip_reason')=='website_limit' for x in city['rows'])
lines+=['',f"Final counters: {c.get('processed')} processed; {missing} no supplied website; {unattempted} skipped at the website-attempt limit; {c.get('websites_attempted',0)-c.get('websites_with_pages',0)} attempted sites returned no usable page; {c.get('requests')} recorded transport attempts; {c.get('pages')} pages. The old `unavailable_or_missing` counter ({c.get('unavailable_or_missing')}) combines unavailable, missing and deliberately unattempted records and must not be read as that many failed websites.",'',
'Discovery metrics: `'+json.dumps(city['run']['dataset'].get('metrics',{}),ensure_ascii=False)+'`. The final query used the regional candidate cache; its stored extraction metrics describe the original cache creation, not a fresh download. Schema/taxonomy/release validation still ran.','',
'| Overture name | Category | Supplied website | Crawl / legal notice | Decision and exact reasons |','|---|---|---|---|---|']
for item in candidates['candidates']:
    raw=item['raw'];d=item['results'][0];crawl=d.get('crawl',{})
    started=bool(crawl.get('request_manifest') or crawl.get('requests',0))
    state='attempted' if started else 'not attempted'
    state+='; '+str(crawl.get('page_count',0))+' pages; notice='+('yes' if d.get('legal_notice_urls') else 'not collected')
    reasons='; '.join(d['reasons']) or 'All required evidence gates passed; manual registry verification remains optional.'
    lines.append('| '+md(raw.get('name'))+' | '+md((raw.get('taxonomy') or {}).get('primary'))+' | '+joined(raw.get('websites') or [])+' | '+md(state)+' | **'+d['outcome']+'**: '+md(reasons)+' |')
lines+=['','### HTTP/access outcomes for every attempted website','',
'HTTP responses are the actual bounded transport trace, including robots and redirects. A robots restriction is distinguished from a missing website and the crawl cap.','',
'| Company | HTTP status counts | Errors / termination | Fetched pages |','|---|---|---|---|']
for r in attempted:
    d=r['data'];crawl=d['crawl'];statuses=Counter(str(x['status']) if x.get('status') is not None else 'network error' for x in crawl.get('request_manifest',[]))
    lines.append('| '+md(d.get('trading_name'))+' | '+md(dict(statuses))+' | '+joined(crawl.get('errors',[]))+' | '+joined(p['url'] for p in crawl.get('page_manifest',[]))+' |')
lines+=['','### Verified positive examples in the city sample','',
'The legal identity and consulting evidence were inspected. “Verified” here means agreement with the collected company-site evidence; it does not mean a Handelsregister check.','',
'| Legal company | Published register details | Published leadership / representation (actual title) | Legal evidence |','|---|---|---|---|']
for r in city['rows']:
    if r['outcome']!='qualified':continue
    d=r['data']
    lines.append('| '+md(d['legal_name'])+' | '+joined([d.get('register_court') or 'unknown court',d.get('register_type') or 'unknown type',d.get('register_number') or 'unknown number'])+' | '+joined(p['name']+' — '+p['title'] for p in d.get('roles',[]))+' | '+joined(d.get('legal_notice_urls',[]))+' |')
lines+=['','Kehrbeck remains a review record despite a published GmbH name and advisory services: the contact/legal source contained an example-like street together with sequential example register/phone values. These facts are flagged as conflicting/uncertain source evidence; no official registry failure or illegality is asserted. A generic CTA is not sufficient consulting evidence, and a firm’s own “Consulting” brand does not independently establish its service profile.','',
'net-brain publishes a register number without an explicit register type. The number is retained while the type remains unknown. Published “Vertreten durch” names are now recorded with that actual representative title; they are not renamed CEO or managing director.','',
'The contact-association audit also caught a compact legal article containing two representatives followed by the company telephone. That number had been assigned to both people. Only explicit person cards can now establish direct work numbers; the central company number remains a company contact. Frozen earlier snapshots retain the originally observed error, while the final run and regression test verify the correction.','',
'## Field availability / missing-field rates','',
'These are populated-field rates, not accuracy probabilities or estimates for every business in Berlin. Unknown is counted as missing. The all-candidate column includes deliberate website-cap skips and no-URL records. The fetched-site column isolates actual extraction opportunity. Ownership/shareholder and named-person direct contacts are optional and do not affect qualification.','',
'Office/location evidence includes Overture place-location claims, even for unattempted/excluded candidates; a populated location is not independent confirmation of an active legal company.','',
'| Field | Final controls | All city records | City records with pages | Qualified city companies |','|---|---|---|---|---|']
fields=[('Legal name',lambda d:bool(d.get('legal_name'))),('Allowed legal form',lambda d:bool(d.get('legal_form'))),('Published legal/business address',lambda d:bool(d.get('registered_address'))),('Office/location evidence',lambda d:bool(d.get('locations'))),('Selected business profile',lambda d:bool(d.get('profiles'))),('Register court',lambda d:bool(d.get('register_court'))),('Register type',lambda d:bool(d.get('register_type'))),('Register number',lambda d:bool(d.get('register_number'))),('Published leadership / representation roles',lambda d:bool(d.get('roles'))),('Owner/shareholder entities',lambda d:any(re.search(r'gesellschafter|shareholder|owner|inhaber',p['title'],re.I) for p in d.get('roles',[]))),('Company email',lambda d:any(v['kind']=='email' and v.get('association')=='company' for v in d.get('contacts',[]))),('Company-site phone',lambda d:any(v['kind']=='phone' and v.get('association')=='company' for v in d.get('contacts',[]))),('Explicitly associated person email',lambda d:any(p.get('email') for p in d.get('roles',[]))),('Explicitly associated person phone',lambda d:any(p.get('phone') for p in d.get('roles',[]))),('Explicit geographic service area',lambda d:bool(d.get('service_areas')))]
groups=[controls['rows'],city['rows'],returned,[r for r in city['rows'] if r['outcome']=='qualified']]
def rate(rows,predicate):
    total=len(rows);present=sum(predicate(r['data']) for r in rows)
    return f'{present}/{total} present; {(total-present)/total:.0%} missing' if total else 'No denominator'
for title,predicate in fields:lines.append('| '+title+' | '+' | '.join(rate(group,predicate) for group in groups)+' |')
lines+=['','## Changes implemented','',
'- Crawl frontier schedules the next best page dynamically, so links found later can take priority. Legal/contact pages are fetched once before service pages; news/training/reference paths and redundant language variants do not consume the first small page budget. One conventional `/impressum` probe is allowed only when a homepage provides no legal link, under the same robots, SSRF, redirect and request limits.',
'- Actual request/page manifests and extractor/crawler versions persist with each result. HTTP/HTTPS share one request/byte budget. Missing websites, source closure, network failure and website-cap skips have distinct reasons.',
'- Visible body blocks preserve inline elements, ignore document-head titles/comments as legal identity, and separate multiple published legal operators. German legal entity selection does not mix Swiss managers/contact details into the German operator.',
'- Complete spaced register values and HR B notation are parsed; explicitly labelled bare numbers remain separate from an unknown type. Court abbreviations do not become company legal forms.',
'- Published legal-business address blocks can establish CSV office evidence, with municipality-name disambiguation. This records company-published addresses, not independent registry verification or nationwide service.',
'- Profile evidence handles typography and explicit technical/advisory terms within a bounded visible service block. Head metadata can support service claims but never supplies a legal company name. Branding, weak CTAs and substring accidents are rejected; source-template conflicts require review.',
'- Organisation shareholders remain organisations; published representative titles and multiple names are preserved without inferring CEO/ownership. Named-looking unassociated business emails are separated from general company email in UI/XLSX. Geographic service areas need explicit area wording; a technical paragraph containing “betreuen” alone is insufficient.',
'- Fresh and cached data use the same qualification function. Old extractor versions are not silently reused after a parser change. Historical run snapshots remain frozen.',
'- Discovery keeps the exact taxonomy/spatial filters and resource limits while prioritising usable supplied websites/source confidence within bounded row groups. It never guesses a domain or rejects a candidate merely for missing GmbH in its display name.',
'- Review cards and company detail show exact reasons as lists, plus crawl errors/visited pages. Plain published office addresses now render in company detail.','',
'## Tests and workbook validation','']
backend=(ROOT/'data'/'discovery-all-tests.log').read_text(errors='replace')
browser=(ROOT/'data'/'discovery-browser-final.log').read_text(errors='replace')
backend_count=re.findall(r'(\d+) passed',backend)
browser_count=re.findall(r'(\d+) passed',browser)
lines += [f"- Backend: **{backend_count[-1] if backend_count else 'not confirmed'} passed**. Includes real PostgreSQL/Valkey/RQ persistence, migrations, snapshots, suppression, cancellation, source parsing, SSRF, qualification and new extraction/frontier/profile precision regressions.",
f"- Browser: **{browser_count[-1] if browser_count else 'not confirmed'} passed**. Login → filters → real job transport → fixture evidence/manual audit → valid XLSX, plus a normal CSV no-website run verifying specific reason text on card and detail. Fixture results are isolated in `companyscout-test`, never substituted for live runs.",
'- Nuxt typecheck and production Docker/Nuxt builds executed successfully; final statuses are recorded in local validation logs. The backend still emits the upstream Starlette/httpx TestClient deprecation warning.',
'- Real control and city workbooks were opened as ZIPs, checked for CRC errors, parsed as worksheet XML, checked for formula injection and matched against stored qualified/review counts:',
'','```json',json.dumps(workbooks,ensure_ascii=False,indent=2),'```','',
'Reproduction (from the repository root, with Docker and the imported geography):','',
'```powershell',
'docker compose up -d --build',
'./scripts/validate-discovery.ps1 -Phase control-baseline',
'./scripts/validate-discovery.ps1 -Phase control-fixed',
'./scripts/validate-discovery.ps1 -Phase overture',
'docker compose run --rm --no-deps -e RUN_INTEGRATION=1 api python -m pytest -q -p no:cacheprovider',
'./scripts/validate-browser.ps1 -Port 3101',
'```','',
'The baseline command now exercises the current parser; historical pre-fix outcomes require the retained snapshots/artifacts, not an unsafe production bypass. Scripts create random temporary validation login credentials in memory. Raw JSON/XLSX/log artifacts live under ignored `data/discovery-validation` and `data/discovery-*.log`; no credentials are written to this report. `inspect-discovery-run.py` is read-only and exports candidate/snapshot diagnostics for a run ID.','',
'## Remaining limitations','',
'- The 50-record set is a capped regional selection, not an exhaustive city census or a random sample. Early row-group selection, missing/provider-stale URLs and provider category noise still limit recall. Prioritising available websites helps a bounded run but makes its missing-URL rate unrepresentative of all Overture records.',
'- Only twenty of the supplied websites were attempted, intentionally. Unattempted records remain reviewable; they are not described as blocked or nonexistent. Robots restrictions, redirects, network/TLS failures and the absence of JavaScript rendering still limit available content.',
'- Deterministic DOM/keyword rules cannot guarantee every management role, direct email, address variant or service speciality from arbitrary layouts. Optional fields remain unknown. Public business-phone values may include central/support numbers; a number is not promoted to a person without explicit context.',
'- Company legal pages are source statements, not independent registry proof. Suspicious or conflicting source content remains visible and requires review. No mailbox probing, guessed emails, automated register queries or marketing-consent inference exists.',
'- BKG VG250 is generalised at 1:250,000. Overture office provenance and registered headquarters stay distinct; a headquarters outside Berlin does not by itself negate an evidenced Berlin branch.',
'- Positive extraction and nonzero city results are demonstrated. This does not establish comprehensive discovery, high yield at scale, production security certification or a substitute for human evidence review.','']
(ROOT/'docs'/'DISCOVERY_VALIDATION.md').write_text('\n'.join(lines),encoding='utf-8')
print(json.dumps({'report':'docs/DISCOVERY_VALIDATION.md','same_candidate_ids':True,'candidates':len(new_ids),'outcomes':Counter(r['outcome'] for r in city['rows']),'workbooks':workbooks},ensure_ascii=False))
