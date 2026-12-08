"""Offline, optional CSV/XLSX comparison. No network or paid-platform client.

python -m app.benchmark --companyscout local.xlsx --benchmark other.csv --output comparison.json
Matching is deliberately conservative. Machine agreement is not accuracy.
"""
import argparse
import csv
import hashlib
import io
import json
import re
import unicodedata
import zipfile
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

MAX_FILE=20*1024**2
MAX_TOTAL_ROWS=100000
MAX_COMPARISON_PAIRS=100000
NS={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
ALIASES={
    'company_id':['Company ID','Unternehmens-ID','company_id'],
    'name':['Legal name','legal_name','Company legal name','Firma','Firmenname','Unternehmen','Company name','Company','Name'],
    'domain':['Website','Webseite','Homepage','URL','Domain'],
    'court':['Register court','Registergericht','Amtsgericht','court'],
    'reg_type':['Register type','Registerart','reg_type'],
    'reg_number':['Register number','Registernummer','Handelsregisternummer','reg_number'],
    'email':['Company email','General email','E-Mail','Email'],
    'phone':['Company phone','Telephone','Telefon','Phone'],
    'management':['Management (actual titles)','Managing directors (explicit title)','Geschäftsführer','Management'],
    'person_email':['Director email (published)','Other management contacts','Person email','Geschäftsführer E-Mail'],
    'owner':['Owner / shareholder entities','Owner','Inhaber','Gesellschafter'],
    'profile':['Business profiles','Services / specialities','Business activities','Branche','Tätigkeit'],
    'address':['Registered address','Anschrift','Address'],
    'source':['Source URLs','Impressum URLs','Source URL'],
    'collected':['Collected at','Collection date','Erfasst am'],
    'verification':['Registration evidence status','Verification status'],
}


def norm(value):
    return ' '.join(re.sub(r'[^\w]+',' ',unicodedata.normalize('NFKC',str(value or '')).casefold()).split())


def domain(value):
    try:
        u=urlsplit(value if '://' in value else 'https://'+value)
        if u.scheme not in ('http','https') or u.username or u.password:return ''
        host=(u.hostname or '').lower().rstrip('.').removeprefix('www.')
        return host.encode('idna').decode() if '.' in host else ''
    except (ValueError,UnicodeError):return ''


def read_table(path, sheet=None):
    path=Path(path)
    if path.stat().st_size>MAX_FILE:raise ValueError('Input exceeds the 20 MiB file limit.')
    formula_count=0
    if path.suffix.lower()=='.csv':
        text=path.read_text(encoding='utf-8-sig')
        try:dialect=csv.Sniffer().sniff(text[:10000],delimiters=',;\t')
        except csv.Error:dialect=csv.excel
        rows=list(csv.reader(io.StringIO(text),dialect))
        formula_count=sum(v.lstrip().startswith('=') for r in rows for v in r)
    elif path.suffix.lower()=='.xlsx':
        with zipfile.ZipFile(path) as z:
            infos=z.infolist()
            if len(infos)>200 or sum(i.file_size for i in infos)>64*1024**2:raise ValueError('Workbook exceeds safe expanded-size limits.')
            strings=[]
            if 'xl/sharedStrings.xml' in z.namelist():
                strings=[''.join(si.itertext()) for si in ET.fromstring(z.read('xl/sharedStrings.xml'))]
            wb=ET.fromstring(z.read('xl/workbook.xml'))
            sheets=wb.find('s:sheets',NS)
            chosen=next((s for s in sheets if s.attrib['name']==(sheet or 'Companies')),None)
            if chosen is None:
                if sheet:raise ValueError('Requested worksheet is absent.')
                chosen=list(sheets)[0]
            rid=chosen.attrib['{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id']
            rels=ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
            target=next(r.attrib['Target'] for r in rels if r.attrib['Id']==rid)
            member=target.lstrip('/') if target.startswith('/') else 'xl/'+target
            if '..' in member.split('/'):raise ValueError('Unsafe worksheet member.')
            rows=[]
            for row in ET.fromstring(z.read(member)).findall('s:sheetData/s:row',NS):
                values=[]
                for c in row:
                    col=re.match('[A-Z]+',c.attrib['r']).group();index=0
                    for char in col:index=index*26+ord(char)-64
                    while len(values)<index:values.append('')
                    if c.find('s:f',NS) is not None:formula_count+=1;continue
                    raw=c.findtext('s:v',default='',namespaces=NS)
                    if c.attrib.get('t')=='s':raw=strings[int(raw)]
                    elif c.attrib.get('t')=='inlineStr':raw=''.join(c.find('s:is',NS).itertext())
                    values[index-1]=raw
                rows.append(values)
    else:raise ValueError('Only UTF-8 CSV and XLSX are supported.')
    if not rows or len(rows)>10001:raise ValueError('Input must contain a header and at most 10,000 data rows.')
    headers=rows[0]
    if len(headers)>100 or len(set(norm(h) for h in headers))!=len(headers):raise ValueError('Duplicate or excessive column headers.')
    result=[dict(zip(headers,r+['']*max(0,len(headers)-len(r)))) for r in rows[1:] if any(r)]
    return result,{'rows':len(result),'columns':headers,'formula_cells_ignored_or_flagged':formula_count,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}


def records(rows, mapping=None):
    result=[]
    for i,row in enumerate(rows,2):
        keyed={norm(k):v.strip() for k,v in row.items()}
        values={field:next((keyed[norm(a)] for a in ([mapping[field]] if mapping and field in mapping else aliases) if keyed.get(norm(a))), '') for field,aliases in ALIASES.items()}
        if not values['name']:raise ValueError(f'Row {i}: no company name column/value. Provide an explicit --mapping JSON.')
        values['row']=i;values['domain']=domain(values['domain'])
        result.append(values)
    return result


def registry(r):
    return tuple(norm(r.get(k)) for k in ('court','reg_type','reg_number'))


def benchmark_identity(data):
    """Retained identity projection; does not verify the register or rewrite facts."""
    address=data.get('registered_address')
    return {'name':data.get('legal_name') or '', 'domain':domain(data.get('website') or ''),
            'address':json.dumps(address,ensure_ascii=False,sort_keys=True,separators=(',',':')) if isinstance(address,(dict,list)) else str(address or ''),
            'court':data.get('register_court') or '', 'reg_type':data.get('register_type') or '', 'reg_number':data.get('register_number') or ''}


def benchmark_identity_corroborated(data):
    """Strict national target-count predicate, separate from qualification.

    Caller must additionally require assessment(data).status == 'assessed'.
    Contact-only conflicts do not erase an otherwise supported company identity.
    Every other/unknown conflict withholds this conservative target count.
    """
    identity=benchmark_identity(data)
    conflicts=data.get('conflicts') or []
    identity_conflict=any(not isinstance(c,dict) or not str(c.get('field','')).startswith(('contacts.','roles.email','roles.phone')) for c in conflicts)
    strong=all(registry(identity)) or all(identity.get(k) for k in ('name','domain','address'))
    legal_form=norm(data.get('legal_form'))
    return bool(data.get('identity_match') is True and norm(data.get('legal_name')) and legal_form not in ('','unknown','unbekannt','none','null') and strong and not identity_conflict)


def same_benchmark_company(a,b):
    """Pairwise strong grouping for measured national target companies."""
    ar,br=registry(a),registry(b)
    if all(ar) and all(br):return ar==br
    if ar[2] and br[2] and ar[2]!=br[2]:return False
    return bool(norm(a['name']) and norm(a['name'])==norm(b['name']) and a.get('domain') and a['domain']==b.get('domain')
                and norm(a.get('address')) and norm(a['address'])==norm(b.get('address')))


def relation(a,b):
    ar,br=registry(a),registry(b)
    if all(ar) and all(br):return 'match_register' if ar==br else 'conflicting_register'
    # A differing register number is a conflict even if one court is absent.
    if ar[2] and br[2] and ar[2]!=br[2]:return 'conflicting_register'
    same=norm(a['name'])==norm(b['name'])
    if same and a['domain'] and a['domain']==b['domain']:return 'match_name_domain'
    if same and a.get('address') and norm(a['address'])==norm(b.get('address')):return 'match_name_address'
    if same or (a['domain'] and a['domain']==b['domain']):return 'human_review'
    return None


def duplicates(rows):
    # Pairwise agreement avoids transitive bridges through a shared website.
    groups=[];index=defaultdict(set);comparisons=0
    for r in rows:
        keys=_identity_keys(r)
        possible=sorted(set().union(*(index[k] for k in keys))) if keys else []
        chosen=None
        for i in possible:
            comparisons+=len(groups[i])
            if comparisons>MAX_COMPARISON_PAIRS:raise ValueError('Duplicate comparison exceeds the100,000pair limit; deduplicate or partition the source input first.')
            if all((relation(r,v) or '').startswith('match_') for v in groups[i]):chosen=i;break
        if chosen is None:chosen=len(groups);groups.append([r])
        else:groups[chosen].append(r)
        for key in keys:index[key].add(chosen)
    return groups


def _identity_keys(row):
    """Candidate links only; a key is never itself a company-match decision."""
    keys=[]
    if norm(row.get('name')):keys.append(('name',norm(row['name'])))
    if row.get('domain'):keys.append(('domain',row['domain']))
    if all(registry(row)):keys.append(('registry',registry(row)))
    return keys


def _candidate_pairs(left,right):
    # Avoid an unrelated-register Cartesian product at national scale. Conflicting
    # registers still block every potentially linked name/domain/registry pair.
    index=defaultdict(set);count=0
    for i,row in enumerate(right):
        for key in _identity_keys(row):index[key].add(i)
    for a in left:
        keys=_identity_keys(a)
        possible=sorted(set().union(*(index[k] for k in keys))) if keys else []
        for i in possible:
            count+=1
            if count>MAX_COMPARISON_PAIRS:
                raise ValueError('Comparison exceeds the100,000candidate-pair limit; partition the input or resolve a shared-domain/name ambiguity first.')
            yield a,right[i]


def completeness(rows, grouped=False):
    fields=('email','phone','management','person_email','owner','profile','source','collected','verification')
    def available(r,k):
        value=r.get(k,'')
        if value.lower() in ('','unknown','unbekannt','n/a','none','null','[]','{}'):return False
        if k in ('email','person_email'):return bool(re.search(r'[^\s@";]+@[^\s@";]+\.[^\s@";]+',value))
        if k=='phone':return 7<=len(re.sub(r'\D','',value))<=15
        return True
    groups=rows if grouped else [[r] for r in rows]
    return {k:{'groups_with_field' if grouped else 'rows_with_field':sum(any(available(r,k) for r in g) for g in groups),
               'percent':round(100*sum(any(available(r,k) for r in g) for g in groups)/len(groups),1) if groups else None} for k in fields}


def compare(left,right):
    lg,rg=duplicates(left),duplicates(right);l=[g[0] for g in lg];r=[g[0] for g in rg]
    if sum(len(g)*(len(g)-1)//2 for g in [*lg,*rg])>MAX_COMPARISON_PAIRS:
        raise ValueError('Duplicate-review output exceeds the100,000pair limit; partition or pre-deduplicate the input.')
    pairs=[];pending=[]
    for a,b in _candidate_pairs(l,r):
        state=relation(a,b)
        item={'companyscout_row':a['row'],'benchmark_row':b['row'],'companyscout_name':a['name'],'benchmark_name':b['name'],'decision':state,'human_verdict':''}
        if state and state.startswith('match_'):pairs.append(item)
        elif state:pending.append(item)
    lc=Counter(p['companyscout_row'] for p in pairs);rc=Counter(p['benchmark_row'] for p in pairs)
    ambiguous=[p for p in pairs if lc[p['companyscout_row']]>1 or rc[p['benchmark_row']]>1]
    matched=[p for p in pairs if lc[p['companyscout_row']]==1 and rc[p['benchmark_row']]==1]
    li={p['companyscout_row'] for p in matched};ri={p['benchmark_row'] for p in matched}
    return {'status':'comparison_completed_accuracy_pending_human_labels','overlap':len(matched),
        'companyscout':{'rows':len(left),'conservative_unique_groups':len(l),'unmatched_groups':len(l)-len(li),'completeness':completeness(left),'unique_group_completeness':completeness(lg,grouped=True),'duplicate_groups':[[x['row'] for x in g] for g in lg if len(g)>1]},
        'benchmark':{'rows':len(right),'conservative_unique_groups':len(r),'unmatched_groups':len(r)-len(ri),'completeness':completeness(right),'unique_group_completeness':completeness(rg,grouped=True),'duplicate_groups':[[x['row'] for x in g] for g in rg if len(g)>1]},
        'matched':matched,'requires_human_matching_review':pending+ambiguous,
        'unique_to_companyscout_unmatched':[a for a in l if a['row'] not in li],
        'unique_to_benchmark_unmatched':[b for b in r if b['row'] not in ri],
        'matching_accuracy':None,'duplicate_accuracy':None,'business_profile_accuracy':None,
        'profile_review':[{'side':side,'row':a['row'],'name':a['name'],'reported_profile':a['profile'],'human_relevant_verdict':''} for side,rows in [('companyscout',l),('benchmark',r)] for a in rows],
        'duplicate_review':[{'side':side,'first_row':g[i]['row'],'second_row':g[j]['row'],'human_same_entity_verdict':''} for side,groups in [('companyscout',lg),('benchmark',rg)] for g in groups for i in range(len(g)) for j in range(i+1,len(g))],
        'limits':['Unmatched means no strong link established; it does not prove a new legal company.',
                  'Shared domain alone never merges or matches legal companies. Ambiguous links require review.',
                  'Only shared normalized name/domain or complete registry identity creates a candidate link; unrelated register numbers do not create a review pair.',
                  'Contact completeness measures reported populated fields, not source accuracy or deliverability.',
                  'Matching, duplicate and business relevance accuracy require human labels against original sources. No registry verification is performed.']}


def judgments(result,labels):
    """Optional human labels measure reviewed predictions, never auto-accuracy."""
    if not isinstance(labels,list):raise ValueError('Judgments must be a JSON list.')
    matches={(p['companyscout_row'],p['benchmark_row']) for p in result['matched']}
    duplicates={(p['side'],p['first_row'],p['second_row']) for p in result['duplicate_review']}
    profiles={(p['side'],p['row']) for p in result['profile_review']}
    groups={'match':[],'duplicate':[],'profile':[]};seen=set()
    for label in labels:
        kind=label.get('kind');correct=label.get('correct')
        if kind not in groups or type(correct) is not bool:raise ValueError('Judgments need kind match/duplicate/profile and boolean correct.')
        if kind=='match':key=(label.get('left_row'),label.get('right_row'));valid=key in matches
        elif kind=='duplicate':key=(label.get('side'),label.get('first_row'),label.get('second_row'));valid=key in duplicates
        else:key=(label.get('side'),label.get('row'));valid=key in profiles
        if not valid or (kind,key) in seen:raise ValueError('Judgment is duplicated or does not refer to a reported prediction/row.')
        seen.add((kind,key));groups[kind].append(correct)
    for kind,field in [('match','matching_accuracy'),('duplicate','duplicate_accuracy'),('profile','business_profile_accuracy')]:
        values=groups[kind]
        result[field]={'reviewed':len(values),'supported':sum(values),'percent':round(100*sum(values)/len(values),1),
                       'definition':'Precision/relevance in the human-reviewed subset only; recall and unreviewed predictions remain unknown.'} if values else None
    result['human_judgments']=labels
    return result


PERSON_ALIASES={
    'person_name':['Person name','Person','Entity / name','Full name','Contact name','Kontaktname','person_name','name'],
    'first_name':['First name','Vorname'], 'last_name':['Last name','Surname','Nachname'],
    'person_id':['Person ID','Personen-ID','person_id'],
    'title':['Published role','Actual role / association','Position','Job title','Title','title','published_position'],
    'individual_email':['Individual email','Individual work email','Person email','E-Mail','Email','email','individual_email'],
    'email_classification':['Email classification','E-Mail verification classification','email_classification'],
    'email_source_url':['Individual email source URL','Quelle - E-Mail','Email source URL','email_source_url'],
    'email_collected':['Email collected at','Email source date','email_collected'],
    'generate':['Generate','generate'], 'origin':['Email origin','origin'],
    'provider_validation':['Provider validation','Email validation','Validation status','Email status','provider_validation'],
    'identified':['Identified decision-maker','Erkannte Entscheidungsperson','is_decision_maker'],
    'relevant':['Relevant decision-maker','Relevante Entscheidungsperson','is_relevant_decision_maker'],
    'entity_type':['Entity type','entity_type'],
}
GENERIC_EMAIL=re.compile(r'^(?:info|kontakt|contact|office|hello|hallo|mail|email|e-mail|service|support|sales|vertrieb|marketing|team|zentrale|buchhaltung|datenschutz|privacy|jobs|karriere|bewerbung|recruiting|presse|press|projects?|management)(?:[._+\-]|@)',re.I)
EMAIL_VALUE=re.compile(r'(?<![\w.+\-])[\w.!#$%&\x27*+/=?^`{|}~\-]+@[a-z0-9](?:[a-z0-9.\-]*[a-z0-9])?\.[a-z]{2,63}(?![\w.\-])',re.I)


def _truth(value):
    value=str('' if value is None else value).strip().casefold()
    return True if value in ('true','1','yes','ja') else False if value in ('false','0','no','nein') else None


def _person_name(value):
    # No initial expansion, guessed middle names or accent transliteration.
    tokens=norm(value).split()
    while tokens and tokens[0] in ('dr','prof','professor','dipl','herr','frau'):tokens.pop(0)
    return ' '.join(tokens)


def _http_reference(value):
    try:
        parsed=urlsplit(str(value or ''))
        return parsed.scheme in ('https','http') and bool(parsed.hostname) and not parsed.username and not parsed.password
    except ValueError:return False


def _source_date(value):
    try:return bool(re.match(r'^\d{4}-\d{2}-\d{2}(?:T|$)',value) and datetime.fromisoformat(value.replace('Z','+00:00')))
    except (TypeError,ValueError):return False


def person_records(rows, companies, mapping=None, *, provider=False):
    """Read reported rows; never promote provider validation to publication.

    Company IDs are local join keys only. Cross-system identity still uses the
    conservative company matcher. Missing individual-email provenance is unknown.
    """
    by_id=defaultdict(list);company_index=defaultdict(set)
    for company in companies:
        if company.get('company_id'):by_id[company['company_id']].append(company)
    for i,company in enumerate(companies):
        for key in _identity_keys(company):company_index[key].add(i)
    result=[]
    for number,row in enumerate(rows,2):
        keyed={norm(k):str('' if v is None else v).strip() for k,v in row.items()}
        def get(field,aliases):
            names=[mapping[field]] if mapping and field in mapping else aliases
            return next((keyed[norm(a)] for a in names if keyed.get(norm(a))),'')
        values={field:get(field,aliases) for field,aliases in PERSON_ALIASES.items()}
        if values['entity_type'] and values['entity_type'].casefold() not in ('person','individual','mensch'):continue
        values['person_name']=values['person_name'] or ' '.join(filter(None,[values['first_name'],values['last_name']]))
        if not values['person_name']:continue
        if len(_person_name(values['person_name']).split())<2:
            raise ValueError(f'Person row {number}: a complete published person name is required; initials are not expanded.')
        company_id=get('company_id',ALIASES['company_id'])
        possible=by_id.get(company_id,[]) if company_id else []
        if len(possible)==1:company=possible[0]
        elif possible:
            # Duplicate source-company rows may be used only if pairwise proved.
            if all((relation(possible[0],p) or '').startswith('match_') for p in possible[1:]):company=possible[0]
            else:raise ValueError(f'Person row {number}: ambiguous company ID.')
        else:
            source={field:get(field,aliases) for field,aliases in ALIASES.items()}
            if not source['name']:raise ValueError(f'Person row {number}: company legal name or a locally linked Company ID is required.')
            source['domain']=domain(source['domain'])
            keys=_identity_keys(source)
            indices=set().union(*(company_index[k] for k in keys)) if keys else set()
            possible=[companies[i] for i in sorted(indices) if (relation(source,companies[i]) or '').startswith('match_')]
            if len(possible)>1 and all((relation(possible[0],p) or '').startswith('match_') for p in possible[1:]):possible=possible[:1]
            if len(possible)!=1:raise ValueError(f'Person row {number}: company identity cannot be joined unambiguously; provide an explicit local Company ID.')
            company=possible[0]
        emails=list(dict.fromkeys(e.casefold() for e in EMAIL_VALUE.findall(values['individual_email'])))
        personal=[e for e in emails if not GENERIC_EMAIL.match(e)]
        generated=_truth(values['generate']) is True or values['origin'] in ('generated_pattern','generated_unverified')
        classification=values['email_classification']
        published=(not provider and not generated and bool(personal) and classification=='publicly_attributed_work_email'
                   and _http_reference(values['email_source_url']) and _source_date(values['email_collected']))
        status='published' if published else 'generated_unverified' if personal and generated else 'provider_reported' if provider and personal else 'uncertain' if personal else 'not_found'
        result.append({**values,'row':number,'company':company,'name_key':_person_name(values['person_name']),
                       'emails':personal,'generic_email_values':len(emails)-len(personal),'email_state':status,
                       'identified':_truth(values['identified']),'relevant':_truth(values['relevant']),
                       'independently_verified_deliverability':None})
    return result


def _person_support(a,b):
    # Suggestions do not establish a matching identity. An equal full title is a
    # corroborator, not independent proof of current employment or authority.
    published_a=set(a['emails']) if a['email_state'] in ('published','provider_reported') else set()
    published_b=set(b['emails']) if b['email_state'] in ('published','provider_reported') else set()
    if published_a.intersection(published_b):return 'match_company_full_name_reported_email'
    if norm(a['title']) and norm(a['title'])==norm(b['title']):return 'match_company_full_name_exact_role'
    return None


def _unique_people(rows):
    groups=[];index=defaultdict(list);review=[]
    for row in rows:
        key=(row['company']['row'],row['name_key'])
        possible=index[key]
        chosen=next((i for i in possible if all(_person_support(row,p) for p in groups[i])),None)
        if chosen is None:
            if possible:review.append({'row':row['row'],'same_name_rows':[groups[i][0]['row'] for i in possible],'reason':'Same full name in one company without unambiguous shared role/email; not merged.'})
            chosen=len(groups);groups.append([row]);index[key].append(chosen)
        else:groups[chosen].append(row)
    return groups,review


def _person_coverage(groups, provider=False):
    def has(group,status):return any(p['email_state']==status for p in group)
    count=len(groups)
    pub=sum(has(g,'published') for g in groups)
    gen=sum(not has(g,'published') and has(g,'generated_unverified') for g in groups)
    uncertain=sum(not has(g,'published') and not has(g,'generated_unverified') and has(g,'uncertain') for g in groups)
    reported=sum(has(g,'provider_reported') for g in groups)
    return {'unique_person_company_groups':count,'reported_identified_decision_makers':sum(any(p['identified'] is True for p in g) for g in groups),
            'reported_relevant_decision_makers':sum(any(p['relevant'] is True for p in g) for g in groups),
            'published_individual_email_people':pub,'generated_unverified_people':gen,'uncertain_individual_email_people':uncertain,
            'provider_reported_individual_email_people':reported,'without_individual_email_people':count-pub-gen-uncertain-reported,
            'published_individual_email_percent':round(100*pub/count,2) if count and not provider else None,
            'generated_unverified_percent':round(100*gen/count,2) if count else None,
            'published_or_suggested_unverified_percent':round(100*(pub+gen)/count,2) if count and not provider else None,
            'provider_reported_individual_email_percent':round(100*reported/count,2) if count and provider else None,
            'denominator':'Conservative unique person-company groups in this explicitly supplied cohort; not all employees or independent employment verification.',
            'independently_verified_deliverability':None}


def compare_people(left_companies,right_companies,left_people,right_people):
    company_result=compare(left_companies,right_companies)
    links={p['companyscout_row']:p['benchmark_row'] for p in company_result['matched']}
    lg,ld=_unique_people(left_people);rg,rd=_unique_people(right_people)
    right_index=defaultdict(list)
    for i,g in enumerate(rg):right_index[(g[0]['company']['row'],g[0]['name_key'])].append(i)
    pairs=[];review=[]
    for i,group in enumerate(lg):
        company=links.get(group[0]['company']['row'])
        if company is None:continue
        for j in right_index.get((company,group[0]['name_key']),[]):
            support=next((_person_support(a,b) for a in group for b in rg[j] if _person_support(a,b)),None)
            item={'companyscout_row':group[0]['row'],'benchmark_row':rg[j][0]['row'],'companyscout_person':group[0]['person_name'],
                  'benchmark_person':rg[j][0]['person_name'],'companyscout_company_row':group[0]['company']['row'],
                  'benchmark_company_row':company,'decision':support or 'human_review_same_name_no_support','_left_group':i,'_right_group':j}
            (pairs if support else review).append(item)
    lc=Counter(p['_left_group'] for p in pairs);rc=Counter(p['_right_group'] for p in pairs)
    matched=[p for p in pairs if lc[p['_left_group']]==1 and rc[p['_right_group']]==1]
    review.extend(p for p in pairs if lc[p['_left_group']]!=1 or rc[p['_right_group']]!=1)
    matched_l=[lg[p['_left_group']] for p in matched];matched_r=[rg[p['_right_group']] for p in matched]
    left_metrics=_person_coverage(matched_l);right_metrics=_person_coverage(matched_r,True)
    for p in [*matched,*review]:
        p.pop('_left_group',None);p.pop('_right_group',None)
    return {'status':'matched_person_comparison_completed_accuracy_pending_human_review','company_overlap':company_result['overlap'],
            'matched_people':len(matched),'companyscout_all_supplied_people':_person_coverage(lg),
            'provider_all_supplied_people':_person_coverage(rg,True),'matched_cohort':{'companyscout':left_metrics,'provider':right_metrics},
            'matched':matched,'requires_human_matching_review':review,'within_input_same_name_review':{'companyscout':ld,'provider':rd},
            'provider_validation_claims':dict(Counter(p['provider_validation'] or 'not supplied' for p in right_people)),
            'matching_accuracy':None,'independently_verified_deliverability':None,
            'reported_paid_coverage':{'percent':59.9,'company_volume':44825,'status':'user_reported_unconfirmed_denominator_not_independently_audited'},
            'limits':['Matching requires an unambiguous conservative company link, exact normalized full person name and an equal exact role or reported non-generated email.',
                      'Same names without a corroborator and ambiguous multiple matches remain review; initials are never expanded.',
                      'Provider validation is only the imported provider claim; it is not publication, registry verification, consent or independently verified delivery.',
                      'CompanyScout publication requires an explicit individual-publication classification, non-generic address, HTTP source and supplied source date.',
                      'Generated addresses cannot corroborate identity; multiple addresses for one grouped person do not increase covered-person counts.',
                      'The reported59.9% provider objective has an unconfirmed denominator; unmatched populations are not equivalent performance.']}


def read_tables(paths,sheet=None):
    rows=[];metadata=[]
    for value in paths:
        part,meta=read_table(value,sheet)
        if len(rows)+len(part)>MAX_TOTAL_ROWS:raise ValueError('Combined inputs exceed the100,000row limit per side; partition the cohort.')
        # Keep an explicit source row; global row numbers remain unique for joins
        # and human labels across multiple safely bounded input files.
        start=len(rows)
        rows.extend(part);metadata.append({**meta,'file':str(Path(value)),'global_first_row':start+2,'global_last_row':len(rows)+1})
    return rows,metadata


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--companyscout',required=True);p.add_argument('--benchmark');p.add_argument('--output',required=True)
    p.add_argument('--benchmark-sheet');p.add_argument('--mapping',help='JSON object mapping canonical field names to benchmark headers')
    p.add_argument('--companyscout-more',nargs='*',default=[],help='Additional company table parts, each within existing file/row limits')
    p.add_argument('--benchmark-more',nargs='*',default=[])
    p.add_argument('--companyscout-persons',nargs='+',help='Optional CompanyScout person CSV/XLSX parts')
    p.add_argument('--benchmark-persons',nargs='+',help='Optional authorised provider person CSV/XLSX parts')
    p.add_argument('--companyscout-person-sheet',default='Kontakte');p.add_argument('--benchmark-person-sheet')
    p.add_argument('--person-mapping',help='Optional JSON mapping canonical provider person fields to exact headers')
    p.add_argument('--judgments',help='Optional JSON human labels for reported match/duplicate/profile rows')
    args=p.parse_args()
    inputs=[args.companyscout,*args.companyscout_more,*args.benchmark_more,*(args.companyscout_persons or []),*(args.benchmark_persons or [])]
    inputs.extend(v for v in (args.benchmark,args.mapping,args.person_mapping,args.judgments) if v)
    if Path(args.output).resolve() in {Path(v).resolve() for v in inputs}:raise ValueError('Comparison output must never overwrite an input/reference file.')
    left,lmeta=read_tables([args.companyscout,*args.companyscout_more],'Companies' if Path(args.companyscout).suffix.lower()=='.xlsx' else None)
    lmeta=lmeta[0] if len(lmeta)==1 else lmeta
    if args.benchmark:
        right,rmeta=read_tables([args.benchmark,*args.benchmark_more],args.benchmark_sheet)
        rmeta=rmeta[0] if len(rmeta)==1 else rmeta
        mapping=json.loads(Path(args.mapping).read_text()) if args.mapping else None
        result={**compare(records(left),records(right,mapping)),'export_quality':{'companyscout':lmeta,'benchmark':rmeta}}
        if bool(args.companyscout_persons)!=bool(args.benchmark_persons):raise ValueError('Supply both CompanyScout and provider person tables, or neither.')
        if args.companyscout_persons:
            lp,lpm=read_tables(args.companyscout_persons,args.companyscout_person_sheet)
            rp,rpm=read_tables(args.benchmark_persons,args.benchmark_person_sheet)
            person_mapping=json.loads(Path(args.person_mapping).read_text()) if args.person_mapping else None
            result['person_comparison']=compare_people(records(left),records(right,mapping),person_records(lp,records(left)),person_records(rp,records(right,mapping),person_mapping,provider=True))
            result['export_quality']['person_tables']={'companyscout':lpm,'provider':rpm}
        if args.judgments:judgments(result,json.loads(Path(args.judgments).read_text()))
    else:result={'status':'pending_no_benchmark_supplied','export_quality':{'companyscout':lmeta},'note':'CompanyScout does not require a paid-crawler import. Supply an authorised local export to compare; no platform access occurs.'}
    Path(args.output).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'status':result['status'],'overlap':result.get('overlap')}))


if __name__=='__main__':main()
