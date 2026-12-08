"""Free Geofabrik regional extracts. No Overpass, search engine or paid service.

An administrator imports chosen small regional PBFs once; research uses only
these pinned local files. Nodes, ways and multipolygon relations are supported.
"""
import hashlib
import json
import time
from pathlib import Path
from urllib.parse import urlsplit, urljoin
from contextlib import contextmanager
import httpx
import osmium
from shapely import from_wkb
from shapely.geometry import Point, LineString, Polygon, shape
from .config import settings
from .db import now
from .candidates import folded, priority, website_info

ATTRIBUTION = '© OpenStreetMap contributors; ODbL 1.0; regional extract by Geofabrik'
LICENSE = 'https://opendatacommons.org/licenses/odbl/1-0/'
INDEX = 'https://download.geofabrik.de/index-v1.json'
VERSION = 'geofabrik-pbf-4'


def official(url):
    p = urlsplit(url)
    if p.scheme != 'https' or p.hostname != 'download.geofabrik.de' or p.username or p.password or p.port not in (None, 443):
        raise ValueError('Only the public Geofabrik HTTPS download host is allowed.')
    return url


@contextmanager
def regional_stream(client, url):
    for _ in range(4):
        response=client.send(client.build_request('GET',official(url)),stream=True)
        if response.status_code in (301,302,303,307,308):
            target=urljoin(url,response.headers.get('location',''))
            response.close(); url=official(target)
            continue
        try:
            response.raise_for_status()
            yield response
        finally: response.close()
        return
    raise ValueError('Geofabrik redirect limit exceeded.')


def regional_catalog():
    root = settings.data_dir / 'osm'
    return [json.loads(p.read_text()) for p in sorted(root.glob('*/manifest.json')) if (p.parent / 'region.osm.pbf').exists()]


def import_region(region):
    if not re_region(region): raise ValueError('Use a Geofabrik region ID such as berlin.')
    root = settings.data_dir / 'osm' / region
    root.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=40, follow_redirects=False, trust_env=False) as client:
        response = client.get(INDEX); response.raise_for_status()
        if len(response.content) > 8*1024**2: raise ValueError('Geofabrik index exceeds metadata budget.')
        feature = next((f for f in response.json()['features'] if f['properties']['id'] == region), None)
        if feature is None: raise ValueError('Unknown Geofabrik region ID.')
        url = official(feature['properties']['urls']['pbf'])
        temp = root / 'download.tmp'; used = 0; digest = hashlib.sha256(); started = time.monotonic()
        try:
            with regional_stream(client, url) as r, temp.open('wb') as f:
                r.raise_for_status()
                if int(r.headers.get('content-length', 0)) > settings.discovery_bytes: raise ValueError('Regional PBF exceeds download budget; choose a smaller region.')
                for chunk in r.iter_bytes(1024*1024):
                    used += len(chunk)
                    if used > settings.discovery_bytes or time.monotonic()-started > settings.discovery_seconds:
                        raise ValueError('Regional PBF exceeds byte/time budget; choose a smaller region.')
                    digest.update(chunk); f.write(chunk)
                modified = r.headers.get('last-modified')
            with osmium.io.Reader(osmium.io.File(str(temp), 'pbf'), osmium.osm.NOTHING) as reader:
                timestamp = reader.header().get('osmosis_replication_timestamp')
            manifest = {'region': region, 'name': feature['properties']['name'], 'geometry': feature['geometry'],
                        'url': str(r.url), 'requested_url': url, 'index': INDEX, 'sha256': digest.hexdigest(), 'bytes': used,
                        'last_modified': modified, 'data_timestamp': timestamp, 'imported': now().isoformat(),
                        'attribution': ATTRIBUTION, 'license': LICENSE, 'adapter': VERSION}
            temp.replace(root / 'region.osm.pbf')
            (root / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
            return {k:v for k,v in manifest.items() if k != 'geometry'}
        finally: temp.unlink(missing_ok=True)


def re_region(value):
    import re
    return bool(re.fullmatch(r'[a-z0-9][a-z0-9-]{0,80}', value))


SUPPORTED_KEYS = {'it_consultant', 'business_consulting', 'management_consulting', 'marketing_consultant', 'b2b_marketing_consultant',
                  'marketing_agency','advertising_agency','internet_marketing_service','automation_service'}


def validate_profiles(profiles):
    for p in profiles:
        if not set(p['taxonomy']) <= SUPPORTED_KEYS:
            raise ValueError('OpenStreetMap mapping unavailable for profile '+p['name']+'. Select Overture or an implemented consulting profile.')


def matched_tags(tags, profiles):
    keys = {k for p in profiles for k in p['taxonomy']}
    office = tags.get('office')
    detail = folded(' '.join(tags.get(k, '') for k in ('consulting', 'consultancy', 'it', 'description', 'name')))
    if 'automation_service' in keys and office in ('it','consulting') and any(term in detail for term in ('prozessautomatisierung','process automation','workflow automation','automatisierungsberatung')):return 3
    if 'it_consultant' in keys and office == 'it': return 1  # broad IT office, still needs website consulting evidence
    if 'it_consultant' in keys and office == 'consulting' and any(k in detail.split() for k in ('it', 'software', 'digitalisierung')): return 3
    if office == 'consulting' and keys.intersection({'business_consulting', 'management_consulting'}): return 2
    if office in ('advertising_agency', 'marketing') and keys.intersection({'marketing_consultant', 'b2b_marketing_consultant','marketing_agency','advertising_agency','internet_marketing_service'}): return 1
    return 0


def selected_regions(config):
    polygon = shape(config['geometry'])
    catalog = regional_catalog()
    # Require complete requested geometry coverage, not an intersecting extract
    # silently presented as coverage of an entire selected state.
    from shapely.ops import unary_union
    regions = [r for r in catalog if shape(r['geometry']).intersects(polygon)]
    if not regions or not unary_union([shape(r['geometry']) for r in regions]).buffer(0.00001).covers(polygon):
        raise ValueError('No imported Geofabrik extracts cover the selected region. Import an appropriate bounded regional PBF with: python -m app.osm_discovery import berlin (or another Geofabrik region ID).')
    return regions


def discover(payload):
    config = payload['config']; validate_profiles(config['profiles'])
    regions = payload.get('osm_regions') or selected_regions(config)
    cache_key=hashlib.sha256(json.dumps([VERSION,config['geometry'],config['profiles'],config['max_candidates'],[r['sha256'] for r in regions]],sort_keys=True).encode()).hexdigest()
    cache=settings.data_dir/'extracts'/('osm-'+cache_key+'.json')
    if cache.exists():
        saved=json.loads(cache.read_text()); saved['metrics']['cache_hit']=True; return saved
    polygon = shape(config['geometry']); found = {}; started = time.monotonic()
    counts = {'invalid_geometry': 0, 'matched_tags': 0, 'outside_region': 0}
    factory = osmium.geom.WKBFactory()

    class Handler(osmium.SimpleHandler):
        def __init__(self):
            super().__init__(); self.visited=0

        def add(self, kind, obj, point):
            tags = dict(obj.tags); strength = matched_tags(tags, config['profiles'])
            if not strength: return
            counts['matched_tags'] += 1
            if not polygon.covers(point): counts['outside_region'] += 1; return
            sid = f'osm:{kind}:{obj.id if kind != "relation" else obj.orig_id()}'
            if kind == 'way' and isinstance(obj, osmium.osm.Area): sid = f'osm:way:{obj.orig_id()}'
            websites = []
            for key in ('website', 'contact:website'):
                for value in tags.get(key, '').split(';'):
                    if value.strip() and value.strip() not in websites: websites.append(value.strip())
            address = {'freeform': ' '.join(tags.get(k, '') for k in ('addr:street', 'addr:housenumber')).strip(),
                       'postcode': tags.get('addr:postcode'), 'locality': tags.get('addr:city'), 'country': tags.get('addr:country', 'DE')}
            record = {'source_id': sid, 'name': tags.get('name'), 'legal_name': tags.get('official_name'),
                      'websites': websites, 'coordinates': [point.x, point.y], 'addresses': [address] if any(address.get(k) for k in ('freeform','postcode','locality')) else [],
                      'osm_tags': {k:v for k,v in tags.items() if k in ('name','official_name','office','consulting','consultancy','it','description','website','contact:website') or k.startswith('addr:')}, 'osm_profile_strength': strength, 'source_adapter': 'osm', 'geographic_match': True,
                      'discovered': now().isoformat(), 'release': current['data_timestamp'] or current['sha256'],
                      'sources': [{'dataset': 'OpenStreetMap', 'record_id': sid, 'url': 'https://www.openstreetmap.org/'+sid.removeprefix('osm:').replace(':','/'),
                                   'license': 'ODbL-1.0', 'license_url': LICENSE, 'attribution': ATTRIBUTION,
                                   'extract_url': current['url'], 'extract_sha256': current['sha256'], 'version': obj.version,
                                   'update_time': str(obj.timestamp), 'geometry_method': 'mapped point' if kind == 'node' else 'representative point of mapped geometry'}]}
            usable, rejected = website_info(record)
            record['website_diagnostics'] = {'usable': len(usable), 'rejected': rejected}
            found[sid] = record

        def node(self, obj):
            self.visited+=1
            if self.visited%50000==0 and time.monotonic()-started > settings.discovery_seconds: raise ValueError('OSM parsing deadline exceeded.')
            if obj.tags.get('office') not in ('it','consulting','advertising_agency','marketing'):return
            if matched_tags(dict(obj.tags), config['profiles']):
                if obj.location.valid(): self.add('node', obj, Point(obj.location.lon, obj.location.lat))
                else: counts['invalid_geometry'] += 1

        def way(self, obj):
            if obj.tags.get('office') not in ('it','consulting','advertising_agency','marketing'):return
            if not matched_tags(dict(obj.tags), config['profiles']): return
            try:
                coords = [(n.lon, n.lat) for n in obj.nodes]
                geometry = Polygon(coords) if obj.is_closed() and len(coords) >= 4 else LineString(coords)
                self.add('way', obj, geometry.representative_point())
            except (ValueError, osmium.InvalidLocationError): counts['invalid_geometry'] += 1

        def area(self, obj):
            if obj.tags.get('office') not in ('it','consulting','advertising_agency','marketing'):return
            if obj.from_way() or not matched_tags(dict(obj.tags), config['profiles']): return
            try: self.add('relation', obj, from_wkb(factory.create_multipolygon(obj)).representative_point())
            except (ValueError, RuntimeError): counts['invalid_geometry'] += 1

    for current in regions:
        path = settings.data_dir / 'osm' / current['region'] / 'region.osm.pbf'
        with path.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=current['sha256']: raise ValueError('Imported OSM PBF changed since its manifest was pinned. Reimport the region.')
        # A disk-backed node location index keeps larger regional files bounded.
        Handler().apply_file(str(path), locations=True, idx='sparse_file_array')
        if time.monotonic()-started > settings.discovery_seconds: raise ValueError('OSM parsing deadline exceeded; narrow the imported region.')
    candidates = sorted(found.values(), key=lambda c: priority(c, config['profiles']))
    # Local scanning already read the whole region. Retain missing-site records
    # in the audit pool, even when the run processes only its first 50 records.
    # An independent 1,000-record source ceiling bounds storage and dedup work.
    limit = 1000
    result={'candidates': candidates[:limit], 'metrics': {**counts, 'regional_matches': len(candidates),
            'regional_with_usable_websites': sum(bool(website_info(c)[0]) for c in candidates),
            'selected': min(limit, len(candidates)), 'omitted_by_source_cap': max(0, len(candidates)-limit),
            'omitted_without_usable_website': sum(not website_info(c)[0] for c in candidates[limit:]),
            'candidate_limit_reached': len(candidates)>limit, 'seconds': round(time.monotonic()-started,2),
            'network_requests': 0, 'cache_hit':False,'adapter': VERSION, 'extracts': [{k:v for k,v in r.items() if k!='geometry'} for r in regions]}}
    cache.parent.mkdir(parents=True,exist_ok=True)
    temp=cache.with_suffix('.tmp'); temp.write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8'); temp.replace(cache)
    return result


if __name__ == '__main__':
    import sys
    if sys.argv[1] == 'import': print(json.dumps(import_region(sys.argv[2]), ensure_ascii=False))
    else:
        result = discover(json.loads(Path(sys.argv[1]).read_text()))
        Path(sys.argv[2]).write_text(json.dumps(result, ensure_ascii=False), encoding='utf-8')
