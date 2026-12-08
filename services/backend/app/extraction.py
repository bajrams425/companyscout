import copy
import hashlib
import json
import re
import unicodedata
from datetime import datetime,timezone
from urllib.parse import unquote
from bs4 import BeautifulSoup,Comment
from .db import now
from .quality import GENERAL,RESTRICTED,phone_key,phone_available,PERSON_LABEL
from .decision_makers import EMAIL

EXTRACTOR_VERSION = '2026-11-20.9'
ADVISORY=re.compile(r'\b(?:(?:it[ -]?|software|digitalisierungs|strategie|technologie)?beratung|beraten|consulting|advisory)\b',re.I)
CTA=re.compile(r'kostenlos\w*\s+(?:\w+\s+){0,2}beratung|beratung\s+anfragen|beratungsgespr[aä]ch|kontaktieren\s+sie\s+uns',re.I)

LEGAL = [
    ('GmbH & Co. KG', r'\bGmbH\s*&\s*Co\.?\s*KG\b'),
    ('UG (haftungsbeschränkt)', r'\bUG\s*\(haftungsbeschr[aä]nkt\)'),
    ('GmbH', r'\bGmbH\b'), ('OHG', r'\bOHG\b'), ('KG', r'\bKG\b'),
    ('AG', r'\bAG\b'), ('e.K.', r'\be\.?\s*K\.(?!\w)')]
REPRESENTATION=r'Vertreten durch(?:\s+(?:den|die))?(?:\s+(?:vertretungsberechtigten?\s+)?(?:Geschäftsführung|Geschäftsführer(?:in|innen)?|Gesellschafter(?:in)?|Vorstand))?'
ROLE_LABEL=r'(?:Geschaeftsfuehrer(?:in|innen)?|Geschaeftsfuehrung|Geschaeftsleitung|Geschäftsführende[rsn]?\s+Gesellschafter(?:in)?|Vertretungsberechtig(?:t)?(?:e[rsn]?)?(?:\s+Geschäftsführer(?:in|innen)?)?|Geschäftsführer(?:in|innen)?|Geschäftsführung|Managing Directors?|Managing Partners?|CEO|CFO|CTO|COO|CIO|CMO|CSO|CISO|Chief (?:Executive|Financial|Technology|Technical|Operating|Information(?: Security)?|Marketing|Strategy|Sales|Security) Officer|Vorstand(?:svorsitzende[rr]?)?|Board Member|Gesellschafter(?:in)?|Shareholders?|Inhaber(?:in)?|Owner|Gründer(?:in)?|Founder|'+REPRESENTATION+r'|Represented by)'
ROLE = re.compile('('+ROLE_LABEL+r')\s*[:\-–]?\s*(.+)', re.I)
PHONE_CHARS=r'[\d ()/\-‐‑‒–—]'
THIRD = re.compile(r'webdesign|hosting|datenschutzbeauftrag|data protection officer|rechtsanwalt|anwalt|website by|agentur für diese website', re.I)


def clean(s): return re.sub(r'\s+', ' ', s or '').strip()


def folding(s):
    s = str(s or '').replace('\u00ad','')
    return ''.join(c for c in unicodedata.normalize('NFKD', s.lower()) if not unicodedata.combining(c))


def keyword_text(s):
    return re.sub(r'[\s\-‐‑‒–—]+',' ',folding(s)).strip()


def keyword_position(text,keyword):
    words=keyword_text(keyword).split()
    suffix=r'(?:s(?:unternehmen|leistungen?|angebote?|haus))?' if keyword_text(keyword).endswith('beratung') else ''
    pattern=r'\b'+r'[\s\-‐‑‒–—]+'.join(re.escape(w) for w in words)+suffix+r'\b'
    match=re.search(pattern,folding(text))
    return match.start() if match else -1


def mask_brand(text,names):
    for name in names:
        base=name or ''
        for _,pattern in LEGAL:base=re.sub(pattern,'',base,flags=re.I)
        base=clean(base).strip(' &.,-')
        if len(base)>=4:
            text=re.sub(re.escape(base),lambda m:' '*len(m.group()),text,flags=re.I)
    return text


def visible_blocks(soup):
    # Text nodes inside <strong>/<a> are inline, not new paragraphs. Head titles
    # are metadata, never legal entity evidence.
    for node in list(soup.find_all(string=True)):
        if isinstance(node,Comment):node.extract()
        else:node.replace_with(re.sub(r'\s+',' ',str(node)))
    for br in list(soup.find_all('br')): br.replace_with('\n')
    # CMS dates/authorship are not part of the neighbouring legal name.
    for time_node in soup.find_all('time'):time_node.decompose()
    # A visibly labelled provider heading is metadata, even when marked up as
    # an inline <strong>/<span>. Keep the following company name separate.
    for label in soup.find_all(['strong','b','span','dt','label','th']):
        if clean(label.get_text(' ',strip=True)).rstrip(':').casefold() in ('anbieter','diensteanbieter','dienstanbieter'):
            label.insert_after('\n')
    for tag in soup.find_all(['p','div','section','article','address','li','h1','h2','h3','h4','h5','h6','tr','footer','header']): tag.append('\n')
    return [re.sub(r'\bv\s+ertreten(?=\s+durch\b)','Vertreten',clean(s),flags=re.I) for s in soup.get_text(' ',strip=False).splitlines() if clean(s)]


def company_name_line(line):
    # A CMS timestamp can share a block with the company name. Take only the
    # text following the complete ISO timestamp, never a suffix such as "00".
    line=re.sub(r'^.*?\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:[+-]\d{2}:\d{2}|Z)\s*','',line)
    line=re.sub(r'^(?:Impressum|Imprint|Legal notice|Firma|Company)\s*[:|–\-]\s*','',clean(line),flags=re.I)
    form=legal_form(line)
    if not form or len(line)>180 or re.search(r'komplementär|persönlich haft|vertreten durch|geschäftsführ|gesellschafter\s*:|shareholder\s*:|copyright|©|amtsgericht|registergericht|handelsregister|\bHR\s*[AB]\b|^Die Rechte|^Alle Rechte|(?:Impressum|Website).*?(?:erstellt|aktualisiert|generiert)|website by',line,re.I): return None
    pattern=next(p for n,p in LEGAL if n==form)
    match=re.match(r'([\wÄÖÜäöüß&.,+() /–\-]{2,150}?'+pattern+r')(?=$|[\s,;])',line,re.I)
    return clean(match.group(1)).strip(' ,:') if match else None


def entity_score(name, target, context=''):
    exact=folding(name)==folding(target)
    raw_tokens=lambda s:set(re.findall(r'\w+',folding(s)))-{'gmbh','kg','ag','co','ug','haftungsbeschrankt'}
    wanted=raw_tokens(target)
    overlap=len(wanted&raw_tokens(name))/len(wanted) if wanted else 0
    foreign=bool(re.search(r'\b(?:schweiz|switzerland|austria|österreich)\b',name,re.I))
    domestic=bool(re.search(r'\bDeutschland\b',name,re.I) or re.search(r'\b(?:HR\s*[AB]|Amtsgericht)\b',context))
    registered=bool(re.search(r'\b(?:HR\s*[AB]|Amtsgericht)\b',context))
    return (100 if exact else 0)+overlap*20+(5 if domestic else 0)+(8 if registered else 0)-(40 if foreign else 0)


def legal_name_key(name):
    # Hyphen/space typography is not an additional legal operator. Word
    # boundaries remain significant; distinct register claims still prevent
    # this equivalence from resolving an ambiguous operator selection.
    return re.sub(r'[\s\-‐‑‒–—]+',' ',folding(name)).strip()


def entity_scope(blocks,target):
    entries=[]
    for i,line in enumerate(blocks):
        name=company_name_line(line)
        if name and (i==0 or not re.search(r'gesellschafter|shareholder|komplementär',blocks[i-1],re.I)):
            entries.append((i,name))
    if not entries:return blocks,None,False
    ranked=[];claims={}
    for j,(i,name) in enumerate(entries):
        end=entries[j+1][0] if j+1<len(entries) else len(blocks)
        context=' '.join(blocks[i:min(end,i+12)])
        registers={re.sub(r'\s','',m.group()).casefold() for m in re.finditer(r'\bHR\s*[AB]\s*\d+(?:\s*[A-Z](?!\w))?',context)}
        courts=set()
        for line in blocks[i:min(end,i+12)]:
            court=re.search(r'\b(?:Amtsgericht|Registergericht)\b\s*:?\s*(?:Amtsgericht|AG)?\s*([^,;\d]{2,65})',line,re.I)
            if court:courts.add(re.sub(r'\s+',' ',court[1].split('HR')[0].strip()).casefold())
        claim=claims.setdefault(legal_name_key(name),{'registers':set(),'courts':set()})
        claim['registers'].update(registers);claim['courts'].update(courts)
        ranked.append((entity_score(name,target,context),i,end,name))
    contradictory={key for key,value in claims.items() if len(value['registers'])>1 or len(value['courts'])>1}
    ranked=[(score+(100 if legal_name_key(name)==legal_name_key(target) and folding(name)!=folding(target) and legal_name_key(name) not in contradictory else 0),i,end,name) for score,i,end,name in ranked]
    ranked.sort(key=lambda item:(-item[0],item[1]))
    best=ranked[0]
    different={folding(name) if legal_name_key(name) in contradictory else legal_name_key(name) for _,name in entries}
    if legal_name_key(best[3]) in contradictory:return [],None,True
    if len(ranked)>1 and ranked[1][0]==best[0] and (legal_name_key(ranked[1][3])!=legal_name_key(best[3]) or legal_name_key(best[3]) in contradictory):
        return [],None,True
    # Keep only the selected operator's legal block. Global privacy/footer text
    # cannot join a Swiss entity to the German register/management below it.
    own=[]
    for _,start,end,name in sorted(ranked,key=lambda item:item[1]):
        if legal_name_key(name)!=legal_name_key(best[3]):continue
        # The same legal operator is often repeated immediately before its
        # representation/register block. Preserve its earlier address block
        # as well; a repeated identical name is not a different company.
        for i in range(start+1,end):
            if re.fullmatch(r'Datenschutz|Copyright|EU-Streitschlichtung|Links|Unsere Leistungen',blocks[i],re.I):end=i;break
        own.extend(blocks[start:end])
    return own,best[3],bool(contradictory) or len(different)>1


def without_insurance_provider(blocks):
    own=[];excluded=[];insurance=False
    for line in blocks:
        # An inline permission sentence can contain an authority's full address
        # without a separate heading (e.g. "Erlaubnis ... Aufsichtsbehörde: IHK,
        # ..."). Exclude that explicitly foreign subject, not the following own
        # contact/branch block; an authority is not the researched company's office.
        if re.search(r'\b(?:Aufsichtsbehörde|Aufsichtsbehoerde|Zuständige Berufskammer|Zuständige Kammer)\s*:',line,re.I):
            excluded.append(line)
            if re.fullmatch(r'\s*(?:Zuständige\s+)?(?:Aufsichtsbehörde|Aufsichtsbehoerde|Berufskammer|Kammer)\s*:\s*',line,re.I):insurance=True
            continue
        if re.search(r'(?:Angaben.*(?:Berufs|Betriebs).*haftpflichtversicherung|Berufshaftpflichtversicherung|professional (?:indemnity|liability) insurance)',line.replace('\u00ad',''),re.I):insurance=True
        # Regulatory/chamber contact blocks are publications about an
        # explicitly different organisation, not the operator's own address.
        if len(line)<180 and re.search(r'^(?:(?:Zuständige\s+)?Aufsichtsbehörde\s*(?::|$)|Zuständige Kammer\s*(?::|$)|Berufsbezeichnung und berufsrechtliche Regelungen\s*$)',line,re.I):insurance=True
        if not legal_form(line) and len(line)<150 and re.search(r'^(?:Website|Webseite)\b.*(?:Konzeption|Umsetzung|Betreuung|Gestaltung|Programmierung)|^Webdesign\b|^Website by\b',line,re.I):insurance=True
        if insurance and re.fullmatch(r'Kontakt(?: aufnehmen)?|Contact(?: us)?|Haftung(?: für Inhalte)?|Urheberrecht|Copyright|Datenschutz',line,re.I):insurance=False
        (excluded if insurance else own).append(line)
    return own,excluded


def bounded_legal_blocks(soup,name,fallback):
    # Embedded legal notices must not absorb later FAQ/team sections. Select
    # the nearest bounded DOM container that actually holds this operator and
    # its register information; never infer a person from neighbouring cards.
    for node in soup.find_all(string=re.compile(re.escape(name))):
        parent=node.parent
        for _ in range(7):
            if parent is None or parent.name in ('body','html'):break
            context=clean(parent.get_text(' ',strip=True))
            if len(context)>6000:break
            if name in context and re.search(r'\bHR\s*[AB]\s*\d|\bRegistergericht\b|\bAmtsgericht\b',context):
                existing=[deobfuscate(clean(line)) for line in parent.get_text(' ',strip=False).splitlines() if clean(line)]
                scoped,selected,_=entity_scope(existing,name)
                if selected==name:
                    # A narrow register container may start at a repeated
                    # representation heading and omit the immediately earlier
                    # address of this exact same operator. Reattach only that
                    # explicit name/street/postcode pair, not later FAQ/team
                    # content or a neighbouring company's legal block.
                    addresses=[]
                    width=min(3,len(scoped))
                    starts=[i for i in range(len(fallback)) if width and fallback[i:i+width]==scoped[:width]]
                    earlier=fallback[:min(starts)] if starts else []
                    for index,line in enumerate(earlier[:-2]):
                        if legal_name_key(company_name_line(line))!=legal_name_key(name):continue
                        street,postal=earlier[index+1:index+3]
                        if not re.search(r'(?:straße|strasse|str\.|weg|platz|allee|ring|damm|ufer|gasse|chaussee)\s*\d+[a-zA-Z]?$',street,re.I):continue
                        if not re.fullmatch(r'(?:D[ -])?\d{5}\s+[A-ZÄÖÜ][\wÄÖÜäöüß .\-]{1,80}',postal):continue
                        if street not in addresses or postal not in addresses:addresses.extend([line,street,postal])
                    return addresses+scoped
            parent=parent.parent
    return fallback


def tokens(s):
    s = re.sub(r'\b(gmbh|co|kg|ag|ug|ohg|haftungsbeschränkt|consulting|beratung|und|the|germany|deutschland)\b', ' ', s or '', flags=re.I)
    return {x for x in re.findall(r'[a-z0-9äöüß]+', folding(s)) if len(x) >= 3}


def legal_form(text):
    for name, pattern in LEGAL:
        if re.search(pattern, text,re.I): return name
    return None


def deobfuscate(text):
    text = re.sub(r'\s*(?:\[at\]|\(at\)|\{at\})\s*', '@', text, flags=re.I)
    return re.sub(r'\s*(?:\[dot\]|\(dot\)|\{dot\}|\[punkt\])\s*', '.', text, flags=re.I)


def displayed_phones(text):
    """Literal visible telephone candidates; no country-code invention."""
    return [m.group().strip() for m in re.finditer(r'(?<!\w)(?:\+|00|0)\d[\d ()/.\-‐‑‒–—]{5,55}\d(?!\w)',clean(text)) if phone_available(m.group().strip())]


def phone_link_claim(anchor):
    target=unquote(str(anchor.get('href') or '').split(':',1)[-1].split('?',1)[0]).strip()
    visible=displayed_phones(anchor.get_text(' ',strip=True))
    mismatch=bool(phone_available(target) and visible and phone_key(target) not in {phone_key(p) for p in visible})
    return target,visible,mismatch


def mark_third_party_contacts(soup):
    # Explicit provider/support ownership governs only its DOM section. A
    # following heading at the same/higher level starts a separate section;
    # a generic own Support heading alone is never third-party evidence.
    label=re.compile(r'^(?:Support[- ]?Hotlines?\s+(?:der|von)\s+(?:jeweiligen\s+)?Anbieter|(?:Support|Hotlines?|Support contacts?)\s+(?:of|from|for)\s+(?:third[- ]party|external)\s+(?:providers?|vendors?)|(?:Drittanbieter|Externe Anbieter)\s*[-–:]?\s*(?:Support|Hotlines?|Kontakte))\s*$',re.I)
    for heading in soup.find_all(re.compile(r'^h[1-6]$')):
        title=clean(heading.get_text(' ',strip=True))
        if not label.fullmatch(title):continue
        level=int(heading.name[1])
        for sibling in heading.next_siblings:
            if getattr(sibling,'attrs',None) is None:continue
            if re.fullmatch(r'h[1-6]',sibling.name or '') and int(sibling.name[1])<=level:break
            sibling['data-companyscout-contact-scope']='third_party'
            sibling['data-companyscout-contact-reason']=title


def third_party_contact_scope(node):
    for parent in [node,*node.parents]:
        if getattr(parent,'attrs',None) and parent.get('data-companyscout-contact-scope')=='third_party':return parent.get('data-companyscout-contact-reason') or 'Explicit third-party support section'
    return None


def latest_source_collection(crawl):
    """Latest actual recorded page retrieval, without rewriting source dates."""
    dated=[]
    for page in crawl.get('pages') or []:
        value=page.get('retrieved') if isinstance(page,dict) else None
        if not isinstance(value,str) or not value.strip():continue
        try:
            parsed=datetime.fromisoformat(value.replace('Z','+00:00'))
            stamp=parsed.replace(tzinfo=parsed.tzinfo or timezone.utc).timestamp()
        except (ValueError,OverflowError,OSError):continue
        dated.append((stamp,value))
    return max(dated,key=lambda item:item[0])[1] if dated else None


def extract(candidate, crawl, profiles, allowed, geography=None):
    from .candidates import website_info
    usable_urls,_=website_info(candidate)
    processed=now().isoformat()
    source_collection=latest_source_collection(crawl)
    collected=source_collection or processed
    data = {'trading_name': candidate.get('name'), 'legal_name': None, 'website': (usable_urls or [None])[0],
            'legal_form': None, 'registered_address': None, 'locations': [], 'service_areas': [], 'services': [], 'profiles': [],
            'roles': [], 'contacts': [], 'register_court': None, 'register_type': None, 'register_number': None,
            'registration_status': 'not_checked', 'collected': collected, 'processed_at':processed,
            'collection_date_basis':'latest_dated_source' if source_collection else 'processing_time_no_dated_source','evidence': [], 'conflicts': [],
            'candidate_ids': list(dict.fromkeys([candidate['source_id'],*candidate.get('source_ids',[])])), 'sources': candidate.get('sources') or [], 'crawl': {k:v for k,v in crawl.items() if k != 'pages'},'extractor_version':EXTRACTOR_VERSION}
    data['legal_name_structure_corrections']=[]

    def evidence(field, value, page, snippet, method='DOM rules'):
        if value is None or value == '' or value == []: return
        entry = {'field': field, 'value': copy.deepcopy(value), 'url': page['url'], 'retrieved': page.get('retrieved'), 'method': method, 'context': clean(snippet)[:500]}
        if entry not in data['evidence']: data['evidence'].append(entry)

    def legal_address(value,page,snippet,method='legal-notice business address'):
        # First company address in each scoped legal publication. Other office
        # addresses remain locations, not competing registered-address claims.
        if not any(e['field']=='registered_address' and e['url']==page['url'] for e in data['evidence']):
            if not data['registered_address']:data['registered_address']=value
            evidence('registered_address',value,page,snippet,method)

    def discovery_page(record):
        sid=record['source_id']; adapter=record.get('source_adapter')
        url='https://explore.overturemaps.org/?id='+sid if adapter=='overture' else ('https://www.openstreetmap.org/'+sid.removeprefix('osm:').replace(':','/') if adapter=='osm' else 'dataset:'+sid)
        return {'url':url,'retrieved':record.get('discovered',collected)}
    source_page = discovery_page(candidate)
    evidence('trading_name', candidate.get('name'), source_page, candidate.get('name'), 'discovery record')
    evidence('website', data['website'], source_page, data['website'], 'discovery record')
    if candidate.get('coordinates'):
        location = {'kind': 'discovered_office' if candidate.get('source_adapter') in ('overture','osm') else 'imported_unverified_location', 'coordinates': candidate['coordinates'], 'addresses': candidate.get('addresses') or [], 'source_id': candidate['source_id']}
        data['locations'].append(location)
        evidence('locations', location, source_page, json.dumps(location, ensure_ascii=False), 'discovery record')
    for record in candidate.get('discovery_records',[]):
        if record['source_id']==candidate['source_id']:continue
        page=discovery_page(record)
        evidence('trading_name',record.get('name'),page,record.get('name'),'contributing discovery record')
        for url in record.get('websites') or []:evidence('website',url,page,url,'contributing discovery record')
        if record.get('coordinates'):
            loc={'kind':'discovered_office' if record.get('source_adapter') in ('overture','osm') else 'imported_unverified_location','coordinates':record['coordinates'],'addresses':record.get('addresses') or [],'source_id':record['source_id']}
            data['locations'].append(loc);evidence('locations',loc,page,json.dumps(loc,ensure_ascii=False),'contributing discovery record')

    pages = []
    metadata={}
    service_contexts={}
    document_pages=[p for p in crawl.get('pages',[]) if p.get('document_type') in ('pdf','vcard')]
    for page in crawl.get('pages', []):
        if page.get('document_type') in ('pdf','vcard'):continue
        soup = BeautifulSoup(page['html'], 'html.parser')
        for label in soup.find_all(['strong','b','span','dt','label','th']):
            label_text=clean(label.get_text(' ',strip=True)).rstrip(':')
            if label_text.casefold() not in ('anbieter','diensteanbieter','dienstanbieter'):continue
            sibling=label.find_next_sibling('td') if label.name=='th' else None
            context=clean((sibling or label.parent).get_text(' ',strip=True))
            if not sibling:
                context=re.sub(r'^'+re.escape(label_text)+r'\s*:?\s*','',context,flags=re.I)
            corrected=company_name_line(context)
            if corrected:
                data['legal_name_structure_corrections'].append({'label':label_text,'legal_name':corrected,
                    'url':page['url'],'retrieved':page.get('retrieved'),
                    'method':'explicit standalone legal-provider label adjacent to legal name',
                    'source_structure':'separate_provider_label_and_legal_name'})
        title=clean(soup.title.get_text(' ',strip=True)) if soup.title else ''
        description=soup.find('meta',attrs={'name':'description'})
        metadata[page['url']]='\n'.join(x for x in (title,description.get('content','') if description else '') if x)
        structured = []
        for script in soup.select('script[type="application/ld+json"]'):
            try:
                obj = json.loads(script.string or script.get_text())
                structured += obj if isinstance(obj, list) else [obj]
            except (ValueError, TypeError): pass
        for el in soup(['script','style','noscript','svg','form','head']): el.decompose()
        mark_third_party_contacts(soup)
        # Publicly displayed Cloudflare email obfuscation, no browser/security bypass.
        for el in soup.select('[data-cfemail]'):
            try:
                encoded=bytes.fromhex(el['data-cfemail'])
                decoded=''.join(chr(x^encoded[0]) for x in encoded[1:])
                if EMAIL.fullmatch(decoded): el.replace_with(decoded)
            except (ValueError,IndexError):pass
        blocks = [deobfuscate(x) for x in visible_blocks(soup)]
        text = '\n'.join(blocks)
        legal = bool(re.search(r'impressum|imprint|legal.notice', page['url'], re.I)) or bool(re.search(r'Angaben gemäß|Angaben nach|Registergericht', text, re.I))
        service_contexts[page['url']]=[]
        if not legal and not re.search(r'kontakt|contact|privacy|datenschutz|/blog/|/news/|/karriere/',page['url'],re.I):
            for el in soup.select('p, li, article, section, div')[:2000]:
                if el.find_parent(['footer','nav','header']):continue
                context=clean(el.get_text(' ',strip=True))
                if 20<=len(context)<=700 and not THIRD.search(context) and ADVISORY.search(context):
                    if context not in service_contexts[page['url']]:service_contexts[page['url']].append(context)
        pages.append((not legal, page, soup, text, blocks, structured))
    pages.sort(key=lambda x:x[0])
    fulltext = '\n'.join(p[3] for p in pages)
    multi_operator=False
    data['legal_notice_urls']=[p[1]['url'] for p in pages if not p[0]]
    data['entity_diagnostics']=[]
    for not_legal, page, soup, text, blocks, structured in pages:
        management_page=bool(re.search(r'/(?:[^/?#]+/)*(?:team|management|leadership|about(?:-us)?|unternehmen|ueber-uns|company)(?:[/#?\-]|$)',page['url'],re.I))
        own_role_cards=[]
        excluded_blocks=[]
        if management_page:
            for card in soup.select('.team-member, .person, [itemtype*="Person"]'):
                ancestors=[card,*card.parents]
                if any(el.name in ('blockquote','q') or re.search(r'testimonial|customer.?quote|client.?quote|review', ' '.join(el.get('class',[])),re.I) for el in ancestors if getattr(el,'attrs',None)):
                    continue
                own_role_cards.append(clean(card.get_text(' ',strip=True)))
        if not not_legal:
            names=[company_name_line(line) for line in blocks if company_name_line(line)]
            scoped_input,auxiliary_blocks=without_insurance_provider(blocks)
            blocks,selected_name,multiple=entity_scope(scoped_input,candidate.get('name') or '')
            if selected_name:blocks=bounded_legal_blocks(soup,selected_name,blocks)
            blocks,excluded_blocks=without_insurance_provider(blocks)
            excluded_blocks=list(dict.fromkeys([*auxiliary_blocks,*excluded_blocks]))
            for auxiliary in excluded_blocks:
                if re.search(r'\b\d{5}\s+',auxiliary) and re.search(r'\b(?:Aufsichtsbehörde|Aufsichtsbehoerde|Berufskammer|Versicherung|Insurance)\b',auxiliary,re.I):
                    evidence('published_third_party_address',{'association':'third_party_regulatory_or_provider','published_context':auxiliary},page,auxiliary,'explicit third-party subject; not a company office')
            data['entity_diagnostics'].append({'url':page['url'],'published_names':list(dict.fromkeys(names))[:15],'selected':selected_name,'multiple_operators':multiple,
                                             'excluded_auxiliary_entities':list(dict.fromkeys(company_name_line(line) for line in excluded_blocks if company_name_line(line) and legal_name_key(company_name_line(line))!=legal_name_key(selected_name)))})
            if not selected_name and excluded_blocks and names:
                data['entity_attribution_reason']='The retained evidence does not establish the relationship between the discovered trading name and a published own legal entity; explicitly labelled third-party providers are not company identity evidence.'
                data['entity_diagnostics'][-1]['unattributed_legal_name']=names[0]
            multi_operator=multi_operator or multiple
            if multiple or excluded_blocks:
                from html import escape
                soup=BeautifulSoup(''.join('<p>'+escape(line)+'</p>' for line in blocks),'html.parser')
                text='\n'.join(blocks)
                if multiple and not selected_name:
                    data['conflicts'].append({'field':'legal_name','url':page['url'],'context':'Several legal operators are equally plausible; no entity selected.'})
            if selected_name and not data['legal_name']:
                data['legal_name']=selected_name;data['legal_form']=legal_form(selected_name)
                evidence('legal_name',selected_name,page,selected_name)
                evidence('legal_form',data['legal_form'],page,selected_name)
            elif selected_name:
                evidence('legal_name',selected_name,page,selected_name)
                evidence('legal_form',legal_form(selected_name),page,selected_name)
            placeholder_types=[]
            if re.search(r'\b(?:Musterstra[ßs]e|Beispielstadt|Max Mustermann|Erika Mustermann)\b',text,re.I):placeholder_types.append('template name/address')
            if re.search(r'\bHR\s*[AB]\s*123456\b',text,re.I):placeholder_types.append('sequential example register number')
            if re.search(r'\b12345678\b',text):placeholder_types.append('sequential example phone')
            if len(placeholder_types)>=2:
                data['conflicts'].append({'field':'legal_identity','url':page['url'],'context':'Several independent template-like legal/contact markers: '+', '.join(placeholder_types)+'. Source review required; no registry search performed.'})
        # Legal identity: prefer explicit structured legalName or a complete legal-name line on a legal page.
        for obj in list(structured):
            if isinstance(obj, dict) and isinstance(obj.get('@graph'), list): structured.extend(obj['@graph'])
            if not isinstance(obj, dict): continue
            name = obj.get('legalName')
            brand=obj.get('name')
            wanted=tokens(candidate.get('name'))
            linked=isinstance(name,str) and isinstance(brand,str) and wanted and len(wanted&tokens(brand))/len(wanted)>=.75
            if linked and legal_form(name):
                data['explicit_operator_relationship']={'brand':brand,'legal_name':name,'url':page['url']}
                evidence('explicit_operator_relationship',data['explicit_operator_relationship'],page,json.dumps({'name':brand,'legalName':name},ensure_ascii=False),'JSON-LD name/legalName relationship')
            if isinstance(name,str) and legal_form(name) and entity_score(name,candidate.get('name') or '')>=10:
                if data['legal_name'] and legal_name_key(data['legal_name']) != legal_name_key(name): data['conflicts'].append({'field':'legal_name','value':name,'url':page['url']})
                elif not data['legal_name']:
                    data['legal_name'], data['legal_form'] = clean(name), legal_form(name)
                    evidence('legal_name', data['legal_name'], page, name, 'JSON-LD legalName')
                    evidence('legal_form', data['legal_form'], page, name, 'JSON-LD legalName')
            address=obj.get('address')
            addresses=address if isinstance(address,list) else [address] if isinstance(address,dict) else []
            for addr in addresses:
                if not isinstance(addr,dict) or not addr.get('streetAddress') or not addr.get('addressLocality'): continue
                location={'kind':'published_office','street':clean(str(addr['streetAddress'])),'postcode':str(addr.get('postalCode') or ''),'locality':clean(str(addr['addressLocality'])),'region':clean(str(addr.get('addressRegion') or '')),'country':addr.get('addressCountry'),'source_url':page['url']}
                if location not in data['locations']:
                    data['locations'].append(location)
                    evidence('locations',location,page,json.dumps(addr,ensure_ascii=False),'JSON-LD published address')
        if not not_legal:
            for i,line in enumerate(blocks):
                inline_address=re.fullmatch(r'([A-ZÄÖÜ][\wÄÖÜäöüß.\-]*(?:\s+[A-ZÄÖÜ][\wÄÖÜäöüß.\-]*){0,4}\s+\d+[a-zA-Z]?)\s*,\s*((?:D[ -])?\d{5})\s+([A-ZÄÖÜ][\wÄÖÜäöüß.\-]*(?:\s+[A-ZÄÖÜ][\wÄÖÜäöüß.\-]*){0,2})(?:,\s*(?:Deutschland|Germany))?',line)
                if inline_address:
                    street,postcode,city=inline_address.groups()
                    legal_address(clean(street+', '+postcode+' '+city),page,line,'single-block legal-notice business address')
                    loc={'kind':'published_office','street':street,'postcode':re.sub(r'\D','',postcode),'locality':city,'region':'','source_url':page['url']}
                    data['locations'].append(loc);evidence('locations',loc,page,line)
                labelled_address=re.search(r'(?:Adresse|Anschrift|Address)\s*:\s*([\wÄÖÜäöüß .\-]{3,90}?\s+\d+[\w /\-]{0,8})\s+((?:D[ -])?\d{5})\s+([A-ZÄÖÜ][\wäöüßÄÖÜ.\-]+(?:\s+(?!Deutschland\b|Germany\b|Telefon\b|Phone\b|Ansprechpartner\b)[A-ZÄÖÜ][\wäöüßÄÖÜ.\-]+){0,2})',line)
                if labelled_address:
                    street,postcode,city=labelled_address.groups()
                    legal_address(clean(street+', '+postcode+' '+city),page,line)
                    loc={'kind':'published_office','street':street,'postcode':re.sub(r'\D','',postcode),'locality':city,'region':'','source_url':page['url']}
                    data['locations'].append(loc);evidence('locations',loc,page,line)
                form = legal_form(line)
                if form and len(line) <= 200 and not re.search(r'haftung|komplementär|persönlich haft|vertreten durch|geschäftsführ|©|copyright|amtsgericht|registergericht|handelsregister|\bHR[AB]\b|(?:Impressum|Website).*?(?:erstellt|aktualisiert|generiert)|website by',line,re.I):
                    if not data['legal_name']:
                        # Restrict to company text ending with the legal form, excluding headings.
                        pattern = next(p for n,p in LEGAL if n == form)
                        match = re.search(r'([\wÄÖÜäöüß&.,+() /–\-]{2,150}?'+pattern+r')', line,re.I)
                        if match:
                            name = clean(match.group(0)).strip(' ,:')
                            data['legal_name'], data['legal_form'] = name, form
                            evidence('legal_name',name,page,line)
                            evidence('legal_form',form,page,line)
                reg = re.search(r'\b(HR\s*[AB]|GnR|PR)\s*[-.:]?\s*((?:[0-9]+[ \u00a0]*)+(?:[A-Z](?!\w))?)\b',line)
                if reg and not data['register_number']:
                    data['register_type']=re.sub(r'\s','',reg.group(1))
                    data['register_number']=re.sub(r'\s','',reg.group(2))
                    evidence('register_type',data['register_type'],page,line)
                    evidence('register_number',data['register_number'],page,line)
                elif not data['register_number']:
                    bare=re.search(r'\b(?:Handelsregister|Registernummer|Registereintrag)\s*:\s*([0-9]+(?:[ \u00a0]+[0-9]+)*)(?:\s|$)',line,re.I)
                    if bare:
                        data['register_number']=re.sub(r'\s','',bare.group(1))
                        evidence('register_number',data['register_number'],page,line,'explicit labelled number; register type unknown')
                court = re.search(r'(?:Amtsgericht|Registergericht\s*:?\s*(?:Amtsgericht)?|\bAG(?=\s+[A-ZÄÖÜ]))\s+([A-ZÄÖÜ][\wäöüßÄÖÜ .()\-]{2,70})',line)
                if court and not data['register_court']:
                    value = re.split(r'[,;]|\bHR[AB]\b|Register',court.group(1))[0].strip()
                    value=re.sub(r'^(?:Amtsgericht|AG)\s+','',value)
                    data['register_court'] = value
                    evidence('register_court',value,page,line)
                if re.search(r'\b\d{5}\s+[A-ZÄÖÜ]',line):
                    prev = blocks[i-1] if i else ''
                    if re.search(r'\d',prev) and re.search(r'straße|strasse|str\.|weg|platz|allee|ring|damm|ufer|gasse|chaussee|road|street',prev,re.I):
                        legal_address(clean(prev+', '+line),page,prev+' '+line)
                        address_match=re.search(r'\b(\d{5})\s+(.+)',line)
                        locality=re.split(r'\s*\(|\s+(?:Tel|Fax|Telefon|E-Mail|Deutschland|Germany)\b',address_match.group(2))[0].strip()
                        location={'kind':'published_office','street':prev,'postcode':address_match.group(1),'locality':locality,'region':'','source_url':page['url'],'claim':'Company-published business address in its legal notice; not registry verification.'}
                        if location not in data['locations']:
                            data['locations'].append(location);evidence('locations',location,page,prev+' '+line,'legal-notice business address')
        for i,line in enumerate(blocks):
            if THIRD.search(line): continue
            if multi_operator and not_legal:continue
            # Service-page testimonials describe customers too. Non-legal
            # role claims need an explicit first-party management/person card.
            # Non-legal leadership cards are parsed below with their DOM
            # boundaries intact. A CFO label at the end of one card must not
            # consume the next person's name from a flattened page.
            if not_legal:continue
            from .decision_makers import CARDS,person_name,LEGAL_PERSON_LABEL
            if re.fullmatch(ROLE_LABEL+r'\s*:?',line,re.I) and any(clean(line) in clean(card.get_text(' ',strip=True)) for card in soup.select(CARDS)):continue
            role = ROLE.match(line)
            role_context=line
            if re.fullmatch(ROLE_LABEL+r'\s*:?',line,re.I) and i+1<len(blocks):
                following=[]
                for next_line in blocks[i+1:i+13]:
                    value=next_line.strip(' ,;')
                    if LEGAL_PERSON_LABEL.fullmatch(value):break
                    # Validate every complete published name, preserving
                    # academic prefixes and lower-case surname particles.
                    bare=re.sub(r'\s*\((?:Geschäftsführung|Geschäftsführer(?:in)?|Managing Directors?)\)\s*$','',value,flags=re.I)
                    people=re.split(r'\s*(?:;|&|\sund\s|\sand\s|,\s(?=[A-ZÄÖÜ]))\s*',bare)
                    if not people or not all(person_name(n) for n in people):break
                    following.append(value)
                role=ROLE.match(line.rstrip(':')+': '+'; '.join(following or [blocks[i+1]]))
                role_context=' '.join([line,*(following or [blocks[i+1]])])
            if role:
                title, rest = role.groups()
                if not rest.strip() and i+1 < len(blocks): rest=blocks[i+1]
                joint=re.match(r'((?:Die\s+)?vertretungsberechtigten?\s+Gesellschafter)\s*:?\s+(.+)',rest,re.I)
                if joint:
                    title+=' '+joint.group(1);rest=joint.group(2)
                # A parenthesized management label after a complete list
                # applies to that explicitly published collective list.
                collective=re.fullmatch(r'(.+?)\s*\((Geschäftsführung|Geschäftsführer(?:in)?|Managing Directors?)\)\s*',rest,re.I)
                collective_title=None
                if collective:
                    bare,claim=collective.groups()
                    parts=re.split(r'\s*(?:;|&|\sund\s|\sand\s|,\s(?=[A-ZÄÖÜ]))\s*',bare)
                    if len(parts)>1 and all(person_name(n) for n in parts):rest=bare;collective_title=claim
                # When a label is isolated, the regex may not consume a name.
                separators=r'\s*(?:;|\sund\s|\sand\s|,\s(?=[A-ZÄÖÜ]))\s*'
                if not legal_form(rest):separators=r'\s*(?:;|&|\sund\s|\sand\s|,\s(?=[A-ZÄÖÜ]))\s*'
                name_parts = re.split(separators, rest)
                for name in name_parts:
                    suffix=re.fullmatch(r'(.+?)\s*\((geschäftsführende[rs]?\s+Gesellschafter(?:in)?|managing (?:partner|shareholder)|Geschäftsführung|Geschäftsführer(?:in)?)\)',name.strip(),re.I)
                    extra_title=collective_title
                    if suffix:name,extra_title=suffix.groups()
                    name = re.split(r'\b(?:E-?Mail|Tel(?:efon)?|Phone)\b|'+EMAIL.pattern, name, flags=re.I)[0].strip(' :–-')
                    if len(name)>120 or len(name)<4 or PERSON_LABEL.fullmatch(name) or re.search(r'\d|https?://',name): continue
                    is_org = legal_form(name) is not None or bool(re.match(r'^(?:Land|Stadt|Gemeinde|Handwerkskammer|Industrie.? und Handelskammer|IHK|Stiftung|Universität)\b',name))
                    if not is_org and not person_name(name): continue
                    if is_org and not re.search(r'gesellschafter|shareholder|owner|inhaber',title,re.I): continue
                    actual_title = title+(' ('+extra_title+')' if extra_title else '')
                    if data['legal_form'] == 'GmbH & Co. KG' and re.search(r'geschäftsführ|managing director', title,re.I):
                        actual_title += ' (general-partner context; relationship requires review)'
                    item={'name':name,'entity_type':'organisation' if is_org else 'person','title':actual_title,'email':None,'phone':None}
                    # Only same DOM person card can associate contact details; never borrow footer email.
                    for el in soup.select('.team-member, .person, [itemtype*="Person"]'):
                        card = clean(deobfuscate(el.get_text(' ',strip=True)))
                        if name in card and len(card)<1000:
                            email=EMAIL.search(card)
                            if email and not GENERAL.match(email.group()) and not RESTRICTED.match(email.group()):
                                item['email']=email.group().rstrip('.')
                                evidence('roles.email',item['email'],page,card)
                            phone=re.search(r'(?:Tel(?:efon)?|Phone|Mobil)\s*:?\s*(\+?'+PHONE_CHARS+r'{7,35})',card,re.I)
                            if phone:
                                item['phone']=phone.group(1).strip()
                                evidence('roles.phone',item['phone'],page,card)
                    if not any(r['name']==name and r['title']==actual_title for r in data['roles']):
                        data['roles'].append(item)
                        evidence('roles',item,page,role_context)
            # Support isolated role labels followed by names without merging entire document.
            elif re.fullmatch(r'(Geschäftsführer(?:in|innen)?|Geschäftsführung|Managing Directors?|CEO|Vorstand|Gesellschafter|Inhaber)\s*:',line,re.I) and i+1<len(blocks):
                blocks[i+1]=line+' '+blocks[i+1]
        for addr in soup.select('address'):
            context=clean(addr.get_text(' ',strip=True))
            if THIRD.search(context) or any(b in context for b in excluded_blocks if re.search(r'\d',b)): continue
            match=re.search(r'(\d{5})\s+([A-ZÄÖÜ][\wäöüßÄÖÜ.\-]+(?:\s+[A-ZÄÖÜ][\wäöüßÄÖÜ.\-]+){0,3})',context)
            if match:
                location={'kind':'published_office','address':context[:300],'postcode':match.group(1),'locality':match.group(2),'region':'','source_url':page['url']}
                if location not in data['locations']:
                    data['locations'].append(location)
                    evidence('locations',location,page,context,'DOM address element')
        third_party_phones={phone_key(p) for node in soup.select('[data-companyscout-contact-scope="third_party"]') for p in displayed_phones(node.get_text(' ',strip=True))}
        third_party_emails={m.group().casefold() for node in soup.select('[data-companyscout-contact-scope="third_party"]') for m in EMAIL.finditer(deobfuscate(node.get_text(' ',strip=True)))}
        uncertain_phone_keys=set()
        for a in soup.select('a[href^="mailto:"],a[href^="tel:"]'):
            if multi_operator and not_legal:continue
            href=a['href']
            typ='email' if href.lower().startswith('mailto:') else 'phone'
            raw_value=href.split(':',1)[1].split('?',1)[0].strip()
            value=unquote(raw_value).strip() if typ=='email' else raw_value
            context=clean(a.parent.get_text(' ',strip=True))
            if THIRD.search(context) or not value: continue
            if typ=='email' and not EMAIL.fullmatch(value): continue
            external=third_party_contact_scope(a)
            phone_visible=[];phone_mismatch=False
            if typ=='phone':
                value,phone_visible,phone_mismatch=phone_link_claim(a)
                if not phone_available(value):continue
            if external:
                item={'kind':typ,'value':value,'association':'third_party_provider','section':external}
                if typ=='phone':
                    third_party_phones.add(phone_key(value))
                    if phone_mismatch:item['publication_conflict']={'target':value,'visible':phone_visible}
                else:third_party_emails.add(value.casefold())
                evidence('published_third_party_contact',item,page,external+' | '+clean(a.get_text(' ',strip=True)),'explicitly labelled third-party provider contact; not company contact')
                continue
            shown={m.group().rstrip('.').casefold() for m in EMAIL.finditer(deobfuscate(a.get_text(' ',strip=True)))} if typ=='email' else set()
            mismatch=bool(shown and value.casefold() not in shown) if typ=='email' else phone_mismatch
            if mismatch:
                if typ=='phone':uncertain_phone_keys.update(phone_key(p) for p in [value,*phone_visible])
                conflict={'field':'contacts.'+typ,'url':page['url'],'context':('Published email link target differs from its visible address; no mailbox was silently selected.' if typ=='email' else 'Published telephone link target differs from its visible telephone number; the target was not accepted as a company telephone.'),'target':value,'visible':sorted(shown) if typ=='email' else phone_visible}
                if conflict not in data['conflicts']:data['conflicts'].append(conflict)
            if any(r.get(typ)==value for r in data['roles']): continue
            if not any(c['value']==value for c in data['contacts']):
                labelled_central=not not_legal and re.search(r'\b(?:E-?Mail|Email|Kontakt|Contact)\s*:',context+' '+str(a.previous_sibling or '')+' '+str(a.parent.previous_sibling or ''),re.I) and not any(part.lower() in value.split('@')[0].lower() for role in data['roles'] for part in role['name'].split() if len(part)>3)
                association='company' if typ=='phone' or GENERAL.match(value) or (typ=='email' and labelled_central and not RESTRICTED.match(value)) else 'unattributed_business_contact'
                if mismatch:association='conflicting_link_target'
                data['contacts'].append({'kind':typ,'value':value,'association':association})
                evidence('contacts',data['contacts'][-1],page,context)
                if raw_value!=value:
                    data['evidence'][-1]['value']={**data['evidence'][-1]['value'],'published_uri_value':raw_value}
        for line in blocks:
            if THIRD.search(line): continue
            if multi_operator and not_legal:continue
            phone=re.search(r'(?:Telefon|Tel\.?|Phone|T(?=\s*[:.]?\s*\+\d))\s*:?\s*(\+?'+PHONE_CHARS+r'{7,40})',line,re.I)
            if phone:
                value=phone.group(1).strip()
                if phone_key(value) not in third_party_phones|uncertain_phone_keys and not any(c['value']==value for c in data['contacts']):
                    item={'kind':'phone','value':value,'association':'company'};data['contacts'].append(item);evidence('contacts',item,page,line)
            for match in EMAIL.finditer(line):
                value=match.group().rstrip('.')
                if value.casefold() in third_party_emails:continue
                if any(c['value']==value for c in data['contacts']) or any(r.get('email')==value for r in data['roles']): continue
                central=not not_legal and re.match(r'^(?:E-?Mail|Email|Kontakt|Contact)\s*:\s*'+re.escape(value),line,re.I)
                if GENERAL.match(value) or (central and not RESTRICTED.match(value)):
                    data['contacts'].append({'kind':'email','value':value,'association':'company'})
                    evidence('contacts',data['contacts'][-1],page,line)
            geographic_words=['Deutschland','bundesweit','weltweit','DACH','Europa','Europe','international']+[a['name'] for a in (geography or {}).get('areas',[]) if a.get('name')]
            stated_area=any(re.search(r'\b'+re.escape(w)+r'\b',line,re.I) for w in geographic_words)
            area_label=bool(re.search(r'(?:Einzugsgebiet|Einsatzgebiet|Tätigkeitsgebiet|Service area)\s*:',line,re.I))
            offices_only=re.search(r'\b(?:Offices?|Standorte?|Niederlassung|Hauptsitz)\b',line,re.I) and not re.search(r'\b(?:bundesweit|deutschlandweit|weltweit|europaweit|ganz Deutschland|Service area|Einsatzgebiet|Einzugsgebiet)\b',line,re.I)
            area_activity=re.search(r'(?:tätig|betreuen|bedienen|serving|serve clients|service area|einsatzgebiet|tätigkeitsgebiet)\b',line,re.I)
            foreign_activity=re.search(r'\b(?:Partner|Anbieter|Lieferanten|Hersteller|Versicherer|Kunden|Kundinnen)\b.{0,240}\b(?:national|international|weltweit|europaweit|bundesweit)\b.{0,60}\b(?:tätig|aktiv)\b',line,re.I)
            own_service=re.search(r'\b(?:wir|unser Unternehmen)\b[^.!?]{0,120}\b(?:betreuen|bedienen|serving|serve clients)\b',line,re.I)
            if not offices_only and (stated_area or area_label) and area_activity and len(line)<400 and foreign_activity and not own_service:
                evidence('published_third_party_service_area',{'association':'third_party_subject','published_context':line},page,line,'partner/customer/provider activity is not company service-area evidence')
                continue
            if not offices_only and (stated_area or area_label) and area_activity and len(line)<400:
                if line not in data['service_areas']:
                    data['service_areas'].append(line)
                    evidence('service_areas',line,page,line)

    # A provider hotline repeated without ownership context on another page
    # does not become the researched company's general telephone. Keep the
    # repeated publication and the ownership disagreement visible. A separate
    # own central telephone with a different number remains unaffected.
    provider_phones={phone_key(e['value']['value']) for e in data['evidence'] if e.get('field')=='published_third_party_contact' and isinstance(e.get('value'),dict) and e['value'].get('kind')=='phone'}
    for contact in data['contacts']:
        if contact.get('kind')!='phone' or contact.get('association')!='company' or phone_key(contact['value']) not in provider_phones:continue
        contact['association']='third_party_or_shared_support'
        originals=[e for e in data['evidence'] if e.get('field')=='contacts' and isinstance(e.get('value'),dict) and e['value'].get('kind')=='phone' and phone_key(e['value']['value'])==phone_key(contact['value'])]
        providers=[e for e in data['evidence'] if e.get('field')=='published_third_party_contact' and isinstance(e.get('value'),dict) and e['value'].get('kind')=='phone' and phone_key(e['value']['value'])==phone_key(contact['value'])]
        conflict={'field':'contacts.phone_association','value':contact['value'],'context':'A telephone retained from another company page is also explicitly listed as third-party provider support; own-company ownership requires review.',
                  'company_page_urls':sorted({e['url'] for e in originals}),'provider_page_urls':sorted({e['url'] for e in providers})}
        contact['association_conflict']=copy.deepcopy(conflict)
        if conflict not in data['conflicts']:data['conflicts'].append(conflict)
        original=next(iter(originals),None)
        if original:evidence('contacts.association',contact,{'url':original['url'],'retrieved':original.get('retrieved')},original.get('context'),'also explicitly published as third-party provider support elsewhere; general-company ownership is not established')

    # Remove generic footer addresses from named contact records; person cards take priority.
    for role in data['roles']:
        if role['entity_type']!='person':continue
        for _,page,soup,_,_,_ in pages:
            for node in soup.find_all(string=re.compile(re.escape(role['name']))):
                card=node.parent
                for _ in range(4):
                    if card is None:break
                    context=clean(deobfuscate(card.get_text(' ',strip=True)))
                    if len(context)>700:break
                    if re.search(r'\bHR\s*[AB]\b|Registergericht|Angaben gem',context,re.I) or (data.get('legal_name') and data['legal_name'] in context):break
                    others=[r for r in data['roles'] if r['name']!=role['name'] and r['name'] in context]
                    emails={m.group().rstrip('.') for m in EMAIL.finditer(context) if not GENERAL.match(m.group()) and not RESTRICTED.match(m.group())}
                    if not others and len(emails)==1:
                        role['email']=next(iter(emails));evidence('roles.email',role['email'],page,context,'name and unique email in same bounded DOM card')
                        break
                    card=card.parent
    named_emails={r['email'] for r in data['roles'] if r['email']}
    data['contacts']=[c for c in data['contacts'] if c['kind']!='email' or c['value'] not in named_emails]
    folded=folding(fulltext)
    brand_names=[candidate.get('name'),data.get('legal_name')]
    profile_text=mask_brand(fulltext+'\n'+'\n'.join(metadata.values()),brand_names)
    exclusions=[x for p in profiles for x in p.get('exclusions',[]) if keyword_position(profile_text,x)>=0]
    for p in profiles:
        matches=[k for k in p['keywords'] if keyword_position(profile_text,k)>=0]
        contextual=[]
        if not matches:
            # German compound advisory nouns can be expressed as separate words
            # in one service card. Both concepts must be explicitly published;
            # software delivery alone, a nav label, or generic advice cannot pass.
            concept_rules={'softwareberatung':r'\bsoftware\w*','it beratung':r'\b(?:it|software|cloud|computer)\b','digitalisierungsberatung':r'\bdigitalisier\w*'}
            for keyword in p['keywords']:
                technical=concept_rules.get(keyword_text(keyword))
                if not technical:continue
                for url,contexts in service_contexts.items():
                    context=next((s for s in contexts if re.search(technical,mask_brand(s,brand_names),re.I) and ADVISORY.search(mask_brand(s,brand_names)) and not CTA.search(s)),None)
                    if context:
                        page=next(t[1] for t in pages if t[1]['url']==url)
                        contextual.append((keyword,page,context));break
            matches=list(dict.fromkeys(k for k,page,context in contextual))
        if matches:
            data['profiles'].append(p['name'])
            data['services'].extend(k for k in matches if k not in data['services'])
            for keyword,page,context in contextual:
                evidence('services',keyword,page,context,'explicit technology and advisory terms in same visible service block')
                evidence('profiles',p['name'],page,context,'explicit technology and advisory terms in same visible service block')
            for _,page,_,text,_,_ in pages:
                body=text
                text=text+'\n'+metadata[page['url']]
                for k in matches:
                    index=keyword_position(mask_brand(text,brand_names),k)
                    if index>=0:
                        method='profile keyword in company-site content' if keyword_text(k) in keyword_text(body) else 'profile keyword in company-site title/description'
                        evidence('services',k,page,text[max(0,index-80):index+len(k)+120],method)
                        evidence('profiles',p['name'],page,text[max(0,index-80):index+len(k)+120],method)
                        break
    candidate_tokens=tokens(candidate.get('name'))
    candidate_name=folding(candidate.get('name') or '')
    overlap=len(candidate_tokens & tokens(fulltext))/len(candidate_tokens) if candidate_tokens else 0
    identity=bool(candidate_tokens and overlap>=0.75)
    if candidate_name and candidate_name in folded: identity=True
    data['identity_match']=identity
    data['geographic_match']=bool(candidate.get('geographic_match') and candidate.get('source_adapter')=='overture')
    if identity:
        for _,page,_,text,_,_ in pages:
            if candidate_tokens & tokens(text):
                position=next((folding(text).find(token) for token in sorted(candidate_tokens) if token in folding(text)),0)
                evidence('identity_match',True,page,clean(text[max(0,position-60):position+250]),'candidate name tokens corroborated in company content')
    if geography and not data['geographic_match']:
        for loc in data['locations']:
            if loc['kind']!='published_office': continue
            for area in geography.get('areas',[]):
                if area.get('id','').startswith('municipality:') and folding(loc.get('locality',''))==folding(area['name']):
                    if area.get('same_name_count',1)==1 or (loc.get('region') and folding(loc['region']) in (folding(area.get('state','')),folding(area.get('district','')))):
                        data['geographic_match']=True
                if area.get('id','').startswith('state:') and folding(loc.get('region',''))==folding(area['name']): data['geographic_match']=True
        if not data['geographic_match'] and candidate.get('coordinates'):
            from shapely.geometry import shape,Point
            for loc in data['locations']:
                if loc['kind']!='published_office':continue
                for addr in candidate.get('addresses') or []:
                    supplied=folding(addr.get('freeform',''))
                    street=folding(loc.get('street') or loc.get('address','').split(loc.get('postcode') or '\x00')[0]).strip(' ,')
                    if street and street in supplied and loc.get('postcode') and loc['postcode'] in supplied and shape(geography['geometry']).covers(Point(*candidate['coordinates'])):
                        data['geographic_match']=True
    reasons=[]
    if candidate.get('operating_status')=='permanently_closed':
        outcome='excluded'; reasons.append('Overture reports permanently closed; this is not registry status.')
    elif exclusions:
        outcome='excluded'; reasons.append('Profile exclusions override matches: '+', '.join(exclusions))
    elif identity and data['legal_form'] and data['legal_form'] not in allowed:
        outcome='excluded'; reasons.append('Published legal form is outside the selected allowlist.')
    else:
        if not crawl.get('pages'): reasons.append('Website unavailable or missing; no website evidence obtained.')
        if not identity: reasons.append('Candidate-to-website identity is insufficiently corroborated.')
        if not data['geographic_match']: reasons.append('Selected-area office needs verification; imported coordinates alone are not independent office evidence.')
        if not data['profiles']: reasons.append('No selected business-profile evidence found on the company site.')
        if not data['legal_form']: reasons.append('Allowed legal form not explicitly established from company legal identity.')
        if data['conflicts']: reasons.append('Conflicting company identity evidence requires review.')
        if candidate.get('operating_status') not in (None,'open'):
            reasons.append('Discovery reports a temporary closure or suspect operating state; review current office evidence.')
        outcome='needs_review' if reasons else 'qualified'
    if data['register_number']:
        data['registration_status']='published_on_website'
    elif pages:
        data['registration_status']='details_not_found_on_website'
    data['outcome'],data['reasons']=outcome,reasons
    data['profile_exclusions']=exclusions
    data['profile_rules']=profiles
    data['ranking_reasons']=[label for yes,label in [(data['geographic_match'],'Discovered office inside selected polygon'),(identity,'Company identity corroborated'),(bool(data['profiles']),'Company-site service evidence'),(data['legal_form'] in allowed,'Published allowed legal form') ] if yes]
    data['rank']=int(data['geographic_match'])*1000+int(identity)*500+int(bool(data['profiles']))*200+int(data['legal_form'] in allowed)*100+min(99,len(data['evidence']))
    data['crawl']['page_count']=len(crawl.get('pages',[]))
    unique_contacts={}
    for contact in data['contacts']:
        key=(contact['kind'],phone_key(contact['value']) if contact['kind']=='phone' else contact['value'].casefold())
        if key not in unique_contacts or contact.get('association')=='company':unique_contacts[key]=contact
    data['contacts']=list(unique_contacts.values())
    from .decision_makers import enrich_leadership,annotate_decision_makers
    enrich_leadership(data,pages,document_pages)
    from .qualification import finalize
    return annotate_decision_makers(finalize(data,candidate,profiles,allowed,geography))


def identity_key(data, candidate_id):
    if all(data.get(k) for k in ('register_court','register_type','register_number')):
        text='DE|'+folding(data['register_court'])+'|'+data['register_type']+'|'+data['register_number'].replace(' ','')
    elif data.get('legal_name') and data.get('registered_address') and data.get('website'):
        from urllib.parse import urlsplit
        host=(urlsplit(data['website']).hostname or '').lower().removeprefix('www.')
        text='DE|'+folding(data['legal_name'])+'|'+folding(data['registered_address'])+'|'+host
    else:
        # A shared domain never establishes legal identity.
        text='source|'+candidate_id
    return hashlib.sha256(text.encode()).hexdigest()
