"""Region-limited STAC -> bounded Range reads -> DuckDB -> polygon membership.

No global scan: STAC partition extents and Parquet bbox row-group statistics must
be present. Byte accounting includes repeated range reads, metadata and columns.
The parent supervises time, RSS and disk. LIMIT is only a result cap.
"""
import csv
import hashlib
import io
import json
import time
from pathlib import Path
import duckdb
import httpx
import pyarrow as pa
import pyarrow.parquet as pq
from shapely.geometry import Point, shape, box
from .config import settings
from .db import now
from .sources import get_json, trusted_url, validate_taxonomy
from .network import normalize_url
from .candidates import priority


class Budget:
    def __init__(self, limit):
        self.limit, self.used, self.requests = limit, 0, 0

    def charge(self, size):
        self.used += size
        self.requests += 1
        if self.used > self.limit:
            raise ValueError(f'Discovery byte budget exhausted ({self.used}/{self.limit}); narrow the geography.')


class RangeFile(io.RawIOBase):
    def __init__(self, url, size, budget):
        self.url, self.size, self.budget, self.pos = trusted_url(url), size, budget, 0
        self.client = httpx.Client(timeout=30, follow_redirects=False, trust_env=False)

    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.pos

    def seek(self, offset, whence=0):
        self.pos = offset if whence == 0 else self.pos + offset if whence == 1 else self.size + offset
        if not 0 <= self.pos <= self.size:
            raise ValueError('Invalid Parquet seek.')
        return self.pos

    def read(self, size=-1):
        size = min(self.size-self.pos, size if size >= 0 else self.size-self.pos)
        if size <= 0: return b''
        if size > self.budget.limit-self.budget.used:
            raise ValueError('Requested Parquet range exceeds remaining download budget.')
        end = self.pos+size-1
        with self.client.stream('GET', self.url, headers={'Range': f'bytes={self.pos}-{end}'}) as r:
            if r.status_code != 206 or not r.headers.get('content-range', '').startswith(f'bytes {self.pos}-'):
                raise ValueError('Official storage did not honour bounded Range request; full download refused.')
            chunks, received = [], 0
            for chunk in r.iter_bytes():
                received += len(chunk)
                if received > size: raise ValueError('Range response exceeded requested size.')
                chunks.append(chunk)
            self.budget.charge(received)
            result = b''.join(chunks)
        self.pos += len(result)
        return result

    def close(self):
        self.client.close()
        super().close()


def row_group_intersects(meta, bounds):
    stats = {}
    for i in range(meta.num_columns):
        col = meta.column(i)
        if col.path_in_schema in ('bbox.xmin', 'bbox.ymin'):
            if not col.statistics or not col.statistics.has_min_max:
                raise ValueError('Required spatial row-group statistics missing; refusing unbounded scan.')
            stats[col.path_in_schema] = (col.statistics.min, col.statistics.max)
    if len(stats) != 2:
        raise ValueError('Parquet bbox layout changed; update source adapter.')
    w, s, e, n = bounds
    return stats['bbox.xmin'][0] <= e and stats['bbox.xmin'][1] >= w and stats['bbox.ymin'][0] <= n and stats['bbox.ymin'][1] >= s


def discover(payload):
    started = time.monotonic()
    dataset, config = payload['dataset'], payload['config']
    keys = sorted({k for p in config['profiles'] for k in p['taxonomy']})
    validate_taxonomy(keys, dataset['taxonomy'])
    polygon = shape(config['geometry'])
    bounds = polygon.bounds
    cache_key = hashlib.sha256(json.dumps({'release': dataset['release'], 'geometry': config['geometry'], 'profiles':config['profiles'], 'limit': config['max_candidates'], 'adapter': 4}, sort_keys=True).encode()).hexdigest()
    cache = settings.data_dir / 'extracts' / f'{cache_key}.json'
    if cache.exists() and time.time()-cache.stat().st_mtime < settings.cache_days*86400:
        result = json.loads(cache.read_text())
        result['metrics']['cache_hit'] = True
        return result
    budget = Budget(settings.discovery_bytes)
    collection = dataset['collection']
    links = [x for x in collection['links'] if x['rel'] == 'item']
    # STAC defines no extent-array/item-link ordering contract. Inspect small
    # item metadata and select by its own bbox before any Parquet data access.
    if len(links)>1000: raise ValueError('STAC partition index exceeds the adapter metadata budget; update the source adapter.')
    chosen = links
    con = duckdb.connect(config={'memory_limit': '512MB', 'max_temp_directory_size': '256MB', 'threads': '1'})
    results, assets, groups = [], 0, 0
    seen = set()
    try:
        for link in chosen:
            item = get_json(link['href'])
            if not polygon.intersects(box(*item['bbox'])): continue
            asset = item['assets'].get('aws')
            if not asset or not asset.get('file:size'):
                raise ValueError('STAC data asset or size missing.')
            assets += 1
            with RangeFile(asset['href'], asset['file:size'], budget) as src:
                parquet = pq.ParquetFile(src)
                names = set(parquet.schema_arrow.names)
                if not {'id', 'taxonomy', 'names', 'geometry', 'bbox', 'sources'} <= names:
                    raise ValueError('Incompatible published Parquet Places schema.')
                taxonomy_field = parquet.schema_arrow.field('taxonomy').type
                if not all(k in [f.name for f in taxonomy_field] for k in ('primary', 'hierarchy', 'alternates')):
                    raise ValueError('Incompatible Places taxonomy struct.')
                columns = [x for x in ['id','names','taxonomy','basic_category','websites','emails','phones','addresses','sources','operating_status','confidence','bbox'] if x in names]
                for idx in range(parquet.num_row_groups):
                    if time.monotonic()-started > settings.discovery_seconds-5:
                        raise ValueError('Discovery deadline exceeded; narrow the selected region.')
                    if not row_group_intersects(parquet.metadata.row_group(idx), bounds): continue
                    groups += 1
                    table = parquet.read_row_group(idx, columns=columns, use_threads=False)
                    con.register('regional', table)
                    w, s, e, n = bounds
                    query = '''SELECT * FROM regional WHERE bbox.xmin BETWEEN ? AND ? AND bbox.ymin BETWEEN ? AND ?
                        AND (list_contains(?, taxonomy.primary) OR len(list_intersect(coalesce(taxonomy.hierarchy, []), ?))>0
                        OR len(list_intersect(coalesce(taxonomy.alternates, []), ?))>0)'''
                    ordering=[]
                    if 'websites' in names:ordering.append('CASE WHEN websites IS NOT NULL AND len(websites)>0 THEN 1 ELSE 0 END DESC')
                    if 'confidence' in names:ordering.append('confidence DESC NULLS LAST')
                    ordering.append('id ASC')
                    query+=' ORDER BY '+', '.join(ordering)
                    cursor = con.execute(query, [w, e, s, n, keys, keys, keys])
                    colnames = [d[0] for d in cursor.description]
                    for row in cursor.fetchall():
                        r = dict(zip(colnames, row))
                        x, y = r['bbox']['xmin'], r['bbox']['ymin']
                        if r['id'] in seen or not polygon.covers(Point(x, y)): continue
                        seen.add(r['id'])
                        r.update(source_id=r['id'], name=(r.get('names') or {}).get('primary'), coordinates=[x,y], release=dataset['release'], discovered=now().isoformat(), source_adapter='overture', geographic_match=True)
                        # Missing display names stay unknown; candidates remain reviewable.
                        results.append(r)
                        # Bound the in-memory reservoir, but choose by the same
                        # generic relevance evidence before applying the source cap.
                        if len(results)>=2*config['max_candidates']:
                            results=sorted(results,key=lambda c:priority(c,config['profiles']))[:config['max_candidates']]
                    con.unregister('regional')
    finally:
        con.close()
    results=sorted(results,key=lambda c:priority(c,config['profiles']))[:config['max_candidates']]
    result = {'candidates': results, 'metrics': {'bytes_downloaded': budget.used, 'range_requests': budget.requests, 'stac_assets': assets, 'row_groups': groups, 'seconds': round(time.monotonic()-started, 2), 'cache_hit': False,'selection':'All intersecting row groups within unchanged byte/time limits; relevance-ranked bounded reservoir before source cap. Not a city census.','regional_matches':len(seen),'omitted_by_source_cap':max(0,len(seen)-len(results)),'candidate_limit_reached':len(seen)>=config['max_candidates']}}
    cache.parent.mkdir(parents=True, exist_ok=True)
    temp = cache.with_suffix('.tmp')
    temp.write_text(json.dumps(result, ensure_ascii=False, default=str), encoding='utf-8')
    temp.replace(cache)
    return result


def import_csv(text, limit):
    rows = list(csv.DictReader(io.StringIO(text.lstrip('\ufeff'))))
    if not rows or len(rows) > limit or len(rows) > 1000:
        raise ValueError('CSV must contain 1 to the configured maximum number of rows.')
    if not {'name', 'website'} <= rows[0].keys():
        raise ValueError('CSV requires name,website headers. Optional: longitude,latitude,address.')
    if set(rows[0])-{'name','website','longitude','latitude','address'}:
        raise ValueError('CSV contains unsupported columns. Allowed: name,website,longitude,latitude,address.')
    results = []
    for i, row in enumerate(rows):
        if not row['name'].strip() or len(row['name']) > 300 or len(row['website']) > 2000:
            raise ValueError(f'Invalid CSV row {i+2}.')
        url = normalize_url(row['website']) if row['website'].strip() else None
        coords = None
        if row.get('longitude') or row.get('latitude'):
            try:
                coords = [float(row['longitude']), float(row['latitude'])]
                if not (5.5 <= coords[0] <= 15.6 and 47 <= coords[1] <= 55.2): raise ValueError()
            except (KeyError, TypeError, ValueError):
                raise ValueError(f'Invalid German coordinates on CSV row {i+2}.')
        results.append({'source_id': 'csv:'+hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest(), 'name': row['name'].strip(), 'websites': [url] if url else [], 'coordinates': coords, 'addresses': [{'freeform': row['address']}] if row.get('address') else [], 'sources': [{'dataset': 'authorised CSV import', 'record_id': str(i+2)}], 'discovered': now().isoformat(), 'source_adapter': 'csv', 'geographic_match': False})
    return results


if __name__ == '__main__':
    import sys
    data = json.loads(Path(sys.argv[1]).read_text())
    Path(sys.argv[2]).write_text(json.dumps(discover(data), ensure_ascii=False, default=str), encoding='utf-8')
