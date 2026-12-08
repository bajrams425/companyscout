"""Named professional contacts supported by bounded first-party publications.

This module never creates email patterns, probes mailboxes or resolves legal
identity. Person attribution is independent of company qualification.
"""
import copy
import hashlib
import re
import unicodedata
from datetime import datetime,timezone
from urllib.parse import unquote,urljoin,urlsplit
from bs4 import BeautifulSoup
from .quality import GENERAL,RESTRICTED,PERSON_LABEL,phone_available,phone_key

CONTACT_VERSION='2026-11-20.9'
ACADEMIC_PREFIX=r'(?:Dr\.-Ing\.|Dipl\.[- ](?:Phys|Ing|Inf|Informatiker|Kfm|Kffr|Psych)\.?(?:\s*\((?:FH|Univ\.?)\))?|Dr\.|Prof\.)'
EMAIL=re.compile(r'(?<![\w.!#$%&\x27*+/=?^_`{|}~-])[\w.!#$%&\x27*+/=?^_`{|}~-]+@[\w-]+(?:\.[\w-]+)+(?![\w@-]|\.[\w@-])')
EXECUTIVE=re.compile(r'\b(?:CEO|CFO|CTO|COO|CIO|CMO|CSO|CISO|Chief (?:Executive|Financial|Technology|Technical|Operating|Information(?: Security)?|Marketing|Strategy|Sales|Security) Officer)\b',re.I)
DIRECTOR=re.compile(r'\b(?:Geschäftsführ\w*|Managing Directors?|Managing Partners?|Vorstand\w*|Board Members?|Member of (?:the )?(?:Executive )?Board|Geschäftsleitung)\b',re.I)
SENIOR=re.compile(r'\b(?:Head of|Heads of|Department Heads?|Division Directors?|Director of|Director [A-Z]|Direktor\w*|Bereichsleiter\w*|Abteilungsleiter\w*|Leiter\w*|Leitung)\b',re.I)
OWNERS=re.compile(r'\b(?:Inhaber(?:in)?|Owner|Gesellschafter(?:in)?|Shareholders?)\b',re.I)
REPRESENTATIVE=re.compile(r'^(?:Vertreten durch|Vertretungsberechtigt\w*|Represented by)',re.I)
FUNCTION_ROLE=r'(?:(?:(?:Senior|Junior|Lead|Principal|Performance)\s+)?(?:(?:Business[ -]Development|Digital[ -]Transformation|Digitali[sz]ation|Marketing|Online[ -]Marketing|Digital[ -]Marketing|IT|EDV|Information Technology|Sales|Engineering|Project|Account|Key Account)[ -]Manager(?:in)?|(?:Vertriebs|Verkaufs|Entwicklungs|Digitalisierungs|Projekt|Kunden)manager(?:in)?|Projektleiter(?:in)?|Project Lead|(?:Vertriebs|Marketing|IT|EDV|Betriebs|Entwicklungs|Produktions)[- ]?(?:leiter(?:in)?|leitung)|(?:Sales|Marketing|Technical|Engineering|Production|Operations|Business Development|Department|IT|Information Technology|Finance|HR) Director|(?:VP|Vice President)(?: of)? (?:Sales|Marketing|IT|Engineering)|GF|(?:IT|EDV|Software|Technisch(?:e[rsn]?)?)[- ]?(?:Support|Service(?:s)?|Consultant|Berater(?:in)?)|Anwendersupport|Support|Helpdesk|Consulting|Beratung|Berater(?:in)?|Consultant|(?:Software|Web)[- ]?(?:Development|Developer|Entwickl\w*)|Entwicklung|Development|(?:Software|Technical|Systems?|Electrical|Mechanical)[- ]Engineer|Engineer|Ingenieur(?:in)?|Art[- ]?(?:Direction|Director|Direktion)|(?:Final[- ]?)?Artwork|Konzeption|Concept(?:ion)?|(?:Graphic|Grafik|Web|Creative|Communication)[- ]?(?:Design|Designer(?:in)?)|Projektmanagement|Project Management|Business Development|(?:IT|Software)[- ]?(?:Training|Trainer|Schulung(?:en)?)|Schulung(?:en)?|Seminare|[\wÄÖÜäöüß &.-]{1,100}\s*[·|/]\s*(?:Seminare|Training|Schulungen)|Marketing(?: Management| Specialist| Spezialist(?:in)?| Berater(?:in)?)?|Vertrieb|Sales(?: Consultant| Specialist)?|Vertriebsberater(?:in)?|Product Owner))'
ROLE_START=r'(?:Chief (?:Executive|Financial|Technology|Technical|Operating|Information(?: Security)?|Marketing|Strategy|Sales|Security) Officer|CISO|C[EFTOIMSO]{2}|Geschäftsführende[rsn]?\s+Gesellschafter(?:in)?|Geschäftsführer(?:in|innen)?|Geschäftsführung|Managing Directors?|Managing Partners?|Vorstand(?:svorsitzende[rr]?)?|Board Members?|Member of (?:the )?(?:Executive )?Board|Geschäftsleitung|Inhaber(?:in)?|Owner|Head of [\wÄÖÜäöüß /&–-]+|Department Head(?: of)? [\wÄÖÜäöüß /&–-]+|Division Director(?: of)? [\wÄÖÜäöüß /&–-]+|Director(?: of)? [\wÄÖÜäöüß /&–-]+|Direktor(?:in)?(?: [\wÄÖÜäöüß /&–-]+)?|Bereichsleiter(?:in)?(?: [\wÄÖÜäöüß /&–-]+)?|Abteilungsleiter(?:in)?(?: [\wÄÖÜäöüß /&–-]+)?|Leiter(?:in)? [\wÄÖÜäöüß /&–-]+|Leitung [\wÄÖÜäöüß /&–-]+|(?:IT|EDV|Vertriebs|Marketing|Personal|Finanz)[- ]Leitung|Prokurist(?:in)?|Geschaeftsfuehrer(?:in|innen)?|Geschaeftsfuehrung|Geschaeftsleitung|BDM|'+FUNCTION_ROLE+r')'
TITLE=re.compile(r'^(?:(?:Co[- ]?Founder|Gründer(?:in)?)\s*[&/|,]\s*)?(?:'+ROLE_START+r')(?:\s+(?:Digitalisierung|Digital|IT|Software|DACH|Deutschland|Germany|Europe|EMEA))?(?:\s*[&/|,·–-]\s*(?:'+ROLE_START+r'|Gründer(?:in)?|Founder|Vertrieb|Sales|Consulting|Beratung|Support|Finanzen|Marketing|IT|Operations))*$',re.I)
INLINE_ROLE=re.compile(r'^('+ROLE_START+r')\s*:\s*(.+)$',re.I)
FIXED_ROLE_PERSON=re.compile(r'^(Chief (?:Executive|Financial|Technology|Technical|Operating|Information(?: Security)?|Marketing|Strategy|Sales|Security) Officer|CEO|CFO|CTO|COO|CIO|CMO|CSO|CISO|Managing Director|Managing Partner|Geschäftsführende[rsn]?\s+Gesellschafter(?:in)?|Geschäftsführer(?:in)?|Vorstand|Inhaber(?:in)?)\s+(.+)$',re.I)
CARDS='.team-member, .team__member, .team-card, .person, .person-card, .leadership-card, .leader-card, .management-member, .management-card, .employee-card, [class$="-person"], [class$="__person"], [itemtype*="Person"], [data-person]'
THIRD=re.compile(r'webdesign|website by|realisiert (?:von|durch)|erstellt (?:von|durch)|hosting|datenschutzbeauftrag|data protection officer|web agency|externe agentur|testimonials?|customer.?quote|client.?quote|kundenstimm|unser kunde|our client',re.I)
EXTERNAL_ROLE_CARD=re.compile(r'testimonial|kundenstimm|kunden.?zitat|customer.?quote|client.?quote|customer.?card|external.?partner|partner.?company|case.?study',re.I)
PRIVATE=re.compile(r'\b(?:privat(?:e)?\s*(?:e-?mail|telefon|phone|kontakt|address|mobile|mobil|mailbox)|(?:e-?mail|telefon|phone|mobile|mobil)\s*[:(]?\s*privat(?:e)?|personal non.business)\b',re.I)
COMBINED_OWNER=re.compile(r'\b(?:Inhaber(?:in)?|Owner|Gesellschafter(?:in)?|Shareholders?)\s*[&/|]\s*(?:Geschäftsführung|Geschäftsführer(?:in)?|Managing Director|CEO|Chief Executive Officer)\b',re.I)
CONSUMER={'gmail.com','googlemail.com','gmx.de','gmx.net','web.de','hotmail.com','outlook.com','yahoo.com','yahoo.de','aol.com','icloud.com'}


def clean(value):return re.sub(r'\s+',' ',str(value or '')).strip()


def folded(value):
    return ''.join(c for c in unicodedata.normalize('NFKD',clean(value).casefold()) if not unicodedata.combining(c))


def person_key(value):return re.sub(r'[^a-z0-9]','',folded(re.sub(r'^(?:(?:Herr|Frau|'+ACADEMIC_PREFIX+r')\s+)+','',clean(value),flags=re.I)))


def external_role_card(node):
    """Explicit customer/testimonial DOM scope, never a page-wide name guess."""
    for ancestor in [node,*node.parents]:
        if getattr(ancestor,'attrs',None) and EXTERNAL_ROLE_CARD.search(' '.join(ancestor.get('class',[]))+' '+str(ancestor.get('id',''))):return ancestor
    return None


def company_general_mailbox_proofs(data):
    """Explicit own legal-contact publication is not a personal mailbox.

    Merely collecting an address on a team page does not establish general
    scope. Require the legal-notice URL plus the own legal-entity block or a
    standalone labelled Email field, without a named-person attribution.
    """
    if not isinstance(data,dict):return {}
    legal_urls={_retained_url_key(u) for u in data.get('legal_notice_urls') or []}
    legal=clean(data.get('legal_name'));result={}
    for proof in data.get('evidence') or []:
        if not isinstance(proof,dict) or proof.get('field')!='contacts' or _retained_url_key(proof.get('url')) not in legal_urls:continue
        value=proof.get('value') or {};context=clean(proof.get('context'))
        if not isinstance(value,dict) or value.get('kind')!='email' or value.get('association')!='company' or not valid_email(value.get('value')):continue
        email=value['value'];label_only=re.fullmatch(r'(?:E-?Mail|Email)\s*:\s*'+re.escape(email)+r'\s*[.;]?',context,re.I)
        if (legal and legal.casefold() in context.casefold()) or label_only:result.setdefault(email.casefold(),[]).append(proof)
    return result


def scoped_person_affiliation(person,data=None):
    """Retain literal third-party roles without promoting their employer.

    Source-scoped corrections also cover cached Contact JSON. A separate own
    legal-role proof remains usable; the negative does not blacklist a name.
    """
    result=copy.deepcopy(person)
    general=company_general_mailbox_proofs(data)
    address=str(result.get('email') or '').casefold()
    scoped_addresses={v.casefold() for v in [result.get('email'),*(result.get('email_candidates') or [])] if isinstance(v,str) and v.casefold() in general}
    if scoped_addresses:
        result['company_email_evidence']=[copy.deepcopy(p) for email in sorted(scoped_addresses) for p in general[email]]
        if address in general:result['email']=None;result['email_source_url']=None
        result['email_candidates']=[v for v in result.get('email_candidates') or [] if not isinstance(v,str) or v.casefold() not in general]
        if not result.get('email') and not result['email_candidates'] and not any(c.get('field')=='email' for c in result.get('conflicts') or [] if isinstance(c,dict)):
            result['email_classification']='generic_company_email';result['evidence_classification']='generic_company_email'
        for proof in result.get('evidence') or []:
            if proof.get('field')=='roles.email' and str(proof.get('value') or '').casefold() in scoped_addresses:
                proof['company_general_mailbox']=True
    exclusions=[p for p in (data or {}).get('evidence',[]) if isinstance(p,dict) and p.get('field')=='person_company_scope' and isinstance(p.get('value'),dict) and p['value'].get('relationship')=='testimonial_or_customer'] if isinstance(data,dict) else []
    external=[];own=[]
    for proof in result.get('evidence') or []:
        if not isinstance(proof,dict) or proof.get('field')!='roles' or not isinstance(proof.get('value'),dict):continue
        value=proof['value']
        matches=[p for p in exclusions if person_key(p['value'].get('name'))==person_key(value.get('name'))
            and folded(p['value'].get('title'))==folded(value.get('title')) and _retained_url_key(p.get('url'))==_retained_url_key(proof.get('url'))
            and _retained_time(p.get('retrieved')) is not None and _retained_time(proof.get('retrieved')) is not None
            and _retained_time(p['retrieved'])>=_retained_time(proof['retrieved'])]
        if matches:
            proof['external_company_scope']=copy.deepcopy(matches[0])
        if proof.get('external_company_scope'):external.append(proof)
        else:own.append(proof)
    if external:
        result['external_role_evidence']=copy.deepcopy(external)
    if external and not own:
        conflict={'field':'company_relationship','reason_code':'published_testimonial_or_customer_role','context':'The published role belongs to a customer/testimonial employer, not the researched company; literal source facts and history are retained.'}
        if conflict not in result.setdefault('conflicts',[]):result['conflicts'].append(conflict)
        if result.get('email'):
            result['email_candidates']=list(dict.fromkeys([*(result.get('email_candidates') or []),result['email']]))
            result['email']=None;result['email_source_url']=None;result['email_classification']='needs_verification'
    return result


LEGAL_PERSON_LABEL=re.compile(r'^(?:(?:commercial|trade|companies|company)\s+register(?:\s*(?:number|no\.?|entry|court))?|registration\s*(?:number|no\.?|court)|register(?:\s*(?:number|no\.?|entry|court)|gericht|nummer|eintrag)?|handelsregister(?:nummer|eintrag)?|vat\s*(?:identification|registration)?\s*(?:number|no\.?)?|tax\s*(?:number|no\.?|id)|umsatzsteuer(?:[- ]?identifikationsnummer)?|ust(?:[.-]?id)?|registered\s*(?:office|address)|postal\s*address|geschaftsanschrift|anschrift)\s*[:.]?$',re.I)


def invalid_person_label(value):
    text=clean(value)
    return bool(re.search(r'\d|https?://',text) or LEGAL_PERSON_LABEL.fullmatch(text) or LEGAL_PERSON_LABEL.fullmatch(folded(text).replace('-',' '))
                or re.match(r'^(?:Projektbeispiel(?:e)?|Beispielprojekt(?:e)?|Praxisbeispiel(?:e)?|Referenzprojekt(?:e)?|Kundenprojekt(?:e)?|Project examples?|Sample projects?|Case stud(?:y|ies))\b',text,re.I))


def person_name(value):
    value=clean(value).strip(' :;–-')
    if len(value)>120 or invalid_person_label(value) or PERSON_LABEL.fullmatch(value) or EMAIL.search(value):return None
    if re.search(r'\b(?:GmbH|AG|UG|KG|OHG|CEO|CFO|CTO|COO|CIO|CMO|CSO|Chief|Director|Managing|Vorstand|Kontakt|Contact|Ansprechpartner(?:in|innen)?|Ansprechpersonen|Kontaktpersonen?|Team|Marketing|Corporate|Finance|Management|Gesellschafter|Geschäftsführung)\b',value,re.I):return None
    if re.search(r'\b(?:Consulting|Support|Engineering|Development|Entwicklung|Vertrieb|Sales|(?:Final)?Artwork|Direction|Direktion|Konzeption|Projektmanagement|Operations|Schulung(?:en)?|Seminare)\b',value,re.I):return None
    from .decision_roles import normalized_role_claims
    if EXECUTIVE.search(value) or DIRECTOR.search(value) or SENIOR.search(value) or OWNERS.search(value) or re.search(r'\bProkurist(?:in)?\b',value,re.I) or normalized_role_claims(value):return None
    if not re.fullmatch(r'(?:(?:Herr|Frau|'+ACADEMIC_PREFIX+r')\s+)*(?:[A-ZÄÖÜ][\wÄÖÜäöüß’\x27.-]+)(?:\s+(?:(?:von|vom|van|de|der|zu|v\.|z\.)\s+)?[A-ZÄÖÜ][\wÄÖÜäöüß’\x27.-]+){1,5}',value):return None
    return re.sub(r'^(?:Herr|Frau)\s+','',value)


def category_for(title):
    from .decision_roles import normalized_role_claims,explicit_owner_title,ASSISTANT_ROLE
    normalized=normalized_role_claims(title)
    if ASSISTANT_ROLE.search(title):
        if not normalized:return 'assistant_role'
        level=min(c['priority'] for c in normalized)
        return 'executive' if level=='P1' else 'senior_management' if level=='P2' else 'professional_specialist'
    if re.search(r'\b(?:Supervisory|Aufsichtsrat|non[ -]executive)\b',title,re.I) and not any(c['priority']=='P1' for c in normalized):return 'oversight_role'
    if EXECUTIVE.search(title):return 'executive'
    if re.search(r'\b(?:Vorstand\w*|Board Members?|Member of (?:the )?(?:Executive )?Board)\b',title,re.I):return 'board_member'
    if re.search(r'\bManaging Partners?\b',title,re.I):return 'managing_partner'
    if DIRECTOR.search(title):return 'managing_director'
    if SENIOR.search(title):return 'senior_management'
    if re.search(r'\bProkurist(?:in)?\b',title,re.I):return 'authorized_signatory'
    if OWNERS.search(title):return 'explicit_owner' if explicit_owner_title(title) else 'functional_specialist'
    if REPRESENTATIVE.search(title):return 'company_representative'
    if normalized:
        level=min(c['priority'] for c in normalized)
        if level=='P1':return 'managing_director' if any(c['normalized_role']=='managing_director' for c in normalized) else 'executive'
        if level=='P2':return 'senior_management'
        return 'professional_specialist' if any(c['normalized_role'].endswith('_specialist') or c['normalized_role']=='technical_consultant' for c in normalized) else 'functional_manager'
    return None


def other_senior_management(person):
    titles=person.get('titles') or [person.get('title') or ''];title=' / '.join(titles)
    return bool(SENIOR.search(title) or any(category_for(t) in ('senior_management','board_member','managing_partner') for t in titles) or re.search(r'\b(?:CFO|CTO|COO|CIO|CMO|CSO|CISO|Chief (?:Financial|Technology|Technical|Operating|Information(?: Security)?|Marketing|Strategy|Sales|Security) Officer)\b',title,re.I))


def valid_email(value):
    if not isinstance(value,str) or len(value)>254 or any(ord(c)<32 for c in value) or not EMAIL.fullmatch(value):return False
    local,domain=value.rsplit('@',1);labels=domain.split('.')
    return bool(len(local)<=64 and not local.startswith('.') and not local.endswith('.') and '..' not in local and len(labels[-1])>=2 and
                all(label and label[0].isalnum() and label[-1].isalnum() and all(c.isalnum() or c=='-' for c in label) for label in labels))


def company_matches(value,data,strict=False):
    def words(text):return set(re.findall(r'[a-z0-9]+',folded(text)))-{'gmbh','ag','kg','co','ug','ohg','company','services','service','solutions','consulting','deutschland','germany','the','und'}
    incoming=words(value)
    for name in (data.get('legal_name'),data.get('trading_name')):
        if not name:continue
        own=words(name)
        if strict and incoming and incoming==own:return True
        if not strict and own and (re.search(r'\b'+re.escape(folded(name))+r'\b',folded(value)) or (len(own)>=2 and own<=incoming)):return True
    return False


def _proof(data,field,value,page,context,method):
    entry={'field':field,'value':copy.deepcopy(value),'url':page['url'],'retrieved':page.get('retrieved'),'method':method,'context':clean(context)[:700]}
    if page.get('document_type')=='pdf' and method.startswith('PDF text: exact named record'):
        entry.update(document_type='pdf',attribution_scope='single_published_pdf_record')
    if entry not in data.setdefault('evidence',[]):data['evidence'].append(entry)
    return entry


def _person_profile(value,page):
    try:
        url=urljoin(page['url'],value);p=urlsplit(url)
        if p.scheme not in ('http','https') or not p.hostname or p.username or p.password:return None
        if (p.hostname=='linkedin.com' or p.hostname.endswith('.linkedin.com')) and p.path.startswith('/in/'):return url
        if (p.hostname=='xing.com' or p.hostname.endswith('.xing.com')) and p.path.startswith('/profile/'):return url
        if p.hostname==urlsplit(page['url']).hostname and re.search(r'/(?:team|people|person|management|leadership|mitarbeiter)/[^/]+',p.path,re.I):return url
    except (TypeError,ValueError):pass
    return None


def _context_emails(node):
    from .extraction import deobfuscate
    text=deobfuscate(clean(node.get_text(' ',strip=True)))
    addresses={m.group().rstrip('.') for m in EMAIL.finditer(text)};conflicts=[]
    for a in node.select('a[href]'):
        if not a['href'].casefold().startswith('mailto:'):continue
        value=unquote(a['href'].split(':',1)[1].split('?',1)[0]).strip()
        if not valid_email(value):continue
        shown={m.group().rstrip('.').casefold() for m in EMAIL.finditer(deobfuscate(a.get_text(' ',strip=True)))}
        if shown and value.casefold() not in shown:
            addresses={e for e in addresses if e.casefold() not in shown};addresses.discard(value)
            conflicts.append({'field':'email','context':'Visible email differs from its mailto target; neither was attributed.','target':value,'visible':sorted(shown)})
        else:addresses.add(value)
    return sorted(addresses),conflicts


def _title_candidates(node,lines):
    # get_text('\n') splits inline spans and <br> inside one published title.
    # Reassemble only small semantic title blocks, never an entire person card.
    semantic=[clean(el.get_text(' ',strip=True)) for el in node.select('p,h1,h2,h3,h4,span,.role,.position,.job-title,.person-title,[itemprop="jobTitle"]')]
    semantic.extend(pair[1] for value in list(semantic) if (pair:=_embedded_name_title(value)))
    titles=list(dict.fromkeys(t.strip(' :') for t in [*semantic,*lines] if len(t)<170 and TITLE.fullmatch(t.strip(' :'))))
    return [t for t in titles if not any(other!=t and ((other.startswith(t+' ') and re.search(r'[&/|,–-]$',t)) or re.search(r'[&/|,–-]\s*'+re.escape(t)+r'$',other)) for other in titles)]


def _embedded_name_title(value):
    """Split a literal name + complete position without inventing either."""
    if TITLE.fullmatch(clean(value)):return None
    words=clean(value).split()
    for count in range(2,min(8,len(words))):
        name=' '.join(words[:count]);title=' '.join(words[count:])
        if title[:1] not in '&/|,·–-' and person_name(name) and TITLE.fullmatch(title):return name,title
    return None


def _publication_lines(node):
    # Inline emphasis is part of one name: <strong>First</strong> Last.
    # A separator on every text node invents surname-only people. Preserve
    # block/<br> boundaries while joining actual inline text into one line.
    blocks={'address','article','aside','blockquote','div','dl','dt','dd','fieldset','figcaption','footer','h1','h2','h3','h4','h5','h6','header','li','main','nav','ol','p','section','table','tr','td','ul'}
    chunks=[]
    def visit(el):
        if isinstance(el,str):chunks.append(str(el));return
        if getattr(el,'name',None)=='br':chunks.append('\n');return
        boundary=getattr(el,'name',None) in blocks
        if boundary:chunks.append('\n')
        for child in getattr(el,'children',[]):visit(child)
        if boundary:chunks.append('\n')
    visit(node)
    return [clean(v) for v in ' '.join(chunks).splitlines() if clean(v)]


def _person_names(node,lines):
    elements=node.select('h1,h2,h3,h4,p,strong,b,[itemprop="name"],.name,.person-name')
    # A bounded name/title pair may be two adjacent inline CMS spans. Do not
    # split every span: that would turn emphasized partial names into people.
    elements.extend(el for el in node.select('span') if person_name(el.get_text(' ',strip=True)) and
                    (sibling:=el.find_next_sibling()) is not None and TITLE.fullmatch(clean(sibling.get_text(' ',strip=True))))
    semantic=list(dict.fromkeys(n for el in elements if (n:=person_name(el.get_text(' ',strip=True)))))
    semantic.extend(pair[0] for el in elements if (pair:=_embedded_name_title(el.get_text(' ',strip=True))) and pair[0] not in semantic)
    title_blocks=[clean(el.get_text(' ',strip=True)) for el in elements if TITLE.fullmatch(clean(el.get_text(' ',strip=True)))]
    names=list(semantic)
    for line in lines:
        name=person_name(line)
        if not name or name in names:continue
        if any(re.search(r'(?:^|\s)'+re.escape(name)+r'(?:\s|$)',full) and full!=name for full in semantic):continue
        if any(re.search(r'(?:^|\s)'+re.escape(name)+r'(?:\s|$)',title) for title in title_blocks):continue
        names.append(name)
    return names


def _company_switchboards(data):
    legal=set(data.get('legal_notice_urls') or [])
    numbers=set()
    for proof in data.get('evidence') or []:
        if not isinstance(proof,dict) or proof.get('field')!='contacts' or not isinstance(proof.get('value'),dict):continue
        value=proof['value']
        if value.get('kind')!='phone' or value.get('association')!='company' or not phone_available(value.get('value')):continue
        source=str(proof.get('url') or '');context=str(proof.get('context') or '')
        if source in legal or re.search(r'/(?:impressum|legal-notice|legal_notice)(?:[/#?]|$)',source,re.I) or re.search(r'\b(?:Telefonzentrale|Zentrale|switchboard|general telephone|company telephone)\b',context,re.I):
            numbers.add(phone_key(value['value']))
    return numbers


def _explicit_direct_phone(context,phone):
    # A repeated central number near a name is not a personal direct line.
    for m in re.finditer(r'(?:Direkt(?:durchwahl)?|Durchwahl|Direct(?: line| phone)?|Mobil(?:e)?(?: phone)?)\s*:?\s*(\+?[\d ()/.\-‐‑‒–—]{7,45})',str(context),re.I):
        if phone_available(m[1].strip()) and phone_key(m[1].strip())==phone_key(phone):return True
    return False


def _email_conflict(conflicts):
    return any(c.get('field') in ('email','company_relationship','person_identity') for c in conflicts if isinstance(c,dict))


def _pdf_records(lines):
    """Return exact role/name records, keeping neighbouring people's contacts out.

    PDF layout is already flattened. A contact before this person's record is
    not evidence for them. Ambiguous names on both sides of a title fail closed.
    """
    from .extraction import company_name_line
    def named(line):
        match=re.fullmatch(r'(?:Contact|Kontakt|Ansprechpartner(?:in)?|Business contact)\s*:\s*(.+)',line,re.I)
        return person_name(match[1] if match else line)
    starts={i:n for i,line in enumerate(lines) if (n:=named(line))}
    roles={}
    for index,line in enumerate(lines):
        match=INLINE_ROLE.fullmatch(line) or FIXED_ROLE_PERSON.fullmatch(line)
        if match:
            title,rest=match.groups()
            email=EMAIL.search(rest)
            raw_name=rest[:email.start()] if email else rest
            raw_name=re.sub(r'\s+(?:(?:Work|Business)\s+)?(?:E-?mail|Email)\s*:?\s*$','',raw_name,flags=re.I).strip()
            name=person_name(raw_name)
            if name:roles[index]=(name,title,index,index+1);starts[index]=name
        elif TITLE.fullmatch(line.strip(' :')):
            adjacent=[(i,starts[i]) for i in (index-1,index+1) if i in starts]
            if adjacent and len({person_key(name) for _,name in adjacent})==1:
                name_index,name=adjacent[0];roles[index]=(name,line.strip(' :'),min(name_index,index),max(name_index,index)+1)
        else:
            split=re.fullmatch(r'(.+?)\s+[–|]\s+(.+)',line)
            if split and person_name(split[1]) and TITLE.fullmatch(split[2]):
                roles[index]=(split[1],split[2],index,index+1);starts[index]=split[1]
    for role_index,(name,title,start,end) in sorted(roles.items()):
        stop=end
        for index in range(end,min(len(lines),end+5)):
            if (index in starts and person_key(starts[index])!=person_key(name)) or index in roles or TITLE.fullmatch(lines[index].strip(' :')) or company_name_line(lines[index]):break
            if len(' '.join(lines[start:index+1]))>600:break
            stop=index+1
        yield name,title,lines[start:stop],lines[max(0,start-3):min(len(lines),end+3)]


def _safe_person_contact_proof(proof):
    pdf=proof.get('document_type')=='pdf' or str(proof.get('method') or '').startswith('PDF text:')
    return not pdf or proof.get('attribution_scope')=='single_published_pdf_record'


def _current_biography_office(name,context,legal):
    if not legal:return None
    bare_name=re.sub(r'^(?:(?:Herr|Frau|'+ACADEMIC_PREFIX+r')\s+)+','',name,flags=re.I)
    role=r'(?:Partner\s+und\s+)?(?:geschäftsführende[rsn]?\s+Gesellschafter(?:in)?|Geschäftsführer(?:in)?|Managing Director|Managing Partner)'
    pattern=r'\b(?:ist|is)\s+(?:(?:er|sie|he|she|'+re.escape(bare_name)+r')\s+)?(?:(?:auch|also)\s+)?('+role+r')\s+(?:der|des|bei|von|at|of)\s+(?:the\s+)?'+re.escape(legal)+r'(?!\w)'
    office=re.search(pattern,context,re.I)
    return office[1] if office and not RETAINED_FORMER.search(context[max(0,office.start()-60):office.end()]) else None


def enrich_leadership(data,pages,document_pages=()):
    """Add source-bound role facts. It intentionally does not set company outcome."""
    from .extraction import deobfuscate,company_name_line,phone_link_claim,third_party_contact_scope
    old=list(data.get('roles',[]));claims=[];fresh_contact_proofs=[]
    multi=any(d.get('multiple_operators') for d in data.get('entity_diagnostics',[]))
    def scoped_legal_role(role):
        if data.get('identity_match') is not True or data.get('entity_attribution_reason') or not data.get('legal_name'):return None
        if any(c.get('field') in ('legal_identity','legal_name','registered_address','register_court','register_type','register_number','company_identity') for c in data.get('conflicts') or [] if isinstance(c,dict)):return None
        legal=set(data.get('legal_notice_urls') or [])
        return next((e for e in data.get('evidence') or [] if isinstance(e,dict) and e.get('field')=='roles' and isinstance(e.get('value'),dict)
            and person_key(e['value'].get('name'))==person_key(role.get('name')) and clean(e['value'].get('title')).casefold()==clean(role.get('title')).casefold()
            and e.get('url') in legal and _retained_dated(e,_retained_host(data.get('website')))),None)
    company_entries=[c for c in data.get('contacts') or [] if c.get('kind')=='email' and c.get('association')=='company' and valid_email(c.get('value'))]
    company_entries.extend(e['value'] for e in data.get('evidence') or [] if isinstance(e,dict) and e.get('field')=='contacts' and isinstance(e.get('value'),dict) and e['value'].get('kind')=='email' and e['value'].get('association')=='company' and valid_email(e['value'].get('value')))
    company_mailboxes={c['value'].casefold() for c in company_entries}
    general_mailboxes=set(company_general_mailbox_proofs(data))
    def claim(name,title,page,context,node=None,emails=None,phones=None,profiles=None,salutation=None,method='bounded first-party leadership card',role_proof=None):
        name=person_name(name);title=clean(title)
        if not name or not category_for(title) or THIRD.search(context) or PRIVATE.search(context):return
        entry={'name':name,'entity_type':'person','title':title,'email':None,'phone':None,'source_url':page['url'],'context':clean(context)[:700],
               'collected':page.get('retrieved'),'attribution_conflicts':[],'contact_evidence':[],'profile_url':None,'salutation':salutation}
        if node is not None:
            published,conflicts=_context_emails(node);entry['attribution_conflicts'].extend(conflicts)
            emails=published
            phones=[];uncertain_phones=set()
            for a in node.select('a[href]'):
                if a['href'].casefold().startswith('tel:'):
                    phone,visible,mismatch=phone_link_claim(a)
                    if mismatch:
                        uncertain_phones.update(phone_key(p) for p in [phone,*visible])
                        entry['attribution_conflicts'].append({'field':'phone','context':'Visible telephone and link target differ; no person-specific telephone was selected.','target':phone,'visible':visible})
                    elif phone_available(phone):phones.append(phone)
            for match in re.finditer(r'(?:Telefon|Tel\.?|Phone|Mobil)\s*:?\s*(\+?[\d ()/.\-‐‑‒–—]{7,45})',context,re.I):
                if phone_available(match.group(1).strip()) and phone_key(match.group(1).strip()) not in uncertain_phones:phones.append(match.group(1).strip())
            phones=[phone for phone in phones if phone_key(phone) not in uncertain_phones]
            profiles=[u for a in node.select('a[href]') if (u:=_person_profile(a['href'],page))]
            if salutation is None:
                m=re.search(r'\b(Herr|Frau)\s+'+re.escape(name),context)
                if m:entry['salutation']=m.group(1)
        allowed=[e for e in emails or [] if valid_email(e) and not GENERAL.match(e) and not RESTRICTED.match(e) and e.casefold() not in general_mailboxes]
        if role_proof:allowed=[e for e in allowed if e.casefold() not in company_mailboxes]
        if len({e.casefold() for e in allowed})==1 and not entry['attribution_conflicts']:entry['email']=allowed[0]
        elif len(allowed)>1:
            entry['email_candidates']=allowed;entry['attribution_conflicts'].append({'field':'email','context':'Several different mailboxes occur in this person block; primary mailbox needs verification.'})
        unique_phones={phone_key(p):p for p in phones or [] if phone_available(p)}
        if len(unique_phones)==1:entry['phone']=next(iter(unique_phones.values()))
        elif len(unique_phones)>1:entry['phone_candidates']=list(unique_phones.values())
        if profiles:entry['profile_url']=next(iter(profiles))
        if role_proof:
            # The group card publishes a named mailbox, not necessarily the
            # statutory office. Keep the independently scoped legal proof and
            # its date separate instead of manufacturing that role on this URL.
            entry.update(source_url=role_proof['url'],collected=role_proof['retrieved'],context=role_proof.get('context'))
        else:_proof(data,'roles',entry,page,context,method)
        for attr,field in [('email','roles.email'),('phone','roles.phone'),('profile_url','roles.profile_url'),('salutation','roles.salutation')]:
            if entry.get(attr):
                proof=_proof(data,field,entry[attr],page,context,method)
                if role_proof:proof['role_link']={'url':role_proof['url'],'retrieved':role_proof['retrieved'],'method':'Exact full published name in an own scoped legal role and a single first-party contact block; no new group employment/title inferred.'}
                entry['contact_evidence'].append(proof);fresh_contact_proofs.append(proof)
        claims.append(entry)
    for not_legal,page,soup,text,blocks,structured in pages:
        if multi and not_legal:continue
        # Explicitly marked cards have stronger boundaries than a whole page.
        candidates=list(soup.select(CARDS))
        # Name headings on ordinary leadership/bio/contact pages can also have
        # a bounded sibling container without a particular CSS class.
        relevant=bool(re.search(r'team|management|leadership|leitung|people|mitarbeiter|about|ueber|über|unternehmen|company|kontakt|contact|biograph|department|abteilung|vertrieb|sales|marketing|business-development|presse|press|events?',page['url'],re.I))
        if relevant:
            # A service heading and a plain-text staff name can share a larger
            # container. Start from standalone name leaves as well as headings
            # so the smaller actual staff block can be evaluated independently.
            seeds=[(h,h.get_text(' ',strip=True)) for h in soup.select('h1,h2,h3,h4,p,[itemprop="name"],.name,.person-name')]
            seeds.extend((h,m[1]) for h in soup.select('h1,h2,h3,h4,p') if (m:=re.fullmatch(r'(.+?)\s*\(('+ROLE_START+r')\)',clean(h.get_text(' ',strip=True)),re.I)))
            seeds.extend((n.parent,str(n)) for n in soup.find_all(string=True) if person_name(str(n)))
            for heading,published_name in seeds:
                if not person_name(published_name):continue
                parent=heading
                for _ in range(5):
                    if parent is None or parent.name in ('body','html') or len(clean(parent.get_text(' ',strip=True)))>1200:break
                    if parent not in candidates:candidates.append(parent)
                    # Some grid layouts put a name-only column immediately
                    # before its biography, while all people share one row.
                    # Bind only that adjacent pair, never the whole team row.
                    name=person_name(published_name)
                    if name and person_key(parent.get_text(' ',strip=True))==person_key(name) and not parent.find_parent(['blockquote','q','footer','nav']) and not any(re.search(r'testimonial|customer.?quote|client.?quote|external.?partner|partner.?company|case.?study',' '.join(a.get('class',[])),re.I) for a in [parent,*parent.parents] if getattr(a,'attrs',None)):
                        sibling=parent.find_next_sibling()
                        if sibling is not None and not sibling.select('form,input,select,textarea'):
                            bio=deobfuscate(clean(sibling.get_text(' ',strip=True)))
                            bare_name=re.sub(r'^(?:(?:Herr|Frau|'+ACADEMIC_PREFIX+r')\s+)+','',name,flags=re.I)
                            if 20<len(bio)<=1200 and re.match(re.escape(bare_name)+r'(?!\w)',bio,re.I) and not THIRD.search(bio) and not third_party_contact_scope(sibling):
                                office=_current_biography_office(name,bio,data.get('legal_name'))
                                if office:claim(name,office,page,name+' '+bio,method='adjacent name and current biography: explicit office at researched legal company')
                    parent=parent.parent
        for node in candidates:
            external=external_role_card(node)
            if external is not None:
                lines=[deobfuscate(v) for v in _publication_lines(node)]
                employers=[clean(el.get_text(' ',strip=True)) for el in external.select('.firma,.company,.organisation,.organization,[itemprop="worksFor"]')]
                # Keep the literal third-party publication and its employer;
                # do not manufacture an own-company office or direct contact.
                for name,title,record,nearby in _pdf_records(lines):
                    value={'name':name,'title':title,'relationship':'testimonial_or_customer','published_employers':list(dict.fromkeys(employers))}
                    if not any(p.get('field')=='person_company_scope' and p.get('value')==value and p.get('url')==page['url'] and p.get('retrieved')==page.get('retrieved') for p in data.get('evidence') or []):
                        _proof(data,'person_company_scope',value,page,clean(external.get_text(' ',strip=True))[:1200],'explicit customer/testimonial DOM ancestor and its separately published employer')
                continue
            if node.find_parent(['blockquote','q','footer','nav']):continue
            # Form options, later document teasers and a nearby heading do not
            # constitute a person card. Independently bounded staff siblings
            # remain eligible; never join through a form/container boundary.
            if node.name=='form' or node.find_parent('form') or node.select('form,input,select,textarea'):continue
            if third_party_contact_scope(node):continue
            if any(re.search(r'testimonial|customer.?quote|client.?quote|customer.?card|external.?partner|partner.?company|case.?study',' '.join(a.get('class',[])),re.I) for a in [node,*node.parents] if getattr(a,'attrs',None)):continue
            context=deobfuscate(clean(node.get_text(' ',strip=True)))
            if not 5<len(context)<=1200 or THIRD.search(context) or PRIVATE.search(context):continue
            if node.select(CARDS):continue  # don't join several nested people
            lines=[deobfuscate(v) for v in _publication_lines(node)]
            # Never let a plausible two-word service heading override another
            # published person name in its own bounded block.
            names=_person_names(node,lines)
            published_orgs=[n for line in lines if (n:=company_name_line(line))]
            if any(not company_matches(org,data,strict=True) for org in published_orgs):continue
            titles=_title_candidates(node,lines)
            if re.search(r'/(?:presse|press|news|events?|veranstaltungen)(?:/|-|$)',urlsplit(page['url']).path,re.I):
                known={person_key(r.get('name')) for r in old+claims if r.get('entity_type')=='person'}
                if not company_matches(context,data,strict=True) and not re.search(r'\b(?:Pressekontakt|Press contact|Media contact)\b',context,re.I) and not any(person_key(n) in known for n in names):continue
            if len(names)==1 and titles:
                for title in titles:claim(names[0],title,page,context,node)
            if len(names)==1 and not titles and data.get('legal_name'):
                # A current biography may express an office in a sentence,
                # rather than a standalone title. Require present tense and
                # the researched legal entity in this same bounded block;
                # former/different-company career roles cannot establish it.
                office=_current_biography_office(names[0],context,data['legal_name'])
                if office:
                    claim(names[0],office,page,context,node,method='bounded current biography: explicit office at researched legal company')
            for line in lines:
                m=INLINE_ROLE.fullmatch(line) or FIXED_ROLE_PERSON.fullmatch(line)
                if m and person_name(m[2]):claim(m[2],m[1],page,context,node if len(names)<=1 else None)
                split=re.fullmatch(r'(.+?)\s+[–|]\s+(.+)',line)
                if split and person_name(split[1]) and TITLE.fullmatch(split[2]):claim(split[1],split[2],page,context,node if len(names)<=1 else None)
                bracket=re.fullmatch(r'(.+?)\s*\(('+ROLE_START+r')\)',line,re.I)
                if bracket and person_name(bracket[1]):
                    wrapped=None
                    for previous in old:
                        title=clean(previous.get('title'))
                        suffix=re.search(r'\(([^()]+)\)\s*$',title)
                        if person_key(previous.get('name'))!=person_key(bracket[1]) or not REPRESENTATIVE.search(title) or not suffix or folded(suffix[1])!=folded(bracket[2]):continue
                        wrapped=next((proof for proof in data.get('evidence') or [] if proof.get('field')=='roles' and isinstance(proof.get('value'),dict)
                            and person_key(proof['value'].get('name'))==person_key(bracket[1]) and clean(proof['value'].get('title'))==title
                            and proof.get('url')==page['url'] and proof.get('retrieved')==page.get('retrieved')),None)
                        if wrapped:break
                    # The legal parser already combined this very same
                    # representation heading and parenthetical office. Enrich
                    # its contact proof, not a second bare copy of that office.
                    claim(bracket[1],wrapped['value']['title'] if wrapped else bracket[2],page,context,node if len(names)<=1 else None,
                          method='same published parenthetical office enriches its existing representation role' if wrapped else 'bounded first-party leadership card',role_proof=wrapped)
    # Recheck contacts for legacy role claims in nearest small source blocks.
    for role in old:
        if role.get('entity_type')!='person' or not category_for(role.get('title','')):continue
        matched=False
        for not_legal,page,soup,text,blocks,structured in pages:
            linked_proof=scoped_legal_role(role) if multi and not_legal else None
            if multi and not_legal and (not linked_proof or _retained_host(page.get('url'))!=_retained_host(data.get('website'))):continue
            for text_node in soup.find_all(string=re.compile(re.escape(role['name']))):
                node=text_node.parent
                for _ in range(4):
                    if node is None or node.name in ('body','html','footer','nav'):break
                    if third_party_contact_scope(node):break
                    context=deobfuscate(clean(node.get_text(' ',strip=True)))
                    if len(context)>700 or THIRD.search(context):break
                    if linked_proof and (node.find_parent(['blockquote','q','footer','nav']) or any(re.search(r'testimonial|customer.?quote|client.?quote|external.?partner|partner.?company',' '.join(a.get('class',[])),re.I) for a in [node,*node.parents] if getattr(a,'attrs',None))):break
                    # A complete Impressum/operator block cannot make its
                    # company telephone or mailbox a manager's direct contact.
                    if re.search(r'\bHR\s*[AB]\b|Registergericht|Angaben gem',context,re.I) or (not linked_proof and data.get('legal_name') and data['legal_name'] in context):break
                    local_names=_person_names(node,_publication_lines(node))
                    if linked_proof:
                        if len(local_names)!=1 or person_key(local_names[0])!=person_key(role['name']):node=node.parent;continue
                        published_orgs=[org for line in _publication_lines(node) if (org:=company_name_line(line))]
                        if any(not company_matches(org,data,strict=True) for org in published_orgs):break
                    other_names=[n for n in [*local_names,*[r['name'] for r in old if r.get('entity_type')=='person' and r['name'] in context]] if person_key(n)!=person_key(role['name'])]
                    if not other_names and (EMAIL.search(context) or node.select('a[href^="mailto:"]')):
                        claim(role['name'],role['title'],page,context,node,method='own scoped legal office and exact-name single first-party contact block' if linked_proof else 'name and unique contact in bounded first-party block',role_proof=linked_proof)
                        if not linked_proof:
                            for owner in COMBINED_OWNER.finditer(context):
                                claim(role['name'],owner.group(),page,context,node,method='explicit combined ownership and management title in bounded known-person block')
                        matched=True;break
                    node=node.parent
    for page in document_pages:
        typ=page.get('document_type');text=clean(page.get('text') or '')
        if typ=='vcard':
            for person in page.get('named_contacts') or []:
                name=person.get('name');org=person.get('organisation')
                existing=next((r for r in old+claims if person_key(r.get('name'))==person_key(name or '') and r.get('entity_type')=='person'),None)
                if org and not company_matches(org,data,strict=True):continue
                if any(parts and parts[0] and not company_matches(parts[0],data,strict=True) for parts in person.get('organisation_claims') or []):continue
                if any((other:=company_name_line(unit)) and not company_matches(other,data,strict=True) for unit in person.get('organisation_units') or []):continue
                if not org and not existing:continue
                title=person.get('title') or (existing or {}).get('title')
                if not title:continue
                context=' | '.join(clean(person.get(k)) for k in ('name','title') if person.get(k))
                context+=' | '+clean(person.get('organisation_full') or org)
                email_types=person.get('email_types') or {};phone_types=person.get('phone_types') or {}
                emails=[e for e in person.get('emails') or [] if 'HOME' not in [x.upper() for x in email_types.get(e,[])] or 'WORK' in [x.upper() for x in email_types.get(e,[])]]
                phones=[p for p in person.get('phones') or [] if 'HOME' not in [x.upper() for x in phone_types.get(p,[])] or 'WORK' in [x.upper() for x in phone_types.get(p,[])]]
                context+=' | '+' '.join(emails)
                claim(name,title,page,context,emails=emails,phones=phones,profiles=[u for u in person.get('urls') or [] if _person_profile(u,page)],salutation=person.get('salutation'),method='public company-linked vCard FN/TITLE/ORG and work fields')
        elif typ=='pdf' and company_matches(text,data):
            lines=[clean(v) for v in (page.get('text') or '').splitlines() if clean(v)]
            for name,title,record,nearby in _pdf_records(lines):
                company_context=' '.join(nearby)
                # Company identity still needs a nearby own-company claim.
                # Contact attribution uses only the exact individual record.
                if not company_matches(company_context,data) or THIRD.search(company_context) or RETAINED_FORMER.search(company_context):continue
                published_orgs=[org for line in nearby if (org:=company_name_line(line))]
                if any(not company_matches(org,data,strict=True) for org in published_orgs):continue
                contact_context=' '.join(record)
                emails=[m.group().rstrip('.') for m in EMAIL.finditer(contact_context)]
                phones=[m.group(1).strip() for m in re.finditer(r'(?:Telefon|Tel\.?|Phone|Mobil)\s*:?\s*(\+?[\d ()/.\-‐‑‒–—]{7,45})',contact_context,re.I)]
                anchors=[line for line in nearby if company_matches(line,data)]
                context=' | '.join([*anchors[:1],contact_context])
                claim(name,title,page,context,emails=emails,phones=phones,method='PDF text: exact named record with local company identity')
    # Replace unsafe historic proximity assignments with the bounded claims.
    for role in data.get('roles',[]):
        if role.get('entity_type')!='person':continue
        previous_email=role.get('email')
        role['email']=None;role['phone']=None
        matches=[c for c in claims if person_key(c['name'])==person_key(role['name']) and folded(c['title'])==folded(role['title'])]
        for c in matches:
            for key in ('email','phone','source_url','context','collected','contact_evidence','profile_url','salutation','attribution_conflicts','email_candidates','phone_candidates'):
                if c.get(key):role[key]=copy.deepcopy(c[key])
        if not role.get('email') and valid_email(previous_email) and not GENERAL.match(previous_email) and not RESTRICTED.match(previous_email):
            weak=[e for e in data.get('evidence',[]) if e.get('field')=='roles.email' and e.get('value')==previous_email and role['name'] in str(e.get('context','')) and not THIRD.search(str(e.get('context',''))) and not PRIVATE.search(str(e.get('context','')))]
            if weak:role['email_candidates']=list(dict.fromkeys([*role.get('email_candidates',[]),previous_email]))
    for c in claims:
        if not any(person_key(r.get('name'))==person_key(c['name']) and folded(r.get('title'))==folded(c['title']) for r in data['roles']):data['roles'].append(c)
    email_owners={}
    for r in data['roles']:
        if r.get('email'):email_owners.setdefault(r['email'].casefold(),set()).add(person_key(r['name']))
    for r in data['roles']:
        if r.get('email') and len(email_owners[r['email'].casefold()])>1:
            r.setdefault('email_candidates',[]).append(r['email'])
            r.setdefault('attribution_conflicts',[]).append({'field':'email','context':'This mailbox occurs for distinct people; individual attribution needs review.'});r['email']=None
    # A company footer phone is not an individual's direct line. If the same
    # number is attributed to several people it is also not person-specific.
    phone_owners={}
    for r in data['roles']:
        if r.get('phone'):phone_owners.setdefault(phone_key(r['phone']),set()).add(person_key(r['name']))
    switchboards=_company_switchboards(data)
    for r in data['roles']:
        if r.get('phone') and len(phone_owners[phone_key(r['phone'])])>1:
            r.setdefault('attribution_conflicts',[]).append({'field':'phone','context':'The same telephone appears for several people; direct attribution is not established.'});r['phone']=None
        elif r.get('phone') and phone_key(r['phone']) in switchboards and not _explicit_direct_phone(r.get('context'),r['phone']):
            r.setdefault('attribution_conflicts',[]).append({'field':'phone','context':'This number is also published as the company telephone; a person-specific direct line is not established.'});r['phone']=None
    for contact in data.get('contacts') or []:
        if contact.get('kind')!='phone' or not phone_available(contact.get('value')) or phone_key(contact['value']) in switchboards:continue
        owners=[r for r in data['roles'] if r.get('phone') and phone_key(r['phone'])==phone_key(contact['value'])]
        if len({person_key(r['name']) for r in owners})!=1:continue
        source=next((p for p in fresh_contact_proofs if p['field']=='roles.phone' and phone_key(p['value'])==phone_key(contact['value']) and owners[0]['name'] in p.get('context','')),None)
        if not source:continue
        contact['association']='published_person_contact'
        _proof(data,'contacts.association',{**contact,'person':owners[0]['name']},{'url':source['url'],'retrieved':source['retrieved']},source['context'],'named phone separated from general company contacts')
    for proof in data.get('evidence',[]):
        if proof.get('field')=='roles' and isinstance(proof.get('value'),dict):
            # Role proof establishes name/title, not a contact copied from a
            # different page. Dedicated contact proofs keep their own URLs.
            proof['value']={k:v for k,v in proof['value'].items() if k not in ('email','phone','contact_evidence','email_candidates','phone_candidates')}
        elif proof.get('field') in ('roles.email','roles.phone','roles.profile_url','roles.salutation'):
            field=proof['field'].split('.',1)[1]
            supported=proof in fresh_contact_proofs and any(r.get(field)==proof.get('value') and r.get('name') in str(proof.get('context','')) for r in data['roles'])
            if not supported:
                proof['field']='published_contact_candidate'
                proof['method']=proof.get('method','DOM rules')+'; individual attribution not established'
    # Earlier proximity parsing may have removed a published general mailbox
    # while its person assignment was subsequently rejected. Keep the original
    # typed company publication; never move it into an individual's field.
    accepted_person_emails={r.get('email','').casefold() for r in data['roles'] if r.get('email')}
    for item in company_entries:
        if item['value'].casefold() not in accepted_person_emails and not any(c.get('kind')=='email' and str(c.get('value','')).casefold()==item['value'].casefold() for c in data.get('contacts') or []):
            data['contacts'].append(copy.deepcopy(item))
    return data


RETAINED_DIRECTOR=r'(?:Geschäftsführerinnen\s+und\s+Geschäftsführer|Geschäftsführer(?:innen|in)?|Geschäftsführung|Managing Directors?)'
RETAINED_ROLE=re.compile(r'(?<!\w)((?:Vertreten durch\s+(?:die\s+)?)?'+RETAINED_DIRECTOR+r')\b\s*:?\s+',re.I)
RETAINED_FORMER=re.compile(r'\b(?:former|formerly|ehemalig\w*|ehemals|früher\w*|frueher\w*|previous|retired)\b|\bex[- ](?:director|Geschäftsführer)',re.I)
RETAINED_STOP=re.compile(r'\s+(?:(?:Commercial|Trade|Companies|Company)\s+Register|Registration\s*(?:Number|No\.?|Court)|Registered\s*(?:Office|Address)|VAT\s*(?:Identification|Registration)?\s*(?:Number|No\.?)?|Kontakt|Contact|Telefon|Tel\.?|Phone|E-?Mail|Register(?:gericht|eintrag(?:ungen)?)?|Handelsregister|Umsatzsteuer|USt\.?|Sitz(?: der Gesellschaft)?)\b|\s+[A-ZÄÖÜ][\wÄÖÜäöüß.-]*(?:straße|strasse|str\.|weg|platz|allee|ring|damm|ufer|gasse|chaussee)\s+\d',re.I)


def _retained_host(value):
    try:
        parsed=urlsplit(value)
        if parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username or parsed.password:return None
        return parsed.hostname.lower().removeprefix('www.')
    except (TypeError,ValueError):return None


def _retained_dated(proof,host):
    if not isinstance(proof,dict) or _retained_host(proof.get('url'))!=host or not isinstance(proof.get('retrieved'),str):return False
    try:datetime.fromisoformat(proof['retrieved'].replace('Z','+00:00'))
    except ValueError:return False
    return True


def _retained_time(value):
    try:
        parsed=datetime.fromisoformat(value.replace('Z','+00:00'))
        return parsed.replace(tzinfo=parsed.tzinfo or timezone.utc).timestamp()
    except (AttributeError,TypeError,ValueError,OverflowError):return None


def _retained_url_key(value):
    """Compare captures conservatively without changing published URLs."""
    host=_retained_host(value)
    if not host:return None
    parsed=urlsplit(value)
    return host,parsed.path.rstrip('/') or '/',parsed.query


def _legal_literal_name(value):
    """Only explicit legal-role evidence may establish this unsplit literal.

    A published all-hyphen name cannot establish first/last-name boundaries.
    Ordinary headings and contact-card name detection keep their strict rules.
    """
    value=clean(value)
    if invalid_person_label(value):return None
    return value if re.fullmatch(r'[A-ZÄÖÜ][a-zäöüß’\x27]+(?:-[A-ZÄÖÜ][a-zäöüß’\x27]+){1,4}',value) else None


def unsafe_retained_role_proof(proof):
    """A cached contact cannot turn an excerpt-ending name into full proof."""
    if (not isinstance(proof,dict) or proof.get('field')!='roles'
        or proof.get('retained_source_field') not in ('identity_match','contacts')
        or not str(proof.get('method','')).startswith('retained first-party legal context:')):return False
    value=proof.get('value') or {};name=clean(value.get('name'));context=clean(proof.get('context'))
    matches=list(re.finditer(r'(?<!\w)'+re.escape(name)+r'(?!\w)',context,re.I)) if name else []
    if not matches:return True
    position=matches[-1].start();name_end=matches[-1].end()
    labels=[m for m in RETAINED_ROLE.finditer(context) if m.end()<=position]
    if position<0 or not labels:return True
    boundary=RETAINED_STOP.search(context,labels[-1].end())
    return boundary is None or boundary.start()<name_end


def _retained_management(data):
    """Reassess bounded retained publications without rewriting research facts.

    Legal names and dates establish the first-party operator before a missed
    explicit director label is read. Contact fragments can enrich only those
    independently established managers, using an exact-name/title/email shape.
    """
    host=_retained_host(data.get('website'))
    legal=clean(data.get('legal_name'))
    conflicts={'legal_identity','legal_name','registered_address','register_court','register_type','register_number','company_identity'}
    if not host or not legal or data.get('identity_match') is not True or data.get('entity_attribution_reason') or data.get('legal_form')=='GmbH & Co. KG':return [],[],set()
    if any(isinstance(c,dict) and c.get('field') in conflicts for c in data.get('conflicts') or []):return [],[],set()
    proofs=[p for p in data.get('evidence') or [] if _retained_dated(p,host)]
    latest={}
    for source in [*proofs,*(data.get('crawl') or {}).get('page_manifest',[])]:
        if not _retained_dated(source,host):continue
        key=_retained_url_key(source['url']);stamp=_retained_time(source['retrieved'])
        if stamp is not None:latest[key]=max(stamp,latest.get(key,stamp))
    # Company.data may aggregate evidence from several runs. Only the latest
    # capture of a page can supply new recovered claims; old publications stay
    # stored, without asserting that their omitted/replaced people are former.
    proofs=[p for p in proofs if _retained_time(p['retrieved'])==latest.get(_retained_url_key(p['url']))]
    legal_urls={_retained_url_key(url) for url in data.get('legal_notice_urls') or [] if _retained_host(url)==host}
    legal_urls.intersection_update(_retained_url_key(p['url']) for p in proofs if p.get('field')=='legal_name' and clean(p.get('value'))==legal)
    if not legal_urls:return [],[],set()
    nested_aliases=[]
    for diagnostic in data.get('entity_diagnostics') or []:
        if not isinstance(diagnostic,dict) or not diagnostic.get('multiple_operators'):continue
        names=[clean(n) for n in diagnostic.get('published_names') or [] if isinstance(n,str)]
        if clean(diagnostic.get('selected'))!=legal or not names or any(n!=legal and not legal.endswith(' '+n) for n in names):return [],[],set()
        nested_aliases.extend(n for n in names if n!=legal)
    roles=[];recovered=[];literal_keys=set()
    def safe(context):
        own=context
        for company_name in (legal,data.get('trading_name')):
            if company_name:own=re.sub(re.escape(company_name),'',own,flags=re.I)
        return not THIRD.search(own) and not PRIVATE.search(own) and not RETAINED_FORMER.search(own)
    def add(name,title,proof,method,email=None):
        context=clean(proof.get('context'))
        known={person_key(r.get('name')) for r in data.get('roles') or [] if isinstance(r,dict) and r.get('entity_type')=='person' and r.get('name') and re.search(r'(?<!\w)'+re.escape(clean(r['name']))+r'(?!\w)',name,re.I)}
        if len(known)>1:return # flattened adjacent known people are not one name
        role={'name':name,'entity_type':'person','title':title,'email':email,'phone':None,
              'source_url':proof['url'],'context':context,'collected':proof['retrieved'],'attribution_conflicts':[]}
        roles.append(role)
        recovered.append({'field':'roles','value':copy.deepcopy(role),'url':proof['url'],'retrieved':proof['retrieved'],
                          'context':context,'method':method,'retained_source_field':proof['field']})
        if email:
            recovered.append({'field':'roles.email','value':email,'url':proof['url'],'retrieved':proof['retrieved'],
                              'context':context,'method':method,'retained_source_field':proof['field']})
    for proof in proofs:
        context=clean(proof.get('context'))
        if _retained_url_key(proof['url']) not in legal_urls or proof.get('field') not in ('identity_match','contacts') or legal.lower() not in context.lower() or len(context)>700 or not safe(context):continue
        if proof.get('field')=='identity_match' and proof.get('value') is not True:continue
        # A suffix detected within the full legal name is not a second operator
        # here. Any independent occurrence still makes this passage ambiguous.
        remainder=re.sub(re.escape(legal),'',context,flags=re.I)
        if any(alias.lower() in remainder.lower() for alias in nested_aliases):continue
        for match in RETAINED_ROLE.finditer(context):
            suffix=context[match.end():]
            boundary=RETAINED_STOP.search(suffix)
            # Legacy identity/contact evidence is an arbitrary excerpt. Its
            # terminal word may be half a surname. Recover a name only when a
            # subsequent published field establishes its actual end boundary.
            if boundary is None:continue
            tail=suffix[:boundary.start()].strip(' :;,')
            parts=re.split(r'\s*(?:;|,|\sund\s|\sand\s|&)\s*',tail)
            names=[person_name(n) or _legal_literal_name(n) for n in parts]
            if not names or any(not n for n in names) or len(names)>6:continue
            for name in names:
                if not person_name(name):literal_keys.add(person_key(name))
                add(name,match.group(1),proof,'retained first-party legal context: explicit management label')
    # A retained representative claim may have lost a separately explicit
    # comma-postfixed office. Re-read only that same named legal-role proof;
    # this cannot infer a title from representation alone or another person.
    for proof in proofs:
        value=proof.get('value');context=clean(proof.get('context'))
        if proof.get('field')!='roles' or not isinstance(value,dict) or value.get('entity_type')!='person' or _retained_url_key(proof['url']) not in legal_urls or not safe(context):continue
        name=person_name(value.get('name'))
        if not name:continue
        match=re.search(r'\b(?:Vertreten durch|Represented by)\s*:\s*'+re.escape(name)+r'\s*,\s*('+RETAINED_DIRECTOR+r')\b',context,re.I)
        if match:add(name,match.group(1),proof,'retained legal-role context: exact named comma-postfixed office')
    established={person_key(r['name']):r['name'] for r in roles}
    for proof in proofs:
        value=proof.get('value');context=clean(proof.get('context'))
        if proof.get('field')!='contacts' or not isinstance(value,dict) or value.get('kind')!='email' or not 5<len(context)<=300 or not safe(context):continue
        email=value.get('value')
        if not valid_email(email) or GENERAL.match(email) or RESTRICTED.match(email) or value.get('association') in ('restricted_business_contact','conflicting_link_target'):continue
        if email.rsplit('@',1)[1].lower()!=host or len({m.group().lower() for m in EMAIL.finditer(context)})!=1:continue
        if any(p.get('field')=='contacts' and p.get('url')==proof['url'] and clean(p.get('context'))==context and isinstance(p.get('value'),dict) and p['value'].get('kind')=='email' and str(p['value'].get('value')).lower()!=email.lower() for p in proofs):continue
        pattern=r'(.{3,120}?)\s+('+RETAINED_DIRECTOR+r')\s+(?:(?:E-?Mail|Email)\s*:?\s*)?('+EMAIL.pattern+r')(?:\s+(?:(?:Telefon|Tel\.?|Phone|Mobil)\s*:?\s*)?\+?[\d ()/.\-‐‑‒–—]{7,50})?'
        match=re.fullmatch(pattern,context,re.I)
        if not match or match.group(3).lower()!=email.lower():continue
        name=person_name(match.group(1)) or _legal_literal_name(match.group(1))
        if not name or person_key(name) not in established:continue
        add(established[person_key(name)],match.group(2),proof,'retained named contact context corroborated by first-party legal management',email)
    return roles,recovered,literal_keys


def decision_makers_for(data,company_id=None):
    """Read stored facts safely; never modifies historical snapshots."""
    recovered_roles,recovered_proofs,literal_keys=_retained_management(data)
    if recovered_roles:
        data={**data,'roles':[*(data.get('roles') or []),*recovered_roles],'evidence':[*(data.get('evidence') or []),*recovered_proofs]}
    groups={}
    for role in data.get('roles') or []:
        if not isinstance(role,dict) or role.get('entity_type')!='person':continue
        name=person_name(role.get('name')) or (_legal_literal_name(role.get('name')) if person_key(role.get('name')) in literal_keys else None);raw_title=clean(role.get('title'))
        declared=[e for e in data.get('evidence') or [] if isinstance(e,dict) and e.get('field')=='roles'
                  and isinstance(e.get('value'),dict) and person_key(e['value'].get('name'))==person_key(role.get('name'))]
        if declared and all(unsafe_retained_role_proof(e) for e in declared):continue
        generated_suffix=' (general-partner context; relationship requires review)'
        relationship_uncertain=generated_suffix in raw_title
        title=raw_title.replace(generated_suffix,'')
        if not name or not category_for(title):continue
        key=person_key(name)
        group=groups.setdefault(key,{'company_id':company_id,'name':name,'title':title,'titles':[],'category':category_for(title),'email':None,'phone':None,'profile_url':None,
            'person_source_url':None,'position_source_url':None,'email_source_url':None,'phone_source_url':None,'context':None,'collected':None,'email_classification':'not_found',
            'salutation':None,'conflicts':[],'evidence':[],'email_candidates':[],'email_candidate_evidence':[],
            'phone_candidates':[],'phone_candidate_evidence':[],'attribution_version':CONTACT_VERSION})
        if title not in group['titles']:group['titles'].append(title)
        if category_for(title)=='executive':group['category']='executive'
        elif group['category'] not in ('executive','managing_director') and category_for(title)=='managing_director':group['category']='managing_director'
        proofs=[e for e in data.get('evidence') or [] if isinstance(e,dict) and isinstance(e.get('url'),str) and e['url'].startswith(('http://','https://')) and e.get('retrieved') and (
            (e.get('field')=='roles' and isinstance(e.get('value'),dict) and person_key(e['value'].get('name'))==key) or
            (e.get('field','').startswith('roles.') and name in str(e.get('context',''))) or
            (e.get('field')=='published_contact_candidate' and name in str(e.get('context',''))))]
        for e in proofs:
            copied=copy.deepcopy(e)
            if e.get('field') in ('roles.email','roles.phone') and not _safe_person_contact_proof(e):
                copied['classification']='needs_verification'
                copied['attribution_review_reason']='unsafe_legacy_pdf_proximity'
            if copied not in group['evidence']:group['evidence'].append(copied)
        role_proofs=[e for e in proofs if e['field']=='roles']
        position_proofs=[e for e in role_proofs if folded(clean(e['value'].get('title')).replace(generated_suffix,''))==folded(title)]
        role_source=role.get('source_url') or (role_proofs[0]['url'] if role_proofs else None)
        group['person_source_url']=group['person_source_url'] or role_source
        group['position_source_url']=group['position_source_url'] or (position_proofs[0]['url'] if position_proofs else None)
        group['context']=group['context'] or role.get('context') or (role_proofs[0].get('context') if role_proofs else None)
        group['collected']=group['collected'] or role.get('collected') or (role_proofs[0]['retrieved'] if role_proofs else None)
        for conflict in role.get('attribution_conflicts') or []:
            if conflict not in group['conflicts']:group['conflicts'].append(copy.deepcopy(conflict))
        if relationship_uncertain:
            conflict={'field':'company_relationship','context':'The legal notice describes general-partner management; attribution to this researched legal company needs verification.'}
            if conflict not in group['conflicts']:group['conflicts'].append(conflict)
        identity_uncertain=data.get('identity_match') is False or data.get('entity_attribution_reason') or any(c.get('field') in ('legal_identity','legal_name','registered_address','register_court','register_type','register_number','company_identity') for c in data.get('conflicts') or [] if isinstance(c,dict))
        if identity_uncertain:
            conflict={'field':'company_relationship','context':'The intended company identity or its publication is unresolved; this person-to-company association needs review.'}
            if conflict not in group['conflicts']:group['conflicts'].append(conflict)
        value=role.get('email')
        if value and valid_email(value) and not GENERAL.match(value) and not RESTRICTED.match(value):
            email_proofs=[e for e in proofs if e['field']=='roles.email' and str(e.get('value','')).casefold()==value.casefold() and name in str(e.get('context',''))]
            source=next((e for e in email_proofs if _safe_person_contact_proof(e)),None)
            if source and not _email_conflict(group['conflicts']) and not _email_conflict(role.get('attribution_conflicts') or []) and not data.get('entity_attribution_reason') and not THIRD.search(str(source.get('context',''))) and not PRIVATE.search(str(source.get('context',''))):
                if group['email'] and group['email'].casefold()!=value.casefold():
                    for address in (group['email'],value):
                        if address not in group['email_candidates']:group['email_candidates'].append(address)
                    group['conflicts'].append({'field':'email','context':'Different retained publications supply different personal emails; primary contact needs verification.'});group['email']=None
                elif not _email_conflict(group['conflicts']):
                    group['email']=value;group['email_source_url']=source['url'];group['email_classification']='publicly_attributed_work_email'
            else:
                group['email_candidates'].append(value)
                for proof in email_proofs:
                    if not _safe_person_contact_proof(proof):
                        candidate={'value':value,'reason_code':'unsafe_legacy_pdf_proximity','context':'Legacy PDF proximity alone does not establish this person-email association; exact-record re-extraction or an independent source is required.','source':copy.deepcopy(proof)}
                        if candidate not in group['email_candidate_evidence']:group['email_candidate_evidence'].append(candidate)
        for value in role.get('email_candidates') or []:
            if valid_email(value) and not GENERAL.match(value) and not RESTRICTED.match(value) and value not in group['email_candidates']:group['email_candidates'].append(value)
        phone=role.get('phone')
        if phone_available(phone):
            phone_proofs=[e for e in proofs if e['field']=='roles.phone' and phone_key(str(e.get('value','')))==phone_key(phone) and name in str(e.get('context',''))]
            source=next((e for e in phone_proofs if _safe_person_contact_proof(e)),None)
            if source and phone_key(phone) in _company_switchboards(data) and not _explicit_direct_phone(source.get('context'),phone):
                conflict={'field':'phone','context':'This number is also published as the company telephone; a person-specific direct line is not established.'}
                if conflict not in group['conflicts']:group['conflicts'].append(conflict)
                if group['phone'] and phone_key(group['phone'])==phone_key(phone):group['phone']=None;group['phone_source_url']=None
            elif source:group['phone']=phone;group['phone_source_url']=source['url']
            elif phone_proofs:
                for proof in phone_proofs:
                    if not _safe_person_contact_proof(proof):
                        if phone not in group['phone_candidates']:group['phone_candidates'].append(phone)
                        candidate={'value':phone,'reason_code':'unsafe_legacy_pdf_proximity','source':copy.deepcopy(proof)}
                        if candidate not in group['phone_candidate_evidence']:group['phone_candidate_evidence'].append(candidate)
        for attr,field in [('profile_url','roles.profile_url'),('salutation','roles.salutation')]:
            value=role.get(attr)
            if value and any(e['field']==field and e.get('value')==value for e in proofs):
                if attr=='profile_url' and group[attr] and group[attr]!=value:
                    old_host=urlsplit(group[attr]).hostname;new_host=urlsplit(value).hostname
                    if old_host==new_host:
                        group['conflicts'].append({'field':'person_identity','context':'Different public biography/profile identifiers are associated with this same name; identity requires review.'})
                        if group['email']:group['email_candidates'].append(group['email']);group['email']=None;group['email_source_url']=None
                    group.setdefault('profile_urls',[group[attr]]).append(value)
                else:group[attr]=value
    result=list(groups.values());emails={}
    for p in result:
        if p['email']:emails.setdefault(p['email'].casefold(),[]).append(p)
    for shared in emails.values():
        if len(shared)>1:
            for p in shared:
                p['email_candidates']=list(dict.fromkeys([*p['email_candidates'],p['email']]))
                p['email']=None;p['email_source_url']=None
                p['conflicts'].append({'field':'email','context':'The same mailbox is published for distinct named people; individual attribution requires review.'})
    generic=any(c.get('kind')=='email' and c.get('association')=='company' and valid_email(c.get('value')) and not RESTRICTED.match(c['value']) for c in data.get('contacts') or [])
    for p in result:
        if not p['email'] and p['email_candidate_evidence']:
            p['conflicts'].append({'field':'email','reason_code':'unsafe_legacy_pdf_proximity','context':'Retained PDF contact proximity is not sufficient individual attribution; the published candidate and its original source remain available for review.'})
        if not p['phone'] and p['phone_candidate_evidence']:
            p['conflicts'].append({'field':'phone','reason_code':'unsafe_legacy_pdf_proximity','context':'Retained PDF telephone proximity is not sufficient person-specific attribution; original evidence remains available for review.'})
        if not p['email']:
            p['email_classification']='needs_verification' if p['email_candidates'] or any(c.get('field')=='email' for c in p['conflicts']) else 'generic_company_email' if generic else 'not_found'
        p['title']=' / '.join(p['titles'])
        p['person_id']=hashlib.sha256(((company_id or data.get('website') or data.get('legal_name') or '')+'|'+person_key(p['name'])).encode()).hexdigest()[:24]
        p['review_status']='needs_review' if p['conflicts'] or not p['person_source_url'] or p['email_classification']=='needs_verification' else 'published_evidence'
        p['evidence_classification']=p['email_classification']
    from .decision_roles import decorate_person,decision_rank
    return sorted([decorate_person(person,data) for person in result],key=decision_rank)


def annotate_decision_makers(data,company_id=None):
    data['decision_makers']=decision_makers_for(data,company_id)
    data['contact_extractor_version']=CONTACT_VERSION
    return data
