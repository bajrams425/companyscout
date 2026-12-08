"""Conservative discovery identity and transparent, deterministic crawl ordering."""
import copy
import math
import re
import unicodedata
from urllib.parse import urlsplit
from .network import normalize_url


def folded(value):
    text = unicodedata.normalize('NFKD', value or '').casefold()
    return re.sub(r'[^a-z0-9]+', ' ', ''.join(c for c in text if not unicodedata.combining(c))).strip()


def website_info(candidate):
    usable, rejected = [], []
    for raw in candidate.get('websites') or []:
        try:
            if not isinstance(raw,str):raise ValueError('Website URL must be text.')
            url = normalize_url(raw)
            host=urlsplit(url).hostname.removeprefix('www.')
            if host in ('facebook.com','instagram.com','linkedin.com','twitter.com','x.com','google.com','google.de','bing.com','linktr.ee'):
                raise ValueError('Social, search or link-directory URL is not a company website.')
            if url not in usable: usable.append(url)
        except (ValueError, TypeError) as e:
            rejected.append({'value': str(raw)[:2000], 'reason': str(e)})
    return usable, rejected


def canonical_domain(url):
    try: return urlsplit(normalize_url(url)).hostname.removeprefix('www.')
    except (ValueError, TypeError): return None


def source_ids(c):
    return list(dict.fromkeys([c['source_id'], *c.get('source_ids', [])]))


def profile_strength(c, profiles):
    taxonomy = c.get('taxonomy') or {}
    keys = {k for p in profiles for k in p['taxonomy']}
    exact = int(taxonomy.get('primary') in keys) * 2
    broad = int(bool(keys.intersection((taxonomy.get('hierarchy') or []) + (taxonomy.get('alternates') or []))))
    named = any(folded(k) in folded(c.get('name')) for p in profiles for k in p['keywords'])
    return max(max(exact, broad, c.get('osm_profile_strength', 0)) + int(named), c.get('discovery_profile_strength', 0))


def priority(c, profiles):
    urls, _ = website_info(c)
    score=priority_details(c,profiles)['score']
    return (c.get('operating_status') == 'permanently_closed', not bool(urls),
            -score, -float(c.get('confidence') or 0), c['source_id'])


def priority_details(c,profiles):
    records=c.get('discovery_records') or [c]
    keys={k for p in profiles for k in p['taxonomy']}
    def category_signal(r):
        tax=r.get('taxonomy') or {}
        if tax.get('primary') in keys:return 32
        if keys.intersection(tax.get('alternates') or []):return 24
        if keys.intersection(tax.get('hierarchy') or []):return 12
        return {1:10,2:24,3:32}.get(r.get('osm_profile_strength'),0)
    category=max(map(category_signal,records),default=0)
    text=folded(' '.join(str(r.get(k) or '') for r in records for k in ('name','description'))+' '+ ' '.join(str((r.get('osm_tags') or {}).get('description') or '') for r in records))
    def matches(keyword):
        term=folded(keyword)
        if not term:return False
        if re.search(r'\b'+re.escape(term)+r'\b',text):return True
        # Compound spelling of multiword selected terms, never arbitrary substrings.
        return ' ' in term and bool(re.search(r'\b'+re.escape(term.replace(' ',''))+r'\b',text))
    matched=sorted({k for p in profiles for k in p['keywords'] if matches(k)})
    adapters={r.get('source_adapter') for r in records}
    geo=bool(c.get('geographic_match') and c.get('coordinates') and c.get('source_adapter') in ('osm','overture'))
    hint=c.get('cache_hint') or {}
    name_legal=bool(re.search(r'\b(?:gmbh|ug\s*haftungsbeschrankt|aktiengesellschaft|ag|ohg|kg|e\s*k)\b',folded(c.get('name'))))
    mapped_address=any(a.get('freeform') and a.get('postcode') and a.get('locality') for a in c.get('addresses') or [])
    signals={'business_category':category,'profile_keywords':min(12,6*len({folded(k).replace(' ','') for k in matched})),
             'usable_company_url':25 if website_info(c)[0] else 0,'source_agreement':10 if {'overture','osm'}<=adapters else 0,
             'mapped_geography':9 if geo else 0,'cached_identity':6 if hint.get('identity') else 0,
             'mapped_address':3 if geo and mapped_address else 0,'legal_name_clue':12 if name_legal else 0,
             'cached_service_evidence':8 if hint.get('profile') else 0,'recent_failed_crawl':-12 if hint.get('failed_crawl') else 0}
    return {'version':'2026-11-02.1','score':sum(signals.values()),'signals':signals,'matched_keywords':matched,
            'cache_collected':hint.get('collected'),'note':'Discovery clues only; source agreement can share upstream origins. No signal establishes qualification.'}


def saved_order(c):
    """Freeze the discovery decision, including across ranking releases/recovery."""
    if c.get('queue_order') is not None:return (0,c['queue_order'])
    return (1,c.get('operating_status')=='permanently_closed',not bool(website_info(c)[0]),
            -(c.get('priority') or {}).get('score',0),-float(c.get('confidence') or 0),c['source_id'])


def distance(a, b):
    if not a.get('coordinates') or not b.get('coordinates'): return float('inf')
    x, y = a['coordinates']; u, v = b['coordinates']
    return math.hypot((x-u)*math.cos(math.radians((y+v)/2))*111320, (y-v)*111320)


def same_identity(a, b):
    # A domain, brand substring or proximity alone never identifies a company.
    reg = ('register_court', 'register_type', 'register_number')
    ar, br = [folded(a.get(k)) for k in reg], [folded(b.get(k)) for k in reg]
    if all(ar) and all(br): return ar == br
    an, bn = folded(a.get('legal_name') or a.get('name')), folded(b.get('legal_name') or b.get('name'))
    if not an or an != bn: return False
    au, _ = website_info(a); bu, _ = website_info(b)
    domains_a = {canonical_domain(x) for x in au}
    domains_b = {canonical_domain(x) for x in bu}
    if not domains_a.intersection(domains_b): return False
    def addresses(c):
        return {folded(' '.join(str(x.get(k) or '') for k in ('freeform', 'postcode', 'locality')))
                for x in c.get('addresses') or [] if x.get('freeform') and (x.get('postcode') or x.get('locality'))}
    return bool(addresses(a).intersection(addresses(b))) or distance(a, b) <= 100


def merge_candidates(records, profiles):
    groups = []
    # Stable order; full pairwise agreement prevents transitive domain bridges.
    for record in sorted(records, key=lambda c: (c.get('source_adapter') != 'overture', c['source_id'])):
        group = next((g for g in groups if all(same_identity(record, other) for other in g)), None)
        if group is None: groups.append([record])
        else: group.append(record)
    merged = []
    for group in groups:
        c = copy.deepcopy(group[0])
        c['source_ids'] = list(dict.fromkeys(sid for r in group for sid in source_ids(r)))
        c['discovery_records'] = copy.deepcopy(group)
        c['sources'] = [s for r in group for s in r.get('sources', [])]
        c['websites'] = list(dict.fromkeys(url for r in group for url in r.get('websites') or []))
        c['deduplication'] = 'corroborated identity' if len(group) > 1 else 'single record'
        c['discovery_profile_strength']=max(profile_strength(r,profiles) for r in group)
        states={r.get('operating_status') for r in group if r.get('operating_status')}
        if 'open' in states and 'permanently_closed' in states:c['operating_status']='conflicting_source_status'
        c['priority'] = {'profile_strength': profile_strength(c, profiles), 'usable_website': bool(website_info(c)[0])}
        merged.append(c)
    return sorted(merged, key=lambda c: priority(c, profiles))


def audit_row(candidate, run):
    c=candidate.data
    fields={'source_id','source_adapter','name','legal_name','websites','coordinates','addresses','taxonomy','osm_tags','sources','release','discovered','confidence','operating_status'}
    records=[{k:v for k,v in r.items() if k in fields} for r in c.get('discovery_records') or [c]]
    return {'source_id':candidate.source_id,'status':candidate.status,'name':c.get('name'),
            'source_ids':source_ids(c),'websites':c.get('websites') or [],'priority':c.get('priority'),'queue_order':c.get('queue_order'),
            'processing_decision':c.get('processing_decision') or ((run.counters.get('crawl_stop_reason') or 'not_processed_run_'+run.status) if candidate.status=='pending' and run.status not in ('running','queued') else candidate.status),
            'crawl':c.get('crawl_decision'), 'source_records':records}
