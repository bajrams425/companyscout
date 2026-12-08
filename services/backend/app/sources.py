"""Trusted official metadata clients, isolated from untrusted crawler transport."""
import csv
import hashlib
import io
import json
import re
from urllib.parse import urljoin, urlsplit
import httpx
from bs4 import BeautifulSoup

STAC = 'https://stac.overturemaps.org/catalog.json'
TAXONOMY_PAGE = 'https://docs.overturemaps.org/guides/places/taxonomy-explorer/'
BKG_PAGE = 'https://gdz.bkg.bund.de/index.php/default/open-data/verwaltungsgebiete-1-250-000-stand-01-01-vg250-01-01.html'
OFFICIAL_HOSTS = {'stac.overturemaps.org', 'docs.overturemaps.org', 'labs.overturemaps.org', 'gdz.bkg.bund.de', 'daten.gdz.bkg.bund.de', 'sgx.geodatenzentrum.de', 'overturemaps-us-west-2.s3.us-west-2.amazonaws.com'}


class SourceUnavailable(RuntimeError):
    pass


def trusted_url(url):
    p = urlsplit(url)
    if p.scheme != 'https' or p.hostname not in OFFICIAL_HOSTS or p.username or p.password or p.port not in (None, 443):
        raise ValueError('Official source returned an unexpected download origin.')
    return url


def official_get(url, max_bytes=8_000_000):
    try:
        with httpx.Client(timeout=40, follow_redirects=False, trust_env=False) as client:
            with client.stream('GET', trusted_url(url)) as r:
                r.raise_for_status()
                chunks, total = [], 0
                for b in r.iter_bytes():
                    total += len(b)
                    if total > max_bytes:
                        raise ValueError('Official metadata exceeds download budget.')
                    chunks.append(b)
    except httpx.HTTPError as e:
        raise SourceUnavailable(f'Official source unavailable at {urlsplit(url).hostname}. Retry later or inspect its published source link. {type(e).__name__}') from e
    return b''.join(chunks)


def get_json(url):
    return json.loads(official_get(url))


def resolve_release(override=''):
    catalog = get_json(STAC)
    links = [x for x in catalog['links'] if x['rel'] == 'child']
    if override:
        chosen = next((x for x in links if f'/{override}/catalog.json' in x['href']), None)
    else:
        chosen = next((x for x in links if x.get('latest')), None)
        if not chosen and catalog.get('latest'):
            chosen = next((x for x in links if f"/{catalog['latest']}/catalog.json" in x['href']), None)
    if not chosen:
        raise ValueError('Requested published Overture release is unavailable in STAC. Configure a known available release for a new run.')
    release = get_json(chosen['href'])
    rid = release['id']
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}\.\d+', rid):
        raise ValueError('Unexpected release ID in official STAC.')
    places = next(x for x in release['links'] if x['rel'] == 'child' and x.get('title') == 'places')
    theme = get_json(places['href'])
    coll_link = next(x for x in theme['links'] if x['rel'] == 'child' and x.get('title') == 'place')
    collection = get_json(coll_link['href'])
    columns = {x['name'] for x in collection.get('table:columns', [])}
    required = {'id', 'names', 'taxonomy', 'geometry', 'bbox', 'sources'}
    if not required <= columns:
        raise ValueError(f'Incompatible Places schema: missing {sorted(required-columns)}. Update the source adapter; no empty success returned.')
    return {'release': rid, 'collection_url': coll_link['href'], 'collection': collection,
            'schema_columns': sorted(columns), 'schema': 'Places v2 taxonomy', 'licences': [x for x in collection['links'] if x['rel'] == 'license']}


def taxonomy():
    html = official_get(TAXONOMY_PAGE).decode()
    soup = BeautifulSoup(html, 'html.parser')
    links = [urljoin(TAXONOMY_PAGE, a['href']) for a in soup.select('a[href]') if a['href'].endswith('/taxonomy.csv')]
    if not links:
        raise ValueError('Official taxonomy CSV link unavailable. Review the taxonomy explorer.')
    raw = official_get(links[0])
    rows = list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
    if not rows or 'primary' not in rows[0]:
        raise ValueError('Official taxonomy CSV schema changed.')
    return {'keys': sorted({r['primary'] for r in rows}), 'url': links[0], 'sha256': hashlib.sha256(raw).hexdigest()}


def validate_taxonomy(keys, reference):
    unknown = set(keys) - set(reference['keys'])
    if not keys or unknown:
        raise ValueError(f'Unsupported taxonomy mappings: {sorted(unknown)}. Select exact keys from the official taxonomy; unfiltered discovery is disabled.')
