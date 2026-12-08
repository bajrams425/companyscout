"""Explicit administrator-only regional cache and bounded Osmium city cuts.

Searches never call this module or download regional PBFs. The ordinary 256 MiB
search/import budget is unchanged. Large regional data lives outside the search
catalog; only validated small city extracts become available to discovery.
"""
import fcntl
import hashlib
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
import httpx
import psutil
from shapely.geometry import shape,mapping
from sqlalchemy import select
from .config import settings
from .db import DB,Area,now
from .osm_discovery import INDEX,official,regional_stream,re_region,ATTRIBUTION,LICENSE

MAX_BYTES=768*1024**2
MIN_FREE=4*1024**3
DOWNLOAD_SECONDS=900
TOOL_SECONDS=600
TOOL_RSS=3*1024**3
MAX_WORK_DISK=2*1024**3


def digest(path,algorithm='sha256'):
    with path.open('rb') as stream:return hashlib.file_digest(stream,algorithm).hexdigest()


def run_tool(args,folder):
    started=time.monotonic();peak=0;cpu=0
    log=folder/'osmium.log'
    with log.open('wb') as err:
        process=subprocess.Popen(['osmium',*args],stdout=err,stderr=err,start_new_session=True)
        try:
            while process.poll() is None:
                try:
                    p=psutil.Process(process.pid);peak=max(peak,p.memory_info().rss);times=p.cpu_times();cpu=max(cpu,times.user+times.system)
                except psutil.NoSuchProcess:pass
                if time.monotonic()-started>TOOL_SECONDS or peak>TOOL_RSS:raise ValueError('Osmium time/memory ceiling exceeded.')
                if sum(p.stat().st_size for p in folder.iterdir() if p.is_file())>MAX_WORK_DISK:raise ValueError('Osmium temporary disk ceiling exceeded.')
                time.sleep(.25)
            if process.returncode:raise ValueError('Osmium failed: '+log.read_text(errors='replace')[-1500:])
        finally:
            if process.poll() is None:process.terminate()
            try:process.wait(timeout=5)
            except subprocess.TimeoutExpired:process.kill();process.wait()
    return {'seconds':round(time.monotonic()-started,2),'sampled_peak_rss_mb':round(peak/1024**2,1),'sampled_cpu_seconds':round(cpu,2)}


def prepare(region,area_id,refresh=False):
    if not re_region(region):raise ValueError('Invalid Geofabrik region ID.')
    if not shutil.which('osmium'):raise ValueError('Install the free osmium-tool system package first.')
    root=settings.data_dir/'osm-regional';root.mkdir(parents=True,exist_ok=True)
    # One download/cut at a time, including parallel administrator invocations.
    with (root/'prepare.lock').open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        return _prepare(root,region,area_id,refresh)


def _prepare(root,region,area_id,refresh):
    started=time.monotonic();space=shutil.disk_usage(root)
    if space.free<MIN_FREE:raise ValueError('Regional preparation requires at least 4 GiB free storage.')
    with DB() as db:
        area=db.get(Area,area_id)
        if area is None or area.kind!='municipality':raise ValueError('Select an imported municipality ID.')
        geometry=area.geometry;name=area.name
    parent=root/region;parent.mkdir(exist_ok=True)
    manifest_path=parent/'manifest.json';pbf=parent/'region.osm.pbf'
    reused=False;network_bytes=0
    if manifest_path.exists() and pbf.exists() and not refresh:
        manifest=json.loads(manifest_path.read_text())
        if pbf.stat().st_size>MAX_BYTES or digest(pbf)!=manifest['sha256']:raise ValueError('Regional cache integrity failure; explicit refresh required.')
        reused=True
    else:
        with httpx.Client(timeout=40,follow_redirects=False,trust_env=False) as client:
            with client.stream('GET',INDEX) as response:
                response.raise_for_status();body=bytearray()
                for chunk in response.iter_bytes():
                    body.extend(chunk)
                    if len(body)>8*1024**2:raise ValueError('Geofabrik index metadata ceiling exceeded.')
            feature=next((f for f in json.loads(body)['features'] if f['properties']['id']==region),None)
            if feature is None:raise ValueError('Unknown Geofabrik region.')
            if not shape(feature['geometry']).buffer(.00001).covers(shape(geometry)):raise ValueError('Regional polygon does not cover this municipality.')
            url=official(feature['properties']['urls']['pbf']);temp=parent/'download.tmp'
            download_start=time.monotonic();used=0;sha=hashlib.sha256();md5=hashlib.md5()
            try:
                with regional_stream(client,url) as response,temp.open('wb') as stream:
                    expected=int(response.headers.get('content-length',0))
                    if not 0<expected<=MAX_BYTES:raise ValueError('Regional download requires a known size within the explicit 768 MiB ceiling.')
                    pinned_url=official(str(response.url));modified=response.headers.get('last-modified')
                    checksum=client.get(official(pinned_url+'.md5'));checksum.raise_for_status()
                    if len(checksum.content)>4096:raise ValueError('Checksum response ceiling exceeded.')
                    expected_md5=checksum.text.split()[0].lower()
                    import re
                    if not re.fullmatch('[0-9a-f]{32}',expected_md5):raise ValueError('Invalid published MD5 checksum.')
                    for chunk in response.iter_bytes(1024**2):
                        used+=len(chunk)
                        if used>MAX_BYTES or time.monotonic()-download_start>DOWNLOAD_SECONDS:raise ValueError('Regional download byte/time ceiling exceeded.')
                        sha.update(chunk);md5.update(chunk);stream.write(chunk)
                if used!=expected or md5.hexdigest()!=expected_md5:raise ValueError('Regional size/published checksum mismatch.')
                check=run_tool(['fileinfo','--input-format','pbf','--extended',str(temp)],parent)
                manifest={'region':region,'name':feature['properties']['name'],'geometry':feature['geometry'],'url':pinned_url,'requested_url':url,'index':INDEX,
                          'bytes':used,'sha256':sha.hexdigest(),'published_md5':expected_md5,'last_modified':modified,'imported':now().isoformat(),
                          'attribution':ATTRIBUTION,'license':LICENSE,'download_seconds':round(time.monotonic()-download_start,2),'integrity_scan':check}
                temp.replace(pbf);manifest_path.write_text(json.dumps(manifest),encoding='utf-8');network_bytes=used
            finally:temp.unlink(missing_ok=True)
    if not shape(manifest['geometry']).buffer(.00001).covers(shape(geometry)):raise ValueError('Cached region does not cover municipality.')
    # Filtering all office-tagged objects with referenced members first avoids
    # allocating city membership sets for millions of irrelevant road nodes.
    # All currently supported discovery profiles require an office tag.
    filtered=parent/'offices.osm.pbf';filtered_manifest=parent/'offices.json'
    filter_key=manifest['sha256']+':nwr-office-v1'
    if filtered.exists() and filtered_manifest.exists() and json.loads(filtered_manifest.read_text()).get('key')==filter_key:
        filter_info=json.loads(filtered_manifest.read_text())
        if digest(filtered)!=filter_info['sha256']:raise ValueError('Office cache integrity failure.')
    else:
        filtered_temp=parent/'offices.tmp.osm.pbf';filtered_temp.unlink(missing_ok=True)
        try:
            filter_usage=run_tool(['tags-filter',str(pbf),'nwr/office','--output',str(filtered_temp)],parent)
            filter_info={'key':filter_key,'sha256':digest(filtered_temp),'bytes':filtered_temp.stat().st_size,'resources':filter_usage,'filter':'nwr/office; referenced members retained'}
            filtered_temp.replace(filtered);filtered_manifest.write_text(json.dumps(filter_info),encoding='utf-8')
        finally:filtered_temp.unlink(missing_ok=True)
    key=hashlib.sha256(json.dumps([manifest['sha256'],geometry,'office-smart-multipolygon-v2'],sort_keys=True).encode()).hexdigest()
    city_id='city-'+area_id.replace(':','-');city=settings.data_dir/'osm'/city_id;city.mkdir(parents=True,exist_ok=True)
    dest=city/'region.osm.pbf';city_manifest=city/'manifest.json'
    cut_reused=False
    if city_manifest.exists() and dest.exists() and json.loads(city_manifest.read_text()).get('extraction_key')==key:
        result=json.loads(city_manifest.read_text())
        if digest(dest)!=result['sha256']:raise ValueError('City cache integrity failure.')
        cut_reused=True
    else:
        poly=parent/'city.geojson';poly.write_text(json.dumps({'type':'Feature','properties':{},'geometry':geometry}),encoding='utf-8')
        temp=parent/'city.tmp.osm.pbf';temp.unlink(missing_ok=True)
        try:
            usage=run_tool(['extract','--polygon',str(poly),'--strategy','smart','--option','types=multipolygon','--output',str(temp),str(filtered)],parent)
            if temp.stat().st_size>settings.discovery_bytes:raise ValueError('City PBF exceeds the unchanged discovery import ceiling.')
            refs=run_tool(['check-refs',str(temp)],parent)
            import osmium
            with osmium.io.Reader(str(temp),osmium.osm.NOTHING) as reader:timestamp=reader.header().get('osmosis_replication_timestamp')
            result={'region':city_id,'name':name+' (local municipal Osmium extract)','geometry':geometry,'url':manifest['url'],'index':INDEX,
                    'sha256':digest(temp),'bytes':temp.stat().st_size,'data_timestamp':timestamp or manifest['last_modified'],'imported':now().isoformat(),
                    'attribution':ATTRIBUTION,'license':LICENSE,'adapter':'geofabrik-city-smart-1','extraction_key':key,
                    'parent_sha256':manifest['sha256'],'parent_bytes':manifest['bytes'],'area_id':area_id,'strategy':'office-tag filter with references; smart multipolygon extraction','filter_cache':filter_info,
                    'extraction_resources':usage,'reference_check':refs}
            temp.replace(dest);city_manifest.write_text(json.dumps(result),encoding='utf-8')
        finally:temp.unlink(missing_ok=True)
    audit={'region':region,'area_id':area_id,'regional_cache_reused':reused,'city_cache_reused':cut_reused,'network_pbf_bytes':network_bytes,
           'seconds':round(time.monotonic()-started,2),'disk_free_before':space.free,'disk_free_after':shutil.disk_usage(root).free,
           'limits':{'regional_bytes':MAX_BYTES,'download_seconds':DOWNLOAD_SECONDS,'tool_seconds':TOOL_SECONDS,'tool_rss_bytes':TOOL_RSS,'work_disk_bytes':MAX_WORK_DISK,'min_free_bytes':MIN_FREE},
           'regional_manifest':{k:v for k,v in manifest.items() if k!='geometry'},'city_manifest':{k:v for k,v in result.items() if k!='geometry'}}
    (root/'last-preparation.json').write_text(json.dumps(audit,indent=2),encoding='utf-8');return audit


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('region');p.add_argument('area_id');p.add_argument('--refresh',action='store_true')
    args=p.parse_args();print(json.dumps(prepare(args.region,args.area_id,args.refresh)))
