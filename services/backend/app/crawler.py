import asyncio
import json
import re
import threading
from pathlib import Path
from urllib.parse import urlsplit, urljoin
from urllib.robotparser import RobotFileParser
import scrapy
from scrapy.crawler import CrawlerProcess
from scrapy.http import HtmlResponse,Response
from scrapy.exceptions import IgnoreRequest


def link_priority(url, label):
    # A domain containing "consulting" must not turn every link into a service
    # candidate. Priorities describe page purpose, not arbitrary substrings.
    path=urlsplit(url).path.lower()
    # Profiles/brochures are eligible only on the already permitted first-
    # party crawl. A discovered LinkedIn URL is provenance, never a crawl target.
    host=(urlsplit(url).hostname or '').lower()
    if host=='linkedin.com' or host.endswith('.linkedin.com'):return 0
    label=re.sub(r'\s+',' ',label).strip().lower()
    combined=label+' '+path
    if re.search(r'impressum|imprint|legal.notice',combined):return 1000
    if re.search(r'\.(?:vcf|vcard)(?:\?|$)',url,re.I) or re.search(r'\bvcard\b',label):return 860
    if re.search(r'\.(?:pdf)(?:\?|$)',url,re.I) and re.search(r'brochure|brosch|company[-_ ]profile|unternehmensprofil|factsheet|ansprechpartner|contacts?|team|department|abteilung',combined):return 550
    professional_contact=re.search(r'(?:presse|press|events?|veranstaltung).*(?:contact|kontakt|ansprechpartner)|(?:contact|kontakt|ansprechpartner).*(?:presse|press|events?|veranstaltung)',combined)
    if professional_contact:return 820
    press_leadership=re.search(r'\b(?:ceo|cfo|cto|coo|cio|cmo|cso|chief|vorstand)\b|geschäftsführ|geschaeftsfuehr|ernennung|appoint',combined)
    if re.search(r'(?:presse|press|news|medien)',combined) and press_leadership:return 740
    if re.search(r'/(?:presse|press|medien|news)/?$',path):return 500
    # A company-published staff biography remains a person page even when its
    # CMS stores it below /blog/. Generic management/product posts stay out.
    if re.search(r'/(?:blog|news)/(?:team|people|mitarbeiter|leadership)/[^/]+/?$',path):return 850
    if re.search(r'/(?:department|departments|abteilung|abteilungen|sales|vertrieb|marketing|business-development|geschaeftsentwicklung)(?:[/#?.-]|$)',path) and re.search(r'contacts?|kontakt|ansprechpartner|team|people|mitarbeiter|leitung|leiter|director|manager',combined):return 840
    if re.search(r'/(?:biograph\w*|bio|staff|mitarbeiter)/[^/]+/?$',path):return 850
    if re.search(r'/(?:blog|news|karriere|career|training|trainings|referenzen|references|events|jobs|positionspapier|whitepaper|webinar)(?:/|\-|$)',path):return 0
    leadership=re.search(r'/(?:geschäftsführ\w*|geschaeftsfuehr\w*|leadership|management(?:[-_]team)?|vorstand|executives?|team|biograph\w*|vita|people|ueber-uns|über-uns|about(?:-us)?)(?:[/#?.-]|$)',path,re.I) or re.fullmatch(r'(?:our |unser )?(?:team|management|leadership|geschäftsführung|vorstand)',label,re.I)
    if leadership:return 850
    if re.search(r'kontakt|contact',combined):return 800
    if re.search(r'/(?:de/|en/)?(?:leistungen|services|beratung|consulting)/?$',path) or label in ('leistungen','services','it-beratung','beratung'):return 750
    if re.search(r'beratung|consult|leistung|/services/|/expertise/',path) or re.search(r'\bit[\s-]+(?:consulting|beratung)\b',label) or label in ('consulting','beratung'):return 600
    if re.search(r'über.uns|ueber.uns|/about/?$|/company/?$|standort|location',combined):return 400
    if re.search(r'geschäftsführ|/management/?$|/team/?$',combined):return 300
    return 0
from .network import fetch_once, normalize_url, FetchDenied
from .config import settings

CRAWLER_VERSION='2026-11-20.2'


def general_contact_index(url):
    path=urlsplit(url).path.lower().strip('/')
    path=re.sub(r'^(?:de|en|fr|ch)/','',path)
    return path in ('kontakt','contact','contact-us','kontaktieren-sie-uns')


def site_key(url):
    return (urlsplit(url).hostname or '').lower().removeprefix('www.')


class SafeHandler:
    """Scrapy download handler using connection-bound transport, including robots."""
    def __init__(self, crawler):
        self.crawler, self.robots = crawler, {}
        self.requests, self.byte_count = 0, 0
        self.errors = []

    @classmethod
    def from_crawler(cls, crawler): return cls(crawler)

    def fetch(self, url):
        total_requests=self.crawler.stats.get_value('actual_requests') or 0
        if total_requests >= self.crawler.settings.getint('ACTUAL_REQUEST_LIMIT'):
            raise FetchDenied('Per-company request budget reached.')
        self.requests=total_requests+1
        self.crawler.stats.set_value('actual_requests', self.requests)
        stats_path=self.crawler.settings.get('SCOUT_STATS_PATH')
        if stats_path: Path(stats_path).write_text(json.dumps({'requests':self.requests,'bytes':self.byte_count}),encoding='utf-8')
        trace=list(self.crawler.stats.get_value('request_manifest') or [])
        try:
            result = fetch_once(url, settings.crawler_user_agent)
        except Exception as e:
            trace.append({'url':url,'status':None,'error':str(e)[:250]})
            self.crawler.stats.set_value('request_manifest',trace)
            raise
        trace.append({'url':url,'status':result[0],'bytes':len(result[2]),'location':next((v for k,v in result[1].items() if k.lower()=='location'),None)})
        self.crawler.stats.set_value('request_manifest',trace)
        self.byte_count=(self.crawler.stats.get_value('response_bytes') or 0)+len(result[2])
        self.crawler.stats.set_value('actual_requests', self.requests)
        self.crawler.stats.set_value('response_bytes', self.byte_count)
        return result

    def perform(self, request):
        url = normalize_url(request.url)
        root = self.crawler.settings.get('SCOUT_ROOT')
        if site_key(url) != root:
            raise FetchDenied('Cross-site navigation/redirect refused; operator relationship needs review.')
        p = urlsplit(url)
        origin = f'{p.scheme}://{p.netloc}'
        if origin not in self.robots:
            robot_url = origin + '/robots.txt'
            for _ in range(4):
                status, headers, body = self.fetch(robot_url)
                headers = {k.lower(): v for k,v in headers.items()}
                if status in (301,302,303,307,308):
                    robot_url = normalize_url(urljoin(robot_url, headers.get('location','')))
                    if site_key(robot_url) != root: raise FetchDenied('Cross-site robots redirect refused.')
                    continue
                break
            else: raise FetchDenied('Robots redirect limit.')
            parser = RobotFileParser()
            if status in (404,410): parser.parse([])
            elif status == 200:
                robot_text=body.decode('utf-8',errors='replace')
                if re.search(r'<(?:html|form)\b',robot_text,re.I): raise FetchDenied('Robots URL returned an HTML/login page; crawling withheld.')
                parser.parse(robot_text.splitlines())
            else: raise FetchDenied(f'Robots unavailable ({status}); crawling withheld.')
            self.robots[origin] = parser
        robot = self.robots[origin]
        if not robot.can_fetch(settings.crawler_user_agent, url):
            raise FetchDenied('Path disallowed by robots.txt.')
        import time
        delay=max(0, robot.crawl_delay(settings.crawler_user_agent) or robot.crawl_delay('*') or 0)
        if delay>30: raise FetchDenied('Robots crawl-delay exceeds the bounded company deadline; crawling withheld.')
        time.sleep(delay)
        status, headers, body = self.fetch(url)
        if status in (429,500,502,503,504):
            retry_after=next((v for k,v in headers.items() if k.lower()=='retry-after'),None)
            try: backoff=float(retry_after) if retry_after else 3*(2**request.meta.get('retry_times',0))
            except ValueError: backoff=30
            if backoff>30: raise FetchDenied('Server requested a long retry delay; crawling withheld.')
            time.sleep(max(1,backoff))
        content_type = next((v for k,v in headers.items() if k.lower() == 'content-type'), '')
        is_pdf=body.startswith(b'%PDF-') or 'application/pdf' in content_type.lower()
        is_vcard=body.lstrip(b'\xef\xbb\xbf \r\n').upper().startswith(b'BEGIN:VCARD') or any(x in content_type.lower() for x in ('text/vcard','text/x-vcard','application/vcard'))
        if status==200 and (is_pdf or is_vcard):
            request.meta['scout_document_type']='pdf' if is_pdf else 'vcard'
            return Response(url,status=status,headers=headers,body=body,request=request)
        if status == 200 and content_type and not any(x in content_type.lower() for x in ('text/html','application/xhtml','text/plain')):
            raise FetchDenied('Unsupported company document type skipped.')
        return HtmlResponse(url, status=status, headers=headers, body=body, request=request)

    async def download_request(self, request):
        try:
            return await asyncio.to_thread(self.perform, request)
        except Exception as e:
            self.crawler.stats.inc_value('scout_blocked')
            self.errors.append(str(e)[:250])
            self.crawler.stats.set_value('scout_errors', self.errors[-20:])
            raise IgnoreRequest(str(e)) from e

    async def close(self): pass


class CompanySpider(scrapy.Spider):
    name = 'companyscout'

    def __init__(self, url, max_pages, output, **kwargs):
        super().__init__(**kwargs)
        self.url, self.max_pages, self.output = url, int(max_pages), output
        self.pages, self.failures, self.scheduled = [], [], {url}
        self.frontier={}
        self.link_manifest=[]

    def next_request(self):
        if len(self.pages)>=self.max_pages or len(self.scheduled)>=self.max_pages+4:return
        legal_done=any(link_priority(p['url'],'')==1000 for p in self.pages)
        contact_done=any(general_contact_index(p['url']) for p in self.pages)
        options=[(p,u,d) for u,(p,d) in self.frontier.items() if u not in self.scheduled and not (p==1000 and legal_done) and not (p==800 and contact_done and general_contact_index(u))]
        if not options:return
        preferred=urlsplit(self.url).path.strip('/').split('/')[0]
        preferred=preferred if preferred in ('de','en','ch','fr') else 'de'
        def order(item):
            segment=urlsplit(item[1]).path.strip('/').split('/')[0]
            penalty=400 if segment in ('de','en','ch','fr') and segment!=preferred else 0
            return (-item[0]+penalty,len(urlsplit(item[1]).path),item[1])
        priority,href,depth=sorted(options,key=order)[0]
        self.scheduled.add(href)
        yield scrapy.Request(href,callback=self.parse,errback=self.failure,priority=priority,meta={'scout_depth':depth})

    async def start(self):
        yield scrapy.Request(self.url, callback=self.parse, errback=self.failure)

    def failure(self, failure):
        self.failures.append(str(failure.value)[:250])
        yield from self.next_request() or []

    def parse(self, response):
        if response.status != 200:
            self.failures.append(f'HTTP {response.status}: {response.url}')
            yield from self.next_request() or []
            return
        document_type=response.meta.get('scout_document_type')
        if document_type:
            from .documents import pdf_payload,parse_vcard
            try:payload=pdf_payload(response.body) if document_type=='pdf' else parse_vcard(response.body)
            except (ValueError,RuntimeError) as exc:
                self.failures.append(str(exc)[:350]);yield from self.next_request() or [];return
            self.scheduled.add(normalize_url(response.url))
            self.pages.append({'url':response.url,'retrieved':__import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat(),**payload})
            yield from self.next_request() or []
            return
        text = ' '.join(response.css('body ::text').getall()).lower()
        if any(x in text[:20000] for x in ('verify you are human', 'captcha challenge', 'access denied', 'checking your browser')):
            self.failures.append('CAPTCHA/blocking page; no bypass attempted.')
            yield from self.next_request() or []
            return
        self.scheduled.add(normalize_url(response.url))
        self.pages.append({'url': response.url, 'html': response.text, 'retrieved': __import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat()})
        depth=response.meta.get('scout_depth',0)
        if depth >= 2:
            yield from self.next_request() or []
            return
        links = []
        for a in response.css('a[href]'):
            href = response.urljoin(a.attrib['href'])
            label = ' '.join(a.css('::text').getall())
            try: href = normalize_url(href)
            except ValueError: continue
            if site_key(href) != site_key(self.url):
                if re.search(r'linkedin\.com/in/|xing\.com/profile/',href,re.I):self.link_manifest.append({'from':response.url,'url':href,'action':'published professional link retained; external domain not fetched'})
                continue
            priority = link_priority(href,label)
            if not priority: continue
            if re.search(r'\.(jpg|jpeg|png|zip|docx?|xlsx?|exe)(\?|$)', href, re.I): continue
            links.append((priority,href))
        if depth==0 and not any(p==1000 for p,u in links):
            # One bounded conventional legal-path probe when a static homepage
            # supplies no legal link. It obeys the same robots/network budgets.
            links.append((1000,normalize_url(urljoin(response.url,'/impressum'))))
        for priority,href in sorted(set(links),reverse=True)[:100]:
            self.link_manifest.append({'from':response.url,'url':href,'priority':priority})
            if href not in self.frontier or priority>self.frontier[href][0]:self.frontier[href]=(priority,depth+1)
        yield from self.next_request() or []

    def closed(self, reason):
        stats = self.crawler.stats.get_stats()
        result = {'crawler_version':CRAWLER_VERSION,'pages': self.pages, 'page_manifest':[{'url':p['url'],'retrieved':p['retrieved'],'kind':p.get('document_type') or ('legal_notice' if re.search(r'impressum|imprint|legal.notice',p['url'],re.I) else 'company_page'),'document_warnings':p.get('document_warnings',[])} for p in self.pages],
                  'request_manifest':stats.get('request_manifest',[]),'link_manifest':self.link_manifest[:100],'errors': list(dict.fromkeys(self.failures + stats.get('scout_errors',[]))), 'finish_reason': reason,
                  'requests': stats.get('actual_requests',0), 'bytes': stats.get('response_bytes',0), 'blocked': stats.get('scout_blocked',0)}
        Path(self.output).write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8')


def run(url, max_pages, output, request_limit=70,stats_path=None):
    url = normalize_url(url)
    process = CrawlerProcess(settings={
        'USER_AGENT': settings.crawler_user_agent,
        'DOWNLOAD_HANDLERS': {'http': 'app.crawler.SafeHandler', 'https': 'app.crawler.SafeHandler'},
        'SCOUT_ROOT': site_key(url), 'SCOUT_STATS_PATH':str(stats_path or str(output)+'.stats'), 'ACTUAL_REQUEST_LIMIT': min(request_limit,70,max_pages*3+6),
        'CONCURRENT_REQUESTS': 1, 'CONCURRENT_REQUESTS_PER_DOMAIN': 1,
        'DOWNLOAD_DELAY': 1.5, 'RANDOMIZE_DOWNLOAD_DELAY': True,
        'AUTOTHROTTLE_ENABLED': True, 'AUTOTHROTTLE_START_DELAY': 1.5,
        'AUTOTHROTTLE_TARGET_CONCURRENCY': 1, 'AUTOTHROTTLE_MAX_DELAY': 15,
        'RETRY_TIMES': 1, 'REDIRECT_MAX_TIMES': 4, 'DEPTH_LIMIT': 0, # explicit frontier scout_depth <=2
        'HTTPERROR_ALLOW_ALL':True,
        'DOWNLOAD_TIMEOUT': 20, 'DOWNLOAD_MAXSIZE': 2_000_000,
        'CLOSESPIDER_TIMEOUT': settings.company_seconds-5,
        'LOG_LEVEL': 'ERROR', 'TELNETCONSOLE_ENABLED': False,
        'HTTPPROXY_ENABLED': False, 'COOKIES_ENABLED': False,
        'ROBOTSTXT_OBEY': False, # SafeHandler enforces robots with fail-closed errors.
        'TWISTED_REACTOR': 'twisted.internet.asyncioreactor.AsyncioSelectorReactor',
    })
    process.crawl(CompanySpider,url=url,max_pages=max_pages,output=output)
    process.start()


if __name__ == '__main__':
    import sys
    run(sys.argv[1],int(sys.argv[2]),sys.argv[3],int(sys.argv[4]) if len(sys.argv)>4 else 70,sys.argv[5] if len(sys.argv)>5 else None)
