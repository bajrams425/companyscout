import hashlib
import json
import re
import tempfile
import zipfile
from collections import defaultdict
from pathlib import Path
from urllib.parse import urljoin
import pyogrio
from bs4 import BeautifulSoup
from pyproj import CRS, Transformer
from shapely import from_wkb, make_valid
from shapely.geometry import shape, mapping, box
from shapely.ops import transform, unary_union
from sqlalchemy import select,func,delete
from .db import Area, DB, now
from .sources import BKG_PAGE, official_get


def import_bkg():
    html = official_get(BKG_PAGE).decode()
    soup = BeautifulSoup(html, 'html.parser')
    urls = [urljoin(BKG_PAGE, a['href']) for a in soup.select('a[href]') if '.gpkg.' in a['href'] and a['href'].endswith('.zip')]
    if not urls:
        raise ValueError('No official GeoPackage ZIP link found; review the BKG product page.')
    raw = official_get(urls[0], max_bytes=150_000_000)
    date = re.search(r'Aktualitätsstand[^\d]*(\d{2}\.\d{2}\.\d{4})', soup.get_text(' ', strip=True))
    source = {'url': urls[0], 'product': BKG_PAGE, 'version': date.group(1) if date else None,
              'retrieved': now().isoformat(), 'sha256': hashlib.sha256(raw).hexdigest(),
              'licence': 'https://www.govdata.de/dl-de/by-2-0',
              'attribution': f'© BKG {now().year}, dl-de/by-2-0; Datenquellen: https://sgx.geodatenzentrum.de/web_public/gdz/datenquellen/datenquellen_vg_nuts.pdf',
              'modification': 'GF=4 land areas; transformed from source CRS to WGS84. Generalised 1:250,000.'}
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / 'source.zip'
        archive.write_bytes(raw)
        with zipfile.ZipFile(archive) as z:
            entries = [x for x in z.infolist() if x.filename.lower().endswith('.gpkg')]
            if len(entries) != 1 or entries[0].file_size > 700_000_000:
                raise ValueError('Unexpected BKG archive contents or size.')
            gpkg = Path(tmp) / 'source.gpkg'
            # No archive paths are extracted; only one selected payload, bounded.
            with z.open(entries[0]) as src, gpkg.open('wb') as out:
                while chunk := src.read(1024 * 1024):
                    out.write(chunk)
        layer_info = pyogrio.list_layers(gpkg)
        layers = [str(x[0]) for x in layer_info if 'Polygon' in str(x[1])]
        wanted = {}
        for suffix, kind in [('LAN', 'state'), ('KRS', 'district'), ('GEM', 'municipality')]:
            candidates = [x for x in layers if x.upper().endswith('_' + suffix) and not x.lower().startswith('v_')]
            if len(candidates) != 1:
                raise ValueError(f'BKG layer {suffix} missing or ambiguous. Available: {layers}')
            meta, table = pyogrio.read_arrow(gpkg, layer=candidates[0])
            if not meta.get('crs'):
                raise ValueError('Missing source CRS; refusing to assume WGS84.')
            crs = CRS.from_user_input(meta['crs'])
            convert = Transformer.from_crs(crs, 4326, always_xy=True).transform
            rows = table.to_pylist()
            fields = {k.upper(): k for k in table.column_names}
            for field in ('GF', 'ARS', 'AGS', 'GEN'):
                if field not in fields:
                    raise ValueError(f'BKG schema missing {field}.')
            groups = defaultdict(list)
            for row in rows:
                if int(row[fields['GF']]) != 4:
                    continue
                ars, ags = row[fields['ARS']], row[fields['AGS']]
                if not isinstance(ars, str) or not isinstance(ags, str):
                    raise ValueError('BKG administrative IDs must be source text to preserve leading zeros.')
                geom = from_wkb(row[meta.get('geometry_name') or 'wkb_geometry'])
                groups[ars].append((ags, row[fields['GEN']], transform(convert, make_valid(geom))))
            wanted[kind] = {ars: {'ags': values[0][0], 'name': values[0][1], 'geometry': unary_union([v[2] for v in values])} for ars, values in groups.items()}
            source['source_crs'] = crs.to_string()
        with DB() as db:
            imported = 0
            imported_ids=[]
            for kind in ('state', 'municipality'):
                for ars, item in wanted[kind].items():
                    state = next((v['name'] for a, v in wanted['state'].items() if a[:2] == ars[:2]), '')
                    district = next((v['name'] for a, v in wanted['district'].items() if a[:5] == ars[:5]), '')
                    db.merge(Area(id=f'{kind}:{ars}', ars=ars, ags=item['ags'], name=item['name'], kind=kind, state=state, district=district, geometry=mapping(item['geometry']), source=source))
                    imported_ids.append(f'{kind}:{ars}')
                    imported += 1
            db.execute(delete(Area).where(Area.id.not_in(imported_ids)))
            db.commit()
    return {'imported': imported, 'source': source}


def resolve_geometry(config, db):
    if config['geography_mode'] == 'bbox':
        geom = box(*config['bbox'])
        return mapping(geom), [{'name': 'Custom diagnostic bounding box', 'bbox': config['bbox']}]
    ids = list(set(config['area_ids']))
    areas = db.scalars(select(Area).where(Area.id.in_(ids))).all()
    if len(areas) != len(ids) or any(a.kind != config['geography_mode'] for a in areas):
        raise ValueError('Geography is not imported or selection mixes states and municipalities. Run: docker compose exec api python -m app.cli bootstrap-geography')
    return mapping(unary_union([shape(a.geometry) for a in areas])), [
        {'id': a.id, 'name': a.name, 'state': a.state, 'district': a.district, 'same_name_count':db.scalar(select(func.count()).select_from(Area).where(Area.kind==a.kind,Area.name==a.name)), 'source': a.source} for a in areas]
