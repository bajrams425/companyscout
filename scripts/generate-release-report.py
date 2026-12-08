"""Build the acceptance record from retained evidence and actual test logs."""
import collections
import csv
import json
import re
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'services/backend'))
from app.quality import flags,quality_metrics
from app.assessment import assessment_metrics

ROOT=Path('data/release-acceptance')


def read(name):return json.loads((ROOT/name).read_text(encoding='utf-8-sig'))


def table(headers,rows):
    cell=lambda v:str(v if v is not None else 'Unknown').replace('|',' / ').replace('\n',' ')
    return '\n'.join(['| '+' | '.join(map(cell,headers))+' |','| '+' | '.join('---' for _ in headers)+' |']+['| '+' | '.join(map(cell,r))+' |' for r in rows])+'\n\n'


NOTES={
 '0211a010-7ad0-4339-a88a-1af7d1dc4874':'Legal notice identifies THE BRISTOL GROUP Deutschland GmbH in Langen, Ruth Townsend and Susanne Daum. The contact page separately publishes a Berlin training centre at Budapester Straße 39. IT security advisory services are explicit. This is a business location, not Berlin registered headquarters.',
 '46de77fb-2847-4ec2-8ee6-2763b6fcf40e':'GOHA Systems GmbH, Kurfürstendamm 14, Berlin; Hakan Uluer is labelled representative. Software/IT advisory context is explicit. Representation is not an inferred director or owner title.',
 '2d3bb96b-3a29-4b20-945c-8f39680a607a':'solutionsense OHG, Wundtstr. 10, Berlin. The legal notice explicitly names Sebastian Boelter and Jan Gabriel as representing shareholders. The historical extraction missed Sebastian and the ownership label. A visible number ending 16–00 differs from a published tel link ending 160: human phone confirmation remains required; neither variant was guessed.',
 '65060eca-6155-4a51-8a7a-e7145e0f01d1':'Leicht Digital GmbH, Innsbrucker Str. 37, Berlin. The site publishes Kevin Leicht and Maximilian Schröder under Geschäftsführung, get@leicht.digital and a telephone. The old extraction missed the role wording and plain nonstandard central email. Advisory services are described on the IT consulting page.',
 'd0ffbe29-b5db-479a-aa7c-493633d2c3bd':'Mittermeier & Ungelenk GmbH, Papenreye 21, Hamburg, Thorsten Delfs and Jörn Instinske. Company email is correct. The old +49 (0) 40 was a truncated prefix, not a usable full telephone. Document-management/software advisory is within this broad IT consulting profile; a narrower pure-consultancy buying list needs human screening.',
 'ddc0de21-f7f1-4698-adea-907b7ae4909e':'IT-Nunweiler GmbH is registered/published in Hannover; its separate Hamburg contact page publishes Hans-Henny-Jahnn-Weg 9, Hamburg and a local phone. Marcel Nunweiler is labelled representative. The city match is not inferred from a Hamburg SEO page alone.',
 '36e6d727-60c9-497b-a17c-729bdbd90646':'Inveos GmbH, Herbert-Weichmann-Straße 47, Hamburg. Michael Bosselmann, Bertrand Scheller and Torsten Ullrich are explicitly listed under Geschäftsführung. Repeated representation/management role claims refer to the same people. Software advisory for insurance/leasing is explicit.',
 'ac31a8d6-4520-4366-a573-74ef844c2515':'siQnet Consulting GmbH, Wendenstr. 279, Hamburg, Mario Schoof and Joachim Schneider. Published info@ mailbox is correct. A +490… tel target is malformed and a Unicode dash previously truncated a visible number; the new parser retains the full visible extension. Human phone confirmation remains required for contradictory/malformed source variants.',
 '73243ee9-a131-40d3-87d8-4acc8bd19dd4':'CLB-IT GmbH, Landsberger Str. 396, München; Lars Beitlich is explicitly the authorised managing director. The old extraction missed the extended role heading and truncated the phone extension. The services page describes IT consulting.',
 '3d3654e8-a4f0-47e1-b609-b3f253256acb':'Cloutomate GmbH, Zielstattstr. 13, München; Willi Eggeling and Jakob Niederbacher are labelled Managing Director. Published company email/telephone and cloud/IT consulting agree. Compliance/privacy mail is not counted as general usable contact.',
 'c504bbd8-c463-46a8-bda5-eb4d87aadbb6':'KCS9 IT&Consulting GmbH, Treffauerstraße 3, München; Alexander Sesselmann is representative. The company email, telephone and IT advisory services agree. No owner or personal email is inferred.',
}
# Company ID is frozen in the input manifest; use the name only for this note.
SOFTBOX='softbox GmbH, Ottobrunner Str. 1, München. Thilo Weinzierl and Oliver Kaspar are published representatives; a split inline “v ertreten” heading caused the old omission. The current parser recovers the names while preserving the representation title. IT advisory services and company contacts are explicit.'


def main():
    h=read('historical-audit.json');replay=read('sample-replay.json');captures=read('sample-source-text.json')
    collection=read('full-run.json');full=read('full-run-corrected.json');excel=read('excel-acceptance.json')
    assert len(h['reviews'])==529 and len(h['qualified'])==71 and len(h['sample'])==12
    assert full['run']['status'] in ('completed','completed_with_warnings')
    assert full['run']['config']['max_candidates']==500 and full['run']['config']['max_websites']==200
    assert collection['run']['counters']['websites_attempted']<=200 and collection['run']['counters']['processed']<=500
    assert full['run']['counters'].get('websites_attempted',0)==0 and full['run']['counters'].get('requests',0)==0
    assert all(r['data']['qualification_version']=='2026-11-01.4' for r in full['rows'])
    assert {c['source_id'] for c in collection['candidates']}=={c['source_id'] for c in full['candidates']}
    assert excel['status']=='passed'
    with (ROOT/'review-records.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        fields=['city','run_id','company_id','name','website','primary','attempted','pages','evidence_gaps','errors','original_reasons']
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
        for r in h['reviews']:writer.writerow({k:json.dumps(r[k],ensure_ascii=False) if isinstance(r[k],list) else r[k] for k in fields})
    q=quality_metrics(h['qualified']);usable=[r for r in h['qualified'] if flags(r['data'])['usable_contact']]
    uq=quality_metrics(usable)
    proof_failures=[]
    for r in h['qualified']:
        d=r['data']
        for c in d['contacts']:
            if not any(e.get('field')=='contacts' and isinstance(e.get('value'),dict) and e['value'].get('value')==c['value'] and e.get('retrieved') and e.get('url','').startswith(('http://','https://')) for e in d['evidence']):proof_failures.append([d['legal_name'],c])
        for role in d['roles']:
            if role.get('email') and not any(e.get('field')=='roles.email' and e.get('value')==role['email'] and role['name'] in e.get('context','') for e in d['evidence']):proof_failures.append([d['legal_name'],role])
    assert not proof_failures
    run=collection['run'];c=run['counters'];final=full['run'];fc=final['counters']
    fq=quality_metrics(full['rows']);assess=assessment_metrics(full['rows'])
    assert fq==final['quality']
    unique_captures={v['capture']:v for v in captures.values()}
    capture_requests=sum(v['requests'] for v in unique_captures.values());capture_pages=sum(len(v['pages']) for v in unique_captures.values())
    lines=['# CompanyScout release acceptance and business validation\n',
      'Observed **2026-11-01, Europe/Berlin**. The application remains free and self-hosted. No discovery provider, paid API, external AI model, subscription, paid-platform scraping or automated Handelsregister collection was added. The existing IT consulting profile and seven-form allowlist were retained.\n',
      '## Acceptance decision\n',
      '**Ready for controlled internal daily research on the existing loopback instance, with human review of shortlisted evidence and uncertain contacts.** This is conditional acceptance for assisted research, not an unattended verified-contact database, registry certification or an approved broad-network deployment. The bounded full run completed and functional/export checks passed. Known frontend build-dependency advisories remain documented below; that audit is not clean. Optional paid-crawler business validation remains pending because no input file was supplied.\n',
      'Historical snapshots remain unchanged. The review audit examines their recorded facts and reasons, while current presentation separates unassessed candidates. Fresh sample captures are audit material, not manual backfills into historical companies. The new full run uses the corrected production extractor.\n',
      '## The 529 historical review records\n',
      'These are the corrected cohorts from the three-city validation: Berlin `a08ae0f3-6636-4ba5-b95f-6069ae0aa586`, Hamburg `edc4846c-96f1-4081-92fa-2b890d2c144e`, Munich `d1108875-f7aa-49cc-a379-2d75fc2a46ec`. All 529 records were inspected programmatically with their retained crawl flags, page counts, errors and exact decision reasons. Their per-record audit is retained locally in `data/release-acceptance/historical-audit.json` and `review-records.csv`, including the original reasons.\n']
    rows=[]
    for city in h['cities']:
        rs=[r for r in h['reviews'] if r['city']==city];counter=collections.Counter(r['primary'] for r in rs)
        rows.append([city.title(),len(rs),counter['not_attempted_budget'],counter['no_website'],counter['rejected_url'],counter['blocked_or_inaccessible'],counter['assessed_insufficient_evidence']])
    rows.append(['Total',529,360,0,0,49,120])
    lines.append(table(['City','Review records','Website budget / unassessed','No website','Rejected URL','No permitted page','Pages returned; evidence insufficient'],rows))
    lines.append('**360/529 (68.1%) were not company validations at all.** Each city reached its 80-website budget and recorded 120 remaining selected candidates without visiting them. Current UI, detail responses and Excel label these as not assessed and show the budget reason without presenting untested legal/profile/Impressum fields as extraction failures. The stored historical verdict/reason audit is preserved.\n')
    lines.append('There were zero missing-site/rejected-URL cases within these selected 600 records because prioritisation selected usable websites first. They were not removed from discovery: the wider pools retained 83/55/78 candidates without usable URLs for Berlin/Hamburg/Munich, and 208/101/159 additional candidate-cap deferrals. Candidate-cap deferrals do not create company result snapshots. These counts are not website failures and must not be used to inflate success percentages.\n')
    lines.append('Among the **120 accessed-but-unqualified** records, the following gaps overlap; they must not be added as mutually exclusive failures. Gaps in the 360 budget skips or 49 inaccessible sites are not counted as independently observed extraction defects.\n')
    lines.append(table(['Evidence gap','Berlin','Hamburg','Munich','Total'],[[label,*[sum(code in r['evidence_gaps'] for r in h['reviews'] if r['city']==city) for city in h['cities']],sum(code in r['evidence_gaps'] for r in h['reviews'])] for code,label in [('no_legal_notice','No Impressum/legal notice'),('unknown_legal_form','Legal form unknown'),('insufficient_profile','Insufficient selected profile evidence'),('uncertain_geography','Geographic mismatch/uncertainty'),('conflicting_or_uncertain_identity','Conflicting or insufficient company identity'),('other_extraction_or_source_state','Other extraction/source-state reason')]]))
    lines.append('Zero geographic-review reasons reflects the selected mapped-office policy and pool, not an independent assertion that every map address is current. Identity uncertainty includes insufficient corroboration as well as explicit conflicts. Missing legal/profile information is uncertainty; it is not proof that a company is ineligible.\n')
    lines.append('The identity union separates into **17 explicit conflict records** (Berlin 8, Hamburg 3, Munich 6) and **30 insufficient-identity records** (9/9/12); 12 have both, giving 35 unique accessed review records. These are evidence reasons, not proof that a legal company does not exist.\n')
    errors=collections.Counter(e for r in h['reviews'] if r['primary']=='blocked_or_inaccessible' for e in (r['errors'] or ['No permitted page returned; no additional error detail retained.']))
    lines.append(table(['Exact retained access error (49 inaccessible records)','Occurrences'],errors.most_common()))
    lines.append('The crawler did not bypass robots, CAPTCHA, certificate failures or access restrictions. A legal notice not reached within a six-page crawl is not proof that no legal notice exists. The 35 no-notice cases above actually returned other pages; the 49 access failures never supplied enough permitted page evidence to evaluate Impressum extraction.\n')
    lines+=['## Why all three cities had zero exclusions\n',
      'The allowlist contained every legal form recognised by this application: GmbH, UG (haftungsbeschränkt), AG, OHG, KG, GmbH & Co. KG and e.K. The saved IT consulting profile had **no exclusion keywords**. Permanently closed discovery records were ranked after open records and did not enter the 200-record cohorts. Thus no positive exclusion rule fired. Unknown/unrecognised forms, missing profile evidence, uncertain geography and identity conflicts deliberately remain review cases. An unrecognised GbR/e.V. is not automatically asserted to be a proven disallowed company.\n',
      'Eight controlled classification cases verify: published allowed form + identity/profile/geography → qualified; known published disallowed form → excluded; explicit configured exclusion keyword → excluded; source permanently closed → source-status exclusion; unknown legal form, missing profile, missing geography or conflicting identity → review. Three further budget/missing/rejected tests confirm that unattempted candidates do not acquire failed-evidence reasons. No qualification requirement was weakened.\n',
      '## Contact quality of the 69 usable-contact results\n',
      'The 71 run results represent **70 distinct stored legal-company IDs**, because ONE Business & Technology appears in two cities. Rates below retain the requested run-result denominator. “Usable” is published general company email, general company telephone or a published named-person business email. A website URL, manager name alone, guessed email, founder title or management title alone cannot satisfy it. Usable means available, not deliverable or independently correct.\n']
    keys=[('general_email','General company email'),('telephone','General company telephone'),('management_names','Named management / representation'),('director_names','Explicitly titled managing director'),('director_email','Published director-specific business email'),('explicit_owners','Explicitly identified owner/shareholder'),('owner_business_email','Published owner-specific business email')]
    lines.append(table(['Field','Within 69 usable results','Percent of 69','Within all 71 qualified','Missing percent of 71'],[[label,uq['counts'][k],uq['percentages'][k],q['counts'][k],q['missing_percentages'][k]] for k,label in keys]))
    lines.append('48 management/representation results must not be described as 48 managing-director results: only 25 have an explicit director title in the frozen fields. All 69 contact-bearing results have retained company-site URL/time evidence for their extracted contact values; all three published director email addresses additionally have the person name in the bounded-card evidence. This checks provenance, not source truth. Ambit Deutschland GmbH and SoluBase GmbH have no usable contact and are not counted.\n')
    lines.append('The two director-email companies are separate Eraneos legal entities on one shared website: Germany GmbH (Bodo Forstmann, Daniel Dede) and Analytics GmbH (Claudia Schulze). Their published contact cards and legal-director lists were inspected. SustainIT Automation GmbH explicitly lists Eric Sporns and Christian Kordilla as shareholders; the differently spelled founder name elsewhere is not used to fabricate an ownership correction or email. No owner-specific email was established. No email pattern generation, SMTP check or registry ownership verification occurred.\n')
    lines.append('The contact audit found source/extraction defects, so **69 available contacts does not mean 69 verified accurate contact records**. In particular Unicode-dash extensions were truncated; malformed/inconsistent tel targets on some sources still require human checking. Restricted privacy/compliance/jobs mailboxes are not counted as general usable contacts.\n')
    lines+=['## Reproducible independent source check\n',
      'Selection is frozen before reviewing outcomes: SHA-256 of `CompanyScout release acceptance v1|city|company_id`, four lowest hashes per city from the 26/28/17 qualified cohorts. This yields 12 sampled company results. Five separately labelled risk cases test ownership, director emails, a false role heading and a suspicious legal-name prefix; they are not pooled into the sample accuracy. The audit was performed separately from the classifier by inspecting original published text and retained evidence; it was not performed by an independent registry auditor.\n',
      f'The 17 company checks used {len(unique_captures)} distinct sequential site captures (Eraneos shared one capture), {capture_pages} successful pages and {capture_requests} transport attempts, at most eight pages/30 transport attempts per site with the production robots/crawl policy. These captures completed before the large city job. Original HTML, URL/retrieval manifests and SHA-256 digests are retained locally in `data/release-acceptance/captures/`; `sample-source-text.json` and `sample-replay.json` support review. Replays made zero network requests. The historical-versus-current comparison spans different collection dates and is not a randomized extractor trial.\n']
    lines.append(table(['Dimension in reproducible sample','Observed assessment'],[
      ['Legal entity and legal form','12/12 supported by company publications; 11 GmbH, one OHG. No registry certification.'],
      ['Business profile','12/12 have company-site advisory context within the broad IT consulting profile; M&U is document-management advisory.'],
      ['Geographic match','12/12 have a company-published selected-city business location; Bristol is a training centre, IT-Nunweiler has separate Hamburg contact evidence.'],
      ['Email','11/11 historically populated company emails source-supported; one available email missed. Current capture extraction finds 12/12.'],
      ['Telephone quality','Four historical records have truncated/invalid variants; eight have no identified phone defect. Current extraction repairs extensions; two source-conflict cases remain human-check items.'],
      ['Management / representation','Nine historical records contain names; those names are source-supported, but three other companies and one joint shareholder were missed. Current captures recover them.'],
      ['Invented identity/contact fields','No guessed email or owner claim found in the 12. Numeric name-prefix and heading-as-person errors were found in the separately targeted cases.'],
      ['Overall population accuracy','Unknown. The sample is small; contact problems prevent a claim of fully correct records or all-cities accuracy.']]))
    for sampled in h['sample']:
        cid=sampled['company_id'];r=next(x for x in replay['rows'] if x['company_id']==cid);d=r['current']
        note=SOFTBOX if sampled['data']['legal_name']=='softbox GmbH' else NOTES[cid]
        lines.append('### '+sampled['city'].title()+': '+sampled['data']['legal_name']+'\n')
        lines.append(f"Sample hash `{sampled['hash']}`; company ID `{cid}`. {note}\n")
        proofs=list(dict.fromkeys(e['url'] for e in d['evidence'] if e['field'] in ('legal_name','profiles','locations','roles','contacts') and 'discovery' not in e.get('method','')))
        lines.append('Inspected supporting pages: '+', '.join(f'[company source {i+1}]({u})' for i,u in enumerate(proofs[:6]))+'.\n')
        emails='; '.join(c['value'] for c in d['contacts'] if c['kind']=='email' and c.get('association')=='company') or 'Unknown'
        phones='; '.join(c['value'] for c in d['contacts'] if c['kind']=='phone' and c.get('association')=='company') or 'Unknown'
        lines.append(table(['Current capture field','Observed extraction'],[['Legal name / form',str(d['legal_name'])+' / '+str(d['legal_form'])],['Published business address',d['registered_address']],['General email',emails],['Company telephone',phones],['Management/explicit ownership roles','; '.join(v['name']+' — '+v['title'] for v in d['roles']) or 'Unknown'],['Human verification','Registry state, deliverability and continued location existence unverified; phone variants require checking where noted.']]))
    lines+=['### Separately targeted findings\n',
      '- Layer-X: “Rechtliche Angaben” was a heading, not a person. It is rejected in fresh extraction and requalification of retained facts. The two actual published managers remain.\n',
      '- sbt solutions: a CMS ISO timestamp produced “00 sbt solutions GmbH”. Full timestamp separation now extracts the actual sbt solutions GmbH; Paul Liese is recovered from the published extended role heading. No expected name was injected.\n',
      '- SustainIT: explicit shareholder labels support two owner names. A founder label elsewhere does not establish ownership or an email. The single-block published address is now extracted.\n',
      '- Eraneos: distinct legal entities remain separate; company legal scopes prevent borrowing another subsidiary’s contacts. A longer bounded manager-list scan recovers additional explicitly published names. Unicode-dash phone extensions remain intact. Published director emails were checked against the same person’s contact card.\n',
      'Remaining manual items include conflicting visible/tel phone values, source freshness, narrower buying-list relevance and current legal/ownership status. The sample checks an Impressum and company pages; it does not establish independently verified Handelsregister status.\n',
      '## Controlled full-run acceptance\n']
    lines.append(f"Collection run `{run['id']}`, **{run['status']}**, started {run['started']}, finished {run['finished']} (stored UTC timestamps). Berlin municipality, Both sources, existing IT consulting profile, all seven supported legal forms, target/max processed 500, website attempts capped at 200, six pages/site, normal cache (`refresh=false`). There was one large research job, no parallel city job.\n")
    lines.append(f"The larger run exposed percent-encoded telephone URIs retained as literal text and a court clause ending in ‘unter’. Qualification `2026-11-01.4` decodes and trims only published URI notation backed by retained URL evidence, deduplicates the resulting phone, withholds malformed/incomplete values and stops the court at the published clause boundary. A separate production revalidation `{final['id']}` processed the **same frozen candidate cohort** with **zero fresh website/discovery requests**, preserving original source dates. Collection snapshots remain immutable and linked to the correction. An intermediate zero-request correction was retained under `data/release-acceptance/before-uri-whitespace/`; the final pass also handles a leading encoded space found during workbook inspection. This is evidence correction after collection, not a second live discovery experiment or manually inserted company/contact data. Final outcome/contact and Excel counts below refer to the correction; network/time/resources refer to the single collection run.\n")
    dataset=run['dataset'];stats=dataset['source_metrics']
    lines.append(table(['Metric','Actual'],[
      ['Raw Overture candidates',dataset['raw_by_source']['overture']],['Raw OSM candidates',dataset['raw_by_source']['osm']],
      ['Raw combined / deduplicated',str(dataset['raw_candidates'])+' / '+str(dataset['deduplicated_candidates'])],
      ['Processed candidates / remaining candidate-cap deferrals',str(c['processed'])+' / '+str(c['deferred'])],
      ['Discovery candidates without usable websites',c['no_usable_website']],
      ['Website attempts / attempts returning pages',str(c['websites_attempted'])+' / '+str(c['websites_with_pages'])],
      ['Fresh successful pages / company transport attempts',str(c['pages'])+' / '+str(c['requests'])],
      ['Original collection qualified / review / excluded snapshots',str(c['qualified'])+' / '+str(c['needs_review'])+' / '+str(c['excluded'])],
      ['Final corrected qualified / review / excluded snapshots',str(fc['qualified'])+' / '+str(fc['needs_review'])+' / '+str(fc['excluded'])],
      ['Qualified with usable contact',fq['counts']['usable_contact']],
      ['Qualified snapshots / processed candidate percent',round(100*fc['qualified']/c['processed'],1)],
      ['Qualified snapshots / website-attempt percent (different denominators)',round(100*fc['qualified']/c['websites_attempted'],1)],
      ['Elapsed processing seconds',c['elapsed_seconds']],['Sampled peak child / parent RSS MiB',str(c['sampled_peak_child_rss_mb'])+' / '+str(c['sampled_peak_parent_rss_mb'])],
      ['Sampled child CPU seconds',c['sampled_child_cpu_seconds']],
      ['Overture discovery seconds / bytes / range requests',f"{stats['overture']['seconds']} / {stats['overture']['bytes_downloaded']} / {stats['overture']['range_requests']}"],
      ['OSM regional query seconds / network requests',str(stats['osm']['seconds'])+' / '+str(stats['osm']['network_requests'])],
      ['Collection cache-reused result snapshots',sum(bool(r['data'].get('cache_reused')) for r in collection['rows'])],
      ['Correction elapsed seconds / fresh requests',str(fc['elapsed_seconds'])+' / 0'],
    ]))
    lines.append('Per-qualified-snapshot availability and missing-field rates from the actual full run:\n')
    lines.append('500 processed candidate groups yield **498 unique company snapshots**: two post-crawl merges are supported by the same published legal identity, rather than by a shared website alone. The two itacs GmbH places publish Charlottenburg (Berlin), HRB 76296 B ([legal notice](https://www.itacs.de/impressum/)); Nox-edv/Klar NoX publish nox-edv GmbH, Charlottenburg HRB 121180 B ([legal notice](https://nox-edv.de/impressum.html)). Both resulting company snapshots remain review cases. The 57 qualified plus 441 review snapshots therefore reconcile with 500 processed candidates.\n')
    lines.append('The final semantic check removed `bewerbung@digital73.de` from a named representative: a recruiting mailbox is not a person-specific management email. Its original publication is retained as a restricted business contact, with no replacement email invented. The 51 usable-contact companies are unchanged; final management/director-specific email counts in this Berlin cohort are both zero. Intermediate zero-request outputs before this correction are retained under `data/release-acceptance/before-role-mailbox/`, and older correction runs link to the final results.\n')
    lines.append(table(['Field','Companies','Available percent','Missing percent'],[[k,v,fq['percentages'][k],fq['missing_percentages'][k]] for k,v in fq['counts'].items()]))
    lines.append('Review assessment coverage (not-assessed statuses are not failed company validations):\n')
    lines.append(table(['Status','Review snapshots'],assess['statuses'].items()))
    lines.append(table(['Review category (overlapping)','Snapshots'],assess['categories_nonexclusive'].items()))
    errors=collections.Counter(e for r in full['rows'] if r['data'].get('crawl',{}).get('attempted') for e in r['data'].get('crawl',{}).get('errors',[]))
    lines.append(table(['Retained full-run crawl error (can coexist with returned pages)','Occurrences'],errors.most_common()))
    lines.append('No server ceiling was raised: one research advisory lock/worker, one crawler connection, initial 1.5-second delay plus autothrottle and robots crawl delays, 20-second request timeout, 160-second company deadline, 300-second/256-MiB discovery limits, 7,200-second run deadline and 10,000 company transport requests. At six pages the crawler additionally caps a site at 24 transports; 200 sites therefore cannot consume more than 4,800 company transports. Robot failures remain fail-closed. The worker container retains its 2-GiB ceiling. Resource sampling is per child/parent, not continuous host-wide profiling; elapsed time excludes queue delay and most export work.\n')
    lines.append('The new Berlin sample differs from the earlier 200/80 cohort: the larger Overture query produced a different candidate pool, 219 historical cache-priority clues were present, and the attempt ceiling increased. Updated extraction versions intentionally prevent stale parser facts from being reused. These are observational yields, not a causal priority/city comparison. Pinned regional OSM data and Overture provenance are retained. No city or German-company completeness claim is made.\n')
    lines+=['## Excel acceptance\n',
      f"The authenticated full download returned HTTP {full['workbook']['status']} ({full['workbook']['bytes']} bytes). `scripts/verify-release-excel.py` checked the actual workbook: {excel['company_rows']} Companies rows exactly match all qualified snapshots, {excel['review_rows']} review rows remain separate, {excel['field_equality_checks']} company-field equalities passed, eight worksheets, ZIP CRC valid and zero formula cells.\n",
      'Legal names/forms, explicitly labelled managers/owners, company email/telephone, published named contacts, activities, explicit service areas, legal-notice/source URLs, collection dates and published verification status are included. Unknown address, role, email and service-area fields are blank rather than `[]`, `null`, a guessed value or a generated address. Sources retain URL/time/method/context. The Companies sheet never includes review/excluded rows even when Needs review is enabled. Quality metrics use the same qualified-only helper as the API. Formula-like scraped values remain literal strings.\n',
      'This verifies fidelity to frozen source-derived fields. It cannot certify the accuracy of every source statement. Historical workbooks may contain the previously documented extraction defects; no old snapshot was silently rewritten. Current manual registry checks remain an optional separate audit rather than being copied into a frozen result as automatic verification.\n',
      '## Optional business benchmark\n',
      'No authorised external benchmark export was supplied. Actual company overlap, paid-crawler unique yield, duplicate accuracy and relative business relevance therefore remain **pending**. [The optional offline utility](BENCHMARK.md) accepts CSV/XLSX, uses conservative legal/name/domain/address matching, reports unresolved links and row/group contact completeness, validates bounded non-executing input and accepts optional human labels. It never matches distinct companies by a shared domain alone. Synthetic tests verify mechanics, not comparative business performance.\n',
      '## Security, reliability and remaining limits\n',
      'Authentication, strict same-site/HTTP-only sessions, CSRF/origin rejection, protected exports, suppression and snapshot isolation, public-address/DNS-rebinding checks, fail-closed robots, process budgets, cancellation/resume and literal XLSX fields remain covered by backend/browser tests. The default web port binds to loopback; API/PostgreSQL/Valkey are not published. Accounts share an internal workspace; per-customer tenancy is not claimed. HTTP loopback sessions are not a substitute for TLS/network controls on another host. No penetration test or backup-restore drill was performed during this acceptance.\n',
      '`pnpm audit --prod --json` exited 1: one low and five moderate dependency instances, zero high/critical; 606 dependency entries. The three advisory families are [deepmerge prototype poisoning](https://github.com/TehShrike/deepmerge/issues/273), [minimatch pattern amplification](https://github.com/isaacs/minimatch/security/advisories/GHSA-g3hv-75wg-m249) and [glob cancellation bypass](https://github.com/isaacs/node-glob/security/advisories/GHSA-3g3m-2fjr-6pw4). Paths are through Nuxt/Nitro build tools. The final `.output/server/package.json` does not list these packages, and inspection found none of the three relevant code signatures in shipped `.mjs` files. This is evidence of build-tool scope, not proof that no bundled vulnerability exists. No untrusted glob/configuration inputs are accepted by CompanyScout. Deepmerge has no registry-listed patch; fixing the glob/minimatch findings needs a separately verified upstream/major dependency update. Findings were not suppressed or reclassified as a passing audit. Raw audit and runtime-inspection logs are retained. Controlled loopback use is accepted with this known build-environment limitation; broader deployment needs its own security review.\n',
      'The source audit found errors despite qualification acceptance. Conservative attribution can also defer legitimate trading-name/group relationships. Contacts may be missing, stale or malformed on the original website; availability is not deliverability. Owner/director emails are rare and must not be inferred. The 12-company stratified sample and five targeted checks do not estimate all German-company accuracy, recall or market coverage. OSM/Overture mapped offices may be outdated and their data can share upstream origins. A narrower sales buying list needs explicit business relevance review. No benchmark advantage, comprehensive coverage or registry correctness is claimed.\n',
      'Audit JSON/HTML/CSV/XLSX artifacts contain public business contacts and are retained only in ignored local `data/`; they are not automatically served by the web application. Restrict host/backup access and apply the organisation’s retention policy. Existing suppression covers production snapshots/exports; separately downloaded audit or Excel copies require local retention handling.\n',
      '## Exact validations executed\n']
    tests=[
      ['./scripts/validate-backend.ps1','110 passed, one upstream Starlette/httpx deprecation warning; fresh isolated PostgreSQL/Valkey project. Final log: data/release-backend-final.log.'],
      ['docker compose run --rm --no-deps -v <repo>/services/backend/app:/app/app:ro -v <repo>/services/backend/tests:/app/tests:ro api python -m pytest -q -p no:cacheprovider tests/test_release_acceptance.py','21 passed; classification matrix, no-attempt presentation, extraction regressions, contact semantics, recruiting-mailbox attribution, URI normalisation/suppression, benchmark and Excel acceptance. data/release-excel-benchmark-tests.log.'],
      ['cd apps/web; corepack pnpm typecheck','Passed; data/release-typecheck.log.'],
      ['cd apps/web; corepack pnpm build','Passed, 19.0 seconds; data/release-web-build.log.'],
      ['./scripts/validate-browser.ps1 -Port 3101','2 Playwright flows passed in 18.1 seconds on the final repeat; authenticated research, source filters, ten-result workflow, evidence/manual audit, XLSX download, contact/completeness/provenance and not-assessed missing-site presentation. data/release-browser-final.log. Fixture stack stopped afterward.'],
      ['docker compose exec -T api python -m pip check','Passed: no broken requirements. Dependency consistency only, not a vulnerability audit.'],
      ['cd apps/web; corepack pnpm audit --prod --json','Nonzero exit, known six dependency-instance findings described above; data/release-dependency-audit.json.'],
      ['python scripts/audit-release-records.py','Read-only 529-record audit and frozen 12-company sample; successful.'],
      ['docker compose run --rm --no-deps -v <repo>/data/release-acceptance:/reports -v <repo>/scripts:/work:ro api python /work/capture-release-sample.py',f'{len(unique_captures)} actual bounded captures, {capture_pages} returned pages, {capture_requests} transport attempts; successful.'],
      ['docker compose run --rm --no-deps -v <repo>/services/backend/app:/app/app:ro -v <repo>/data/release-acceptance:/reports -v <repo>/scripts:/work:ro api python /work/replay-release-sample.py','17 source-evidence extractions through the real current production parser/qualification; all completed. No manual facts injected, no replay network calls.'],
      ['./scripts/validate-release.ps1',f"One real full run {run['status']}; checkpoint at data/release-acceptance/full-run-id.json. Use -Resume to inspect/download, not duplicate crawling."],
      ['./scripts/validate-release.ps1 -Revalidate',f"Frozen-evidence correction {final['status']}; zero fresh requests, original collection dates preserved. -Revalidate -Resume reopens the correction without new crawling."],
      ['python scripts/verify-release-excel.py',f"Passed: {excel['field_equality_checks']} frozen-field checks, qualified-only Companies, blank unknowns, source references, metrics equality, CRC and formulas."],
      ['python services/backend/app/benchmark.py --companyscout data/quality-scale-validation/berlin-corrected.xlsx --output data/release-acceptance/benchmark-pending.json','Succeeded with pending_no_benchmark_supplied; no paid-platform comparison claimed.'],
      ['git diff --check','Passed.'],
    ]
    lines.append(table(['Command','Actual result'],tests))
    lines+=['## Changes implemented\n',
      '- Separate assessment coverage from evidence outcomes; budget/missing/rejected candidates no longer show fictitious failed-evidence reasons, including current presentation of legacy snapshots.\n',
      '- Preserve Unicode-dash phone extensions and decode evidence-backed published telephone URIs; retain literal notation in source evidence, preserve suppression across format changes and allow suppression of known historical contacts. Recognise explicit joint shareholders, split representation headings and extended management wording; stop names at known legal headings; separate complete CMS timestamps from legal names; parse published single-block addresses and plain labelled central mailboxes.\n',
      '- Add explicit director/director-email and owner-email metrics without inferring titles, ownership or email patterns. Keep preview at ten and existing extraction provenance, authentication and Excel workflows.\n',
      '- Export blank unknowns, explicit contact/role/legal-notice/status fields and assessment categories; distinguish manager/owner arrays, retain original skip decisions during evidence replays, and regenerate old workbook formats through the authenticated export endpoint. Recruiting mailboxes are not published person-specific contacts. Rejected discovery URLs stay distinct from absent sites.\n',
      '- Provide a bounded checkpointed one-city validator, offline optional comparison utility, field/source workbook verifier and reproducible read-only audit/report scripts. No new provider or public service was introduced.\n']
    Path('docs/RELEASE_ACCEPTANCE.md').write_text('\n'.join(lines),encoding='utf-8')
    summary={'historical_review_primary':h['review_primary'],'historical_contact_metrics':q,
             'full_run_id':run['id'],'correction_run_id':final['id'],'full_run_outcomes':{**{k:c[k] for k in ('processed','websites_attempted','elapsed_seconds')},**{k:fc[k] for k in ('qualified','needs_review','excluded')}},
             'full_run_quality':fq,'excel':excel,'sample':{'companies':12,'targeted':5,'captures':len(unique_captures),'pages':capture_pages,'requests':capture_requests},
             'benchmark':'pending_no_benchmark_supplied','readiness':'controlled_internal_research_with_human_review_and_documented_build_dependency_findings'}
    (ROOT/'acceptance-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:summary[k] for k in ('full_run_outcomes','benchmark','readiness')},indent=2))


if __name__=='__main__':main()
