"""One sequential, resumable, bounded capture of the preselected twelve sites.

Run in a no-credential container with /audit bound to the frozen experiment.
Uses the actual production crawler; never sends mail or changes the database.
"""
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
from urllib.parse import urlsplit
import psutil
from app.config import settings

ROOT=Path('/audit');CAPTURES=ROOT/'captures'


def main():
    assert not any((settings.outreach_mailbox_access_enabled,settings.outreach_outbound_delivery_enabled,
                    settings.outreach_automatic_delivery_enabled,settings.outreach_enable_prospects))
    assert not settings.outreach_secrets_dir.exists(),'No mailbox credential directory may be mounted'
    plan=json.loads((ROOT/'followup-selection.json').read_text())
    assert len(plan['selected'])<=12 and plan['limits']['max_total_requests']==360
    if shutil.disk_usage(ROOT).free<512*1024**2:raise SystemExit('At least512MiB free audit storage is required')
    CAPTURES.mkdir(exist_ok=True);records=[];started=time.monotonic()
    if (ROOT/'capture-results.json').exists():records=json.loads((ROOT/'capture-results.json').read_text())['companies']
    completed={r['company_id'] for r in records};hosts={}
    for previous in records:
        hosts[(urlsplit(previous.get('website') or '').hostname or '').lower().removeprefix('www.')]=previous
    for selected in plan['selected']:
        if selected['company_id'] in completed:continue
        output=CAPTURES/(selected['company_id']+'.json');stats=Path(str(output)+'.stats')
        host=(urlsplit(selected.get('website') or '').hostname or '').lower().removeprefix('www.')
        record={**selected,'started':datetime.now(timezone.utc).isoformat(),'capture_path':str(output),'old_capture_reused':False}
        if not host:
            record.update(attempted=False,error='Missing website; no replacement selected',requests=0,pages=0)
        elif host in hosts:
            previous=hosts[host];record.update(attempted=False,requests=0,pages=previous.get('pages',0),
                capture_path=previous.get('capture_path'),old_capture_reused=True,error='Same host captured once; independent company-identity checks still required')
        elif output.exists() or stats.exists():
            # Never silently repeat a partially observed transport budget.
            partial=json.loads(stats.read_text()) if stats.exists() else {}
            record.update(attempted=False,error='Existing capture/partial checkpoint withheld from automatic recrawl',
                          requests=partial.get('requests',0),pages=0)
        else:
            record['attempted']=True;begin=time.monotonic();peak=0;cpu=0;failure=None
            log=CAPTURES/(selected['company_id']+'.log')
            with log.open('w') as stream:
                process=subprocess.Popen([sys.executable,'-m','app.crawler',selected['website'],'8',str(output),'30',str(stats)],
                    stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
                try:
                    while process.poll() is None:
                        if time.monotonic()-begin>min(180,settings.company_seconds+10):
                            failure='Bounded company process deadline reached';break
                        try:
                            proc=psutil.Process(process.pid);peak=max(peak,proc.memory_info().rss)
                            times=proc.cpu_times();cpu=max(cpu,times.user+times.system)
                        except psutil.NoSuchProcess:pass
                        if peak>512*1024**2:failure='512MiB crawler child memory budget reached';break
                        if sum(p.stat().st_size for p in CAPTURES.glob('*') if p.is_file())>300*1024**2:
                            failure='300MiB capture storage budget reached';break
                        time.sleep(.25)
                finally:
                    if process.poll() is None:
                        os.killpg(process.pid,signal.SIGTERM)
                        try:process.wait(timeout=4)
                        except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=4)
            crawl=json.loads(output.read_text()) if output.exists() else {}
            partial=json.loads(stats.read_text()) if stats.exists() else {}
            record.update(requests=crawl.get('requests',partial.get('requests',0)),pages=len(crawl.get('pages',[])),
                errors=crawl.get('errors',[]),error=failure or (None if process.returncode==0 else 'Crawler process failed; retained errors/checkpoint'),
                seconds=round(time.monotonic()-begin,2),peak_child_rss_mb=round(peak/1024**2,2),cpu_seconds=round(cpu,2),
                response_bytes=crawl.get('bytes',partial.get('bytes',0)),blocked=crawl.get('blocked',partial.get('blocked',0)),
                capture_sha256=hashlib.sha256(output.read_bytes()).hexdigest() if output.exists() else None)
            assert record['requests']<=30 and record['pages']<=8,'Production crawl exceeded experiment cap'
        records.append(record);hosts[host]=record
        result={'selection_sha256':plan['selection_sha256'],'companies':records,'requests':sum(r.get('requests',0) for r in records),
            'pages':sum(r.get('pages',0) for r in records if not r.get('old_capture_reused')),
            'seconds_this_invocation':round(time.monotonic()-started,2),'all_mail_locks_active':True,'real_emails_sent':0}
        assert result['requests']<=360
        (ROOT/'capture-results.json').write_text(json.dumps(result,indent=2,ensure_ascii=False))
        print(json.dumps({'city':record['city'],'company':record['company_name'],'pages':record.get('pages',0),
              'requests':record.get('requests',0),'seconds':record.get('seconds'),'error':record.get('error'),'errors':record.get('errors',[])},ensure_ascii=False),flush=True)


if __name__=='__main__':main()
