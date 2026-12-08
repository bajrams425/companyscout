"""Post-query coverage diagnosis only. Never inserts/ranks discovery candidates."""
import hashlib,json,resource,signal,sys,time
from pathlib import Path
import osmium

resource.setrlimit(resource.RLIMIT_AS,(768*1024**2,768*1024**2));signal.alarm(300)
root=Path('/data/osm-regional/niedersachsen');pbf=root/'region.osm.pbf'
manifest=json.loads((root/'manifest.json').read_text())
with pbf.open('rb') as stream:assert hashlib.file_digest(stream,'sha256').hexdigest()==manifest['sha256']
started=time.monotonic();found=[];counts={'node':0,'way':0,'relation':0}
def compact(value):return ''.join(c for c in value.casefold() if c.isalnum())
class Handler(osmium.SimpleHandler):
    def check(self,kind,obj):
        counts[kind]+=1
        if not obj.tags:return
        fields=('name','official_name','brand','operator','website','contact:website')
        text=' '.join(obj.tags.get(k,'') for k in fields)
        if 'poleposition' not in compact(text):return
        tags={k:v for k,v in obj.tags if k in fields or k in ('office','consulting','consultancy','it','description') or k.startswith('addr:')}
        found.append({'source_id':f'osm:{kind}:{obj.id}','tags':tags,'coordinates':[obj.location.lon,obj.location.lat] if kind=='node' and obj.location.valid() else None})
    def node(self,obj):self.check('node',obj)
    def way(self,obj):self.check('way',obj)
    def relation(self,obj):self.check('relation',obj)
Handler().apply_file(str(pbf),locations=False)
print(json.dumps({'purpose':'Post-query name/domain diagnostic; no discovery input or production writes','source_sha256':manifest['sha256'],'source_url':manifest['url'],
                  'counts':counts,'matches':found,'seconds':round(time.monotonic()-started,2),'peak_rss_mib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,'limit_seconds':300,'limit_rss_mib':768}))
