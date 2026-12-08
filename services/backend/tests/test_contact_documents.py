"""Deterministic public-document boundaries; entirely fictional contacts.

PDF bytes are generated with pypdf itself. No network, OCR, registry, reference
workbook contacts or externally generated mailbox patterns are used.
"""
import io
import json
from types import SimpleNamespace
import pytest
from pypdf import PdfWriter
from pypdf.generic import ArrayObject,DecodedStreamObject,DictionaryObject,NameObject,NumberObject,TextStringObject
from scrapy import Request
from scrapy.http import HtmlResponse,Response
from app.documents import MAX_DOCUMENT_BYTES,parse_pdf,parse_vcard,pdf_payload
from app.crawler import CompanySpider,SafeHandler,link_priority
from app.network import FetchDenied


def real_pdf(lines=(),*,encrypted=False,image_only=False,pages=1,links=()):
    writer=PdfWriter()
    for index in range(pages):
        page=writer.add_blank_page(width=400,height=400)
        resources=DictionaryObject()
        stream=DecodedStreamObject()
        if image_only:
            image=DecodedStreamObject();image.set_data(b'\xff\xff\xff')
            image.update({NameObject('/Type'):NameObject('/XObject'),NameObject('/Subtype'):NameObject('/Image'),
                          NameObject('/Width'):NumberObject(1),NameObject('/Height'):NumberObject(1),
                          NameObject('/ColorSpace'):NameObject('/DeviceRGB'),NameObject('/BitsPerComponent'):NumberObject(8)})
            resources[NameObject('/XObject')]=DictionaryObject({NameObject('/Im0'):writer._add_object(image)})
            stream.set_data(b'q 100 0 0 100 20 20 cm /Im0 Do Q')
        else:
            font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),
                                   NameObject('/BaseFont'):NameObject('/Helvetica'),NameObject('/Encoding'):NameObject('/WinAnsiEncoding')})
            resources[NameObject('/Font')]=DictionaryObject({NameObject('/F1'):writer._add_object(font)})
            commands=[b'BT /F1 12 Tf 20 360 Td']
            for line in lines:
                escaped=line.replace('\\','\\\\').replace('(','\\(').replace(')','\\)')
                commands.append(('('+escaped+') Tj 0 -18 Td').encode('cp1252'))
            commands.append(b'ET');stream.set_data(b'\n'.join(commands))
        page[NameObject('/Resources')]=resources
        page[NameObject('/Contents')]=writer._add_object(stream)
        if index==0 and links:
            annotations=[]
            for link in links:
                annotations.append(writer._add_object(DictionaryObject({NameObject('/Type'):NameObject('/Annot'),NameObject('/Subtype'):NameObject('/Link'),
                    NameObject('/Rect'):ArrayObject([NumberObject(0),NumberObject(0),NumberObject(20),NumberObject(20)]),
                    NameObject('/A'):DictionaryObject({NameObject('/S'):NameObject('/URI'),NameObject('/URI'):TextStringObject(link)})})))
            page[NameObject('/Annots')]=ArrayObject(annotations)
    if encrypted:writer.encrypt('fictional-password')
    output=io.BytesIO();writer.write(output);return output.getvalue()


def test_real_pdf_preserves_published_named_work_email_and_text_without_inventing_fields():
    body=real_pdf(['Fiktive Nordlicht GmbH','Chief Technology Officer: Marta Müller','Work email: marta.mueller@fixture.example.org'])
    result=parse_pdf(body)
    assert result['document_type']=='pdf' and result['document_pages_inspected']==1
    assert 'Chief Technology Officer: Marta Müller' in result['text']
    assert 'marta.mueller@fixture.example.org' in result['text']
    assert 'Marta Müller' in result['html'] and 'marta.mueller@fixture.example.org' in result['html']
    assert 'decision_makers' not in result and 'salutation' not in result
    assert 'SMTP' not in result['html'] and 'mailbox_verified' not in result


def test_pdf_html_is_escaped_and_published_links_do_not_become_contact_attribution():
    result=parse_pdf(real_pdf(['Contact <script>alert(1)</script>'],links=['https://fixture.example.org/management','javascript:alert(1)']))
    assert '<script>' not in result['html'] and '&lt;script&gt;' in result['html']
    assert 'https://fixture.example.org/management' in result['html']
    assert 'javascript:' not in result['html']
    assert 'named_contacts' not in result


@pytest.mark.parametrize('document_company,expected', [('Test Nordstern GmbH',True),('Fiktive Fremdfirma GmbH',False)])
def test_real_linked_pdf_contact_passes_production_extraction_only_for_the_own_company(document_company,expected):
    from app.extraction import extract
    from .fixtures import CANDIDATE,PROFILE
    document=parse_pdf(real_pdf([document_company,'Chief Technology Officer: Marta Müller','Work email: marta.mueller@fixture.example.org']))
    document.update(url='https://fixture.example.org/leadership.pdf',retrieved='2026-01-02T12:00:00+00:00')
    legal={'url':'https://fixture.example.org/impressum','retrieved':'2026-01-02T11:00:00+00:00',
           'html':'<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p><p>Teststraße 1</p><p>01001 Teststadt</p><a href="/leadership.pdf">Executive team PDF</a><a href="mailto:info@fixture.example.org">Company contact</a>'}
    result=extract(CANDIDATE,{'pages':[legal,document],'attempted':True,'requests':3},[PROFILE],['GmbH'])
    assert result['outcome']=='qualified'
    people=[p for p in result['decision_makers'] if p['name']=='Marta Müller']
    assert bool(people)==expected
    if expected:
        person=people[0]
        assert person['email']=='marta.mueller@fixture.example.org'
        assert person['email_classification']=='publicly_attributed_work_email'
        assert person['email_source_url']==document['url'] and person['person_source_url']==document['url']
        assert person['salutation'] is None
        assert any(e['url']==document['url'] and e.get('retrieved')==document['retrieved'] for e in person['evidence'])


@pytest.mark.parametrize('kind',['encrypted','image_only','malformed','oversized'])
def test_pdf_restrictions_fail_closed(kind):
    body=real_pdf(['Work email: person@fixture.example.org'],encrypted=True) if kind=='encrypted' else real_pdf(image_only=True) if kind=='image_only' else b'not a PDF' if kind=='malformed' else b'%PDF-'+b'x'*MAX_DOCUMENT_BYTES
    expected='Encrypted|no extractable text|Invalid or oversized'
    with pytest.raises(ValueError,match=expected):parse_pdf(body)


def test_pdf_page_inspection_is_bounded():
    result=parse_pdf(real_pdf(['Fictional published brochure'],pages=11))
    assert result['document_pages_inspected']==10
    assert any('first 10' in message for message in result['document_warnings'])


def test_isolated_pdf_payload_retains_only_real_text_and_reports_malformed_input():
    result=pdf_payload(real_pdf(['Chief Financial Officer: Tessa Beispiel','tessa@fixture.example.org']))
    assert 'Tessa Beispiel' in result['text']
    with pytest.raises(FetchDenied,match='refused'):pdf_payload(b'%PDF-1.7\nmalformed document\n%%EOF')


def test_vcard_multiple_people_unicode_work_fields_private_withholding_and_no_salutation_inference():
    body=('BEGIN:VCARD\r\nVERSION:3.0\r\nFN:Jörg Beispiel\r\nORG:Fiktive Nordlicht GmbH\r\nTITLE:Chief Technology Officer\r\nTITLE:Geschäftsführer\r\n'
          'EMAIL;TYPE=WORK,INTERNET:joerg@fixture.example.org\r\nEMAIL;TYPE=HOME:private-person@example.net\r\n'
          'TEL;TYPE=WORK:tel:%2B49%2030%20123456\r\nTEL;TYPE=HOME:+4930555999\r\n'
          'URL:https://www.linkedin.com/in/fictional-person\r\nURL:javascript:alert(1)\r\nURL:http://127.0.0.1/private\r\nEND:VCARD\r\n'
          'BEGIN:VCARD\r\nVERSION:3.0\r\nN:Muster;Lena;;;\r\nORG:Fiktive Nordlicht GmbH\r\nTITLE:CFO\r\n'
          'EMAIL;TYPE=WORK:mailto:lena%40fixture.example.org\r\nEND:VCARD\r\n').encode('utf-8')
    result=parse_vcard(body);first,second=result['named_contacts']
    assert first['name']=='Jörg Beispiel' and second['name']=='Lena Muster'
    assert first['titles']==['Chief Technology Officer','Geschäftsführer']
    assert first['emails']==['joerg@fixture.example.org'] and second['emails']==['lena@fixture.example.org']
    assert first['phones']==['+49 30 123456']
    assert first['urls']==['https://www.linkedin.com/in/fictional-person']
    assert first['salutation'] is None and second['salutation'] is None
    serial=json.dumps(result)
    assert 'private-person@example.net' not in serial and '+4930555999' not in serial
    assert 'javascript:' not in serial and '127.0.0.1' not in serial
    assert any('private' in message.lower() for message in result['document_warnings'])


def test_vcard_only_published_salutation_and_quoted_printable_name_are_retained():
    body=b'BEGIN:VCARD\r\nVERSION:2.1\r\nFN;CHARSET=UTF-8;ENCODING=QUOTED-PRINTABLE:J=C3=B6rg Beispiel\r\nTITLE:CEO\r\nX-SALUTATION:Herr\r\nEMAIL;WORK:joerg@fixture.example.org\r\nEND:VCARD\r\n'
    result=parse_vcard(body)['named_contacts'][0]
    assert result['name']=='Jörg Beispiel' and result['salutation']=='Herr'
    assert result['emails']==['joerg@fixture.example.org']


@pytest.mark.parametrize('body',[b'FN:Fictional Person\nTITLE:CEO\nEND:VCARD',b'BEGIN:VCARD\nVERSION:3.0\nFN:Fictional Person',b'BEGIN:VCARD\nVERSION:3.0\nEMAIL:no-name@fixture.example.org\nEND:VCARD'])
def test_malformed_or_unnamed_vcard_does_not_create_named_contacts(body):
    with pytest.raises(FetchDenied,match='no published named contact'):parse_vcard(body)


def test_leadership_legal_vcard_and_relevant_press_are_targeted_without_generic_management_blog():
    legal=link_priority('https://fixture.example.org/impressum','Impressum')
    leadership=link_priority('https://fixture.example.org/management','Leadership')
    vcard=link_priority('https://fixture.example.org/team/marta.vcf','vCard')
    assert legal>leadership>link_priority('https://fixture.example.org/services','Services')
    assert legal>vcard>0
    assert link_priority('https://fixture.example.org/leadership.pdf','Executive team')>0
    assert link_priority('https://fixture.example.org/press/new-cto','Appointment of CTO')>0
    assert link_priority('https://fixture.example.org/blog/product-management','News')==0
    assert link_priority('https://fixture.example.org/blog/product-management','Product management')==0


def test_spider_retains_professional_links_without_fetching_external_documents():
    spider=CompanySpider('https://fixture.example.org/',6,'/tmp/offline-doc-output.json')
    markup=b'<a href="/impressum">Impressum</a><a href="/team/director.vcf">vCard</a><a href="/leadership.pdf">Executive team</a><a href="https://outside.example.org/leadership.pdf">Leadership PDF</a><a href="https://www.linkedin.com/in/fictional-person">LinkedIn</a>'
    response=HtmlResponse(spider.url,body=markup,encoding='utf-8',request=Request(spider.url))
    requests=list(spider.parse(response))
    assert all(request.url.startswith('https://fixture.example.org/') for request in requests)
    assert 'https://fixture.example.org/team/director.vcf' in spider.frontier
    assert 'https://fixture.example.org/leadership.pdf' in spider.frontier
    assert 'https://outside.example.org/leadership.pdf' not in spider.frontier
    assert any(item.get('url')=='https://www.linkedin.com/in/fictional-person' and 'not fetched' in item.get('action','') for item in spider.link_manifest)


class Stats:
    def __init__(self):self.values={}
    def get_value(self,key):return self.values.get(key)
    def set_value(self,key,value):self.values[key]=value


def transport(monkeypatch,robots,document,content_type):
    calls=[]
    def fetch(url,*args):
        calls.append(url)
        return (200,{'content-type':'text/plain'},robots) if url.endswith('/robots.txt') else (200,{'content-type':content_type},document)
    monkeypatch.setattr('app.crawler.fetch_once',fetch)
    settings=SimpleNamespace(getint=lambda key:20,get=lambda key:'fixture.example.org' if key=='SCOUT_ROOT' else None)
    return SafeHandler(SimpleNamespace(settings=settings,stats=Stats())),calls


@pytest.mark.parametrize('path,mime,body,kind',[
    ('/leadership.pdf','application/pdf',b'%PDF-1.7\nfixture binary','pdf'),
    ('/director.vcf','text/vcard',b'BEGIN:VCARD\nFN:Fictional Person\nEND:VCARD','vcard'),
])
def test_binary_documents_obey_robots_before_body_is_requested(monkeypatch,path,mime,body,kind):
    handler,calls=transport(monkeypatch,b'User-agent: *\nDisallow: /\n',body,mime)
    with pytest.raises(FetchDenied,match='disallowed'):handler.perform(Request('https://fixture.example.org'+path))
    assert calls==['https://fixture.example.org/robots.txt']
    handler,calls=transport(monkeypatch,b'User-agent: *\nAllow: /\n',body,mime)
    response=handler.perform(Request('https://fixture.example.org'+path))
    assert isinstance(response,Response) and not isinstance(response,HtmlResponse)
    assert response.meta['scout_document_type']==kind and response.body==body
    assert len(calls)==2


@pytest.mark.parametrize('url',['https://external.example.org/director.vcf','http://127.0.0.1/leadership.pdf'])
def test_binary_transport_cannot_bypass_same_site_or_ssrf_rules(monkeypatch,url):
    handler,calls=transport(monkeypatch,b'User-agent: *\nAllow: /\n',b'BEGIN:VCARD','text/vcard')
    with pytest.raises(FetchDenied):handler.perform(Request(url))
    assert calls==[]
