"""Offline browser test worker. Explicit test-only command; no production bypass.

Uses real PostgreSQL, Valkey, RQ, extraction, qualification, snapshots and XLSX.
Only external discovery and crawler child outputs are replaced with labelled fixtures.
"""
import copy
import json
import re
import time
from pathlib import Path
from redis import Redis
from rq import Worker
from rq.serializers import JSONSerializer
from app import jobs
from app.db import DB,Run
from app.config import settings
from .fixtures import CANDIDATE,CRAWL


def fixture_child(module,args,run_id,seconds,memory_mb,temp_dir):
    time.sleep(3)
    if module=='app.discovery':
        with DB() as db:continuation='continuation' in db.get(Run,run_id).title
        candidates=[{**copy.deepcopy(CANDIDATE),'source_id':CANDIDATE['source_id']+('-'+str(i) if continuation else ''),'coordinates':[13.4+i*.002,52.52]} for i in range(3 if continuation else 1)]
        if continuation:
            for candidate in candidates:candidate['addresses']=[]
        Path(args[1]).write_text(json.dumps({'candidates':candidates,'metrics':{'offline_fixture':True,'bytes_downloaded':0}}),encoding='utf-8')
    elif module=='app.crawler':
        with DB() as db:executive='OFFLINE TEST executive contacts' in db.get(Run,run_id).title
        crawl=copy.deepcopy(CRAWL)
        if executive:
            for page in crawl['pages']:
                page['html']=page['html'].replace('Test Nordstern GmbH &amp; Co. KG','Test Nordstern GmbH').replace('HRA 12345','HRB 12345')
                page['html']=re.sub(r'<article class="team-member">.*?</article>','',page['html'],flags=re.S)
            crawl['pages'].append({'url':'https://fixture.example.org/team/','retrieved':'2026-01-01T00:00:00+00:00',
                'html':'<h1>Test Nordstern GmbH – Team</h1><article class="team-member"><h2>Anna Beispiel</h2><p>Geschäftsführer</p><a href="mailto:anna@fixture.example.org">anna@fixture.example.org</a><a href="tel:+4930123456">+4930123456</a></article><aside><a href="mailto:published-only@fixture.example.org">published-only@fixture.example.org</a></aside>'})
            crawl['requests']+=1
        Path(args[2]).write_text(json.dumps(crawl),encoding='utf-8')
    else: raise AssertionError('Unknown external test boundary')


if __name__=='__main__':
    print('OFFLINE TEST FIXTURE WORKER — never use for live research',flush=True)
    jobs.child=fixture_child
    jobs.resolve_release=lambda override='':{'release':'OFFLINE TEST FIXTURE','collection':{},'schema':'test fixture'}
    Worker(['research'],connection=Redis.from_url(settings.valkey_url),serializer=JSONSerializer).work()
