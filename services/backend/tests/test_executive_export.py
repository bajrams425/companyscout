"""Fictional contact DTOs exercise the real XLSX renderer, not a reference file."""
import copy
import json
import zipfile
from datetime import datetime,timezone
from types import SimpleNamespace
from xml.etree import ElementTree as ET
import pytest
from app.benchmark import read_table
from app.exporting import workbook,CONTACT_COLUMNS

NS={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
SOURCE='https://fixture.example.org/team/'


def person(name,email=None,status=None,titles=None):
    title=(titles or ['Geschäftsführerin'])[0]
    p={'name':name,'title':title,'titles':titles or [title],'category':'executive','email':email,'phone':None,'salutation':None,
       'email_classification':status or ('publicly_attributed_work_email' if email else 'generic_company_email'),
       'person_source_url':SOURCE,'position_source_url':SOURCE,'email_source_url':SOURCE if email else None,'phone_source_url':None,
       'profile_url':None,'collected':'2026-11-10T10:00:00+00:00','context':name+' '+title,'conflicts':[],
       'evidence':[{'field':'roles','value':{'name':name,'title':t},'url':SOURCE,'retrieved':'2026-11-10T10:00:00+00:00','method':'OFFLINE named card','context':name+' '+t} for t in titles or [title]]}
    if email:p['evidence'].append({'field':'roles.email','value':email,'url':SOURCE,'retrieved':p['collected'],'method':'OFFLINE explicit named card','context':name+' '+email})
    return p


def data(people=None):
    return {'trading_name':'Test Nordstern','legal_name':'Test Nordstern GmbH','legal_form':'GmbH','website':'https://fixture.example.org/',
            'registered_address':'Teststraße 1, 01001 Teststadt','locations':[{'kind':'published_office','postcode':'01001','locality':'Teststadt','country':'DE','source_url':SOURCE}],
            'service_areas':[],'services':['IT-Beratung'],'profiles':['Test IT consulting'],'register_court':'Teststadt','register_type':'HRB','register_number':'98765',
            'registration_status':'published_on_website','collected':'2026-11-10T10:00:00+00:00','identity_match':True,'geographic_match':True,
            'roles':[],'contacts':[{'kind':'email','value':'info@fixture.example.org','association':'company'},{'kind':'phone','value':'+49 30 123450','association':'company'}],
            'evidence':[{'field':'legal_name','value':'Test Nordstern GmbH','url':'https://fixture.example.org/impressum/','retrieved':'2026-11-10T10:00:00+00:00','method':'OFFLINE legal notice','context':'Test Nordstern GmbH'}],
            'conflicts':[],'crawl':{'page_count':2},'legal_notice_urls':['https://fixture.example.org/impressum/'],'reasons':[],'sources':[],
            '_test_people':people or []}


@pytest.fixture
def renderer(monkeypatch,tmp_path):
    from app import decision_makers
    def canonical(d,company_id=None):
        people=copy.deepcopy(d.get('_test_people',[]))
        for p in people:p['company_id']=company_id
        return people
    monkeypatch.setattr(decision_makers,'decision_makers_for',canonical)
    def render(rows,include_review=True,outreach_states=None):
        run=SimpleNamespace(id='OFFLINE export test',status='completed',config={'include_review':include_review,'source':'both'},dataset={'release':'OFFLINE'},counters={},warnings=[],created=datetime(2026,11,10,tzinfo=timezone.utc),finished=None)
        path=tmp_path/('contacts-'+str(len(list(tmp_path.iterdir())))+'.xlsx')
        workbook(path,run,rows,{'version':1,'outreach_state_at':'2026-11-19T12:00:00+00:00','outreach_version':'OFFLINE-state-v1'},outreach_states=outreach_states)
        return path
    return render


def sheet_xml(archive,name):
    root=ET.fromstring(archive.read('xl/workbook.xml'))
    sheet=next(s for s in root.find('s:sheets',NS) if s.attrib['name']==name)
    rel=sheet.attrib['{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id']
    target=next(r.attrib['Target'] for r in ET.fromstring(archive.read('xl/_rels/workbook.xml.rels')) if r.attrib['Id']==rel)
    return ET.fromstring(archive.read('xl/'+target))


def test_person_level_layout_sources_and_general_contacts_are_separate(renderer):
    anna=person('Anna Beispiel','anna@fixture.example.org',titles=['CEO','CTO']);anna['phone']='+49 30 123456';anna['phone_source_url']=SOURCE
    bert=person('Bert Muster');other=person('Anna Beispiel','anna@other.example.org')
    first=data([anna,bert]);first['roles']=[{'name':'Anna Beispiel','title':'CEO','entity_type':'person','email':anna['email'],'phone':anna['phone']}]
    first['contacts'] += [{'kind':'email','value':anna['email'],'association':'unattributed_business_contact'},
                         {'kind':'phone','value':anna['phone'],'association':'published_person_contact'}]
    second=data([other]);second['legal_name']='Test Südlicht GmbH';second['website']='https://other.example.org/'
    second['contacts'][0]['value']='info@other.example.org'
    for key in ('person_source_url','position_source_url','email_source_url'):other[key]='https://other.example.org/team/'
    for proof in other['evidence']:proof['url']='https://other.example.org/team/'
    second['evidence'][0].update(value='Test Südlicht GmbH',url='https://other.example.org/impressum/')
    path=renderer([{'company_id':'A','outcome':'qualified','data':first},{'company_id':'B','outcome':'qualified','data':second}])
    rows,_=read_table(path,'Kontakte');companies,_=read_table(path,'Unternehmen');legacy,_=read_table(path,'Companies')
    assert len(rows)==3 and len(companies)==2
    assert [r['E-Mail'] for r in rows[:2]]==['anna@fixture.example.org','anna@other.example.org']
    a=next(r for r in rows if r['Person']=='Anna Beispiel' and r['Unternehmens-ID']=='A');b=next(r for r in rows if r['Person']=='Bert Muster')
    assert a['Position']=='CEO; CTO' and a['Telefon (Person)']=='+49 30 123456'
    assert b['E-Mail']==b['Telefon (Person)']==b['Anrede']==''
    assert b['Telefon (Firma)']=='+49 30 123450' and b['E-Mail verification classification']=='generic_company_email'
    assert a['PLZ']=='01001' and a['Quelle - E-Mail']==SOURCE
    assert {r['Allgemeine E-Mail'] for r in companies}=={'info@fixture.example.org','info@other.example.org'}
    assert all(r['Director email (published)']==r['CEO email (explicit)']==r['Other management contacts']=='' for r in legacy)
    assert 'anna@fixture.example.org' not in json.dumps(legacy)
    legacy_contacts=read_table(path,'Contacts')[0]
    own_email=[r for r in legacy_contacts if r['Email']=='anna@fixture.example.org']
    own_phone=[r for r in legacy_contacts if r['Phone']=='+49 30 123456']
    assert len(own_email)==len(own_phone)==1
    assert own_email[0]['Entity / name']==own_phone[0]['Entity / name']=='Anna Beispiel'
    sources,_=read_table(path,'Quellen')
    assert any(r['Person']=='Anna Beispiel' and r['Feld']=='roles.email' and r['Quell-URL / Referenz']==SOURCE for r in sources)
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        assert len(ET.fromstring(z.read('xl/workbook.xml')).find('s:sheets',NS))==12
        xml=sheet_xml(z,'Kontakte');pane=xml.find('s:sheetViews/s:sheetView/s:pane',NS)
        assert pane.attrib['xSplit']=='3' and pane.attrib['ySplit']=='1'
        assert xml.find('s:autoFilter',NS) is not None
        assert all(c.attrib.get('t')=='s' for c in xml.findall('s:sheetData/s:row/s:c',NS) if c.attrib['r'] in ('I2','J2','L2'))
        fills=z.read('xl/styles.xml')
        for color in (b'FF17365D',b'FFE2F0D9',b'FFFFF2CC'):assert color in fills
        assert b'https://fixture.example.org/team/' in b''.join(z.read(n) for n in z.namelist() if n.endswith('.rels'))
    assert CONTACT_COLUMNS[:26]==['Nr','Firma','Person','Position','E-Mail','Generate','Anrede','Hinweis','Telefon (Person)','Telefon (Firma)','Webseite','PLZ','Ort','Quelle - Firma','Quelle - Person','Quelle - Position','Quelle - E-Mail','Quelle - Telefon','LinkedIn (Person)','LinkedIn (Firma)','Mitarbeiter','Adresse (Handelsregister)','PLZ (HR)','Ort (HR)','Land','Zona']


def test_generic_only_company_has_no_fabricated_contact_row(renderer):
    d=data();path=renderer([{'company_id':'A','outcome':'qualified','data':d}])
    assert read_table(path,'Kontakte')[0]==[]
    assert len(read_table(path,'Unternehmen')[0])==1
    review=read_table(path,'Prüfung erforderlich')[0]
    assert len(review)==1 and review[0]['Status']=='not_found'
    assert 'qualifikation unverändert' in review[0]['Prüfgrund']


def test_generate_tristate_and_operational_history_are_literal_and_separate_from_publication(renderer):
    people=[person('Anna Beispiel','anna@fixture.example.org'),person('Bert Muster'),person('Carla Test'),person('Dirk Probe')]
    base={'kind':'individual_business','sent_count':0,'do_not_contact':False,'reason':'No sends recorded in CompanyScout; permission unknown','last_sent_at':None,
          'role_source_url':SOURCE,'outreach_state_at':'2026-11-19T12:00:00+00:00','outreach_version':'OFFLINE-operational-v2'}
    states={('A','bert muster'):{**base,'email':'bert.muster@fixture.example.org','generate':True,'origin':'generated_pattern','email_status':'generated_unverified','email_source_url':None},
            ('A','carla test'):{**base,'email':'carla@fixture.example.org','generate':None,'origin':'user_provided','email_status':'user_provided_unverified',
                              'sent_count':2,'do_not_contact':True,'reason':'=FORMULA()','last_sent_at':'2026-11-18T10:00:00+00:00'}}
    path=renderer([{'company_id':'A','outcome':'qualified','data':data(people)}],outreach_states=states)
    rows,table_info=read_table(path,'Kontakte');headers=table_info['columns'];by_name={r['Person']:r for r in rows}
    assert headers.index('Generate')==headers.index('E-Mail')+1
    assert by_name['Anna Beispiel']['Generate']=='false' and by_name['Anna Beispiel']['Quelle - E-Mail']==SOURCE
    generated=by_name['Bert Muster']
    assert generated['Generate']=='true' and generated['E-Mail']=='bert.muster@fixture.example.org'
    assert generated['Email status']=='generated_unverified' and generated['Quelle - E-Mail']==''
    assert generated['Quellenstatus']=='Musterinferenz; unbestätigt' and generated['Sent count']=='0'
    supplied=by_name['Carla Test']
    assert supplied['Generate']=='' and supplied['E-Mail']=='carla@fixture.example.org' and supplied['Email origin']=='user_provided'
    assert supplied['Sent count']=='2' and supplied['Do not contact']=='true' and supplied['Reason']=='=FORMULA()'
    assert supplied['Outreach version']=='OFFLINE-operational-v2' and supplied['Last sent']=='2026-11-18T10:00:00+00:00'
    assert by_name['Dirk Probe']['Generate']=='' and by_name['Dirk Probe']['E-Mail']==''
    assert by_name['Dirk Probe']['Sent count']=='0' and 'No sends recorded' in by_name['Dirk Probe']['Reason']
    legacy,legacy_info=read_table(path,'Contacts');legacy_headers=legacy_info['columns']
    assert legacy_headers.index('Generate')==legacy_headers.index('Email')+1
    assert next(r for r in legacy if r['Entity / name']=='Bert Muster')['Generate']=='true'
    assert all(r['Generate']=='' for r in legacy if r['Entity type']=='company')
    with zipfile.ZipFile(path) as archive:
        assert sheet_xml(archive,'Kontakte').findall('.//s:f',NS)==[]
        details=read_table(path,'Laufdetails')[0]
        assert any('2026-11-19T12:00:00+00:00' in r['Wert'] for r in details)


def test_new_suggestion_cannot_overwrite_existing_published_person_address(renderer):
    p=person('Anna Beispiel','anna@fixture.example.org')
    states={('A','anna beispiel'):{'email':'anna.beispiel@fixture.example.org','generate':True,'origin':'generated_pattern','kind':'individual_business',
                                 'email_status':'generated_unverified','sent_count':1,'do_not_contact':False}}
    path=renderer([{'company_id':'A','outcome':'qualified','data':data([p])}],outreach_states=states)
    row=read_table(path,'Kontakte')[0][0]
    assert row['E-Mail']=='anna@fixture.example.org' and row['Generate']=='false'
    assert row['Quelle - E-Mail']==SOURCE and row['Email origin']=='published' and row['Sent count']=='1'


def pattern_example(name='Jörg Beispiel',email='joerg.beispiel@fixture.example.org'):
    return {'person_id':'OFFLINE-named-example','name':name,'email':email,'source_url':'https://fixture.example.org/team/example/',
            'collected_at':'2026-11-20T10:00:00+00:00','conflicts':[],
            'evidence':[{'field':'roles.email','value':email,'url':'https://fixture.example.org/team/example/',
                         'retrieved':'2026-11-20T10:00:00+00:00','method':'OFFLINE published named employee card','context':name+' '+email}]}


def test_generated_pattern_exports_retained_named_examples_urls_dates_but_no_direct_target_publication(renderer):
    example=pattern_example();p=person('Anna Beispiel');d=data([p])
    details={'email':'anna.beispiel@fixture.example.org','pattern':'first.last','domain':'fixture.example.org','status':'generated_unverified',
             'supporting_people_count':1,'evidence_level':'low_evidence','evidence':[example],
             'normalizations':[{'letters':'original','punctuation':'preserve'}],
             'target_affiliation_evidence':[copy.deepcopy(p['evidence'][0])],
             'domain_evidence':[{'company_id':'A','email_domain':'fixture.example.org','source_url':'https://fixture.example.org/kontakt/',
                                 'collected_at':'2026-11-20T10:00:00+00:00'}]}
    states={('A','anna beispiel'):{'email':details['email'],'generate':True,'origin':'generated_pattern','kind':'individual_business','email_status':'generated_unverified',
                                 'email_source_url':example['source_url'],'pattern_evidence':details,
                                 'pattern_review':{'status':'generated_unverified','reasons':[],'supporting_people_count':1}}}
    before=copy.deepcopy((d,states));path=renderer([{'company_id':'A','outcome':'qualified','data':d}],outreach_states=states)
    row=read_table(path,'Kontakte')[0][0]
    assert row['Generate']=='true' and row['E-Mail']==details['email'] and row['Quelle - E-Mail']==''
    assert row['Email pattern']=='first.last' and row['Recorded pattern support count']=='1'
    assert row['Pattern review status']=='generated_unverified' and example['source_url'] in row['Pattern supporting URLs']
    sources=read_table(path,'Quellen')[0];legacy_sources=read_table(path,'Sources')[0]
    assert 'normalizations' in next(r['Veröffentlichter Wert'] for r in sources if r['Feld']=='generated_pattern.review')
    proof=next(r for r in sources if r['Feld']=='generated_pattern.supporting_example')
    assert proof['Person']=='Anna Beispiel' and 'Jörg Beispiel' in proof['Veröffentlichter Wert']
    assert example['email'] in proof['Veröffentlichter Wert'] and proof['Quell-URL / Referenz']==example['source_url']
    assert proof['Abgerufen am']==example['collected_at'] and 'not_target_email_publication' in proof['Nachweisklassifikation']
    assert any(r['Field']=='generated_pattern.supporting_example' and 'Jörg Beispiel' in r['Value'] for r in legacy_sources)
    assert not any(r['Feld']=='roles.email' and details['email'] in r['Veröffentlichter Wert'] for r in sources)
    assert next(r for r in read_table(path,'Contacts')[0] if r['Entity type']=='person')['Email pattern']=='first.last'
    assert (d,states)==before,'Export must not rewrite retained research or suggestion evidence.'


def test_withheld_pattern_reasons_and_supported_examples_export_without_inventing_a_preferred_email(renderer):
    example=pattern_example(name='Łukasz Beispiel')
    review={'status':'withheld','preferred':None,'supporting_people_count':1,'evidence':[example],
            'reasons':[{'code':'conflicting_patterns','message':'=Unresolved retained naming evidence'}]}
    states={('A','anna beispiel'):{'email':None,'generate':None,'origin':'unknown','email_status':'not_found','pattern_review':review}}
    path=renderer([{'company_id':'A','outcome':'qualified','data':data([person('Anna Beispiel')])}],outreach_states=states)
    row=read_table(path,'Kontakte')[0][0]
    assert row['E-Mail']==row['Generate']==row['Email pattern']==''
    assert row['Pattern review status']=='withheld' and 'conflicting_patterns' in row['Pattern review reasons']
    assert row['Recorded pattern support count']=='1' and example['source_url'] in row['Pattern supporting URLs']
    assert any(r['Feld']=='generated_pattern.review' and 'conflicting_patterns' in r['Veröffentlichter Wert'] for r in read_table(path,'Quellen')[0])
    with zipfile.ZipFile(path) as archive:
        assert not any(ET.fromstring(archive.read(name)).findall('.//s:f',NS) for name in archive.namelist() if name.startswith('xl/worksheets/sheet') and name.endswith('.xml'))


def test_export_address_state_projects_copied_pattern_evidence_and_clears_generated_publication_url(monkeypatch):
    from app import outreach,privacy
    from .test_email_dashboard import contact as fixture_contact,address as fixture_address,rows as fixture_rows
    details={'pattern':'first.last','supporting_people_count':1,'evidence':[pattern_example()]}
    review={'status':'withheld','reasons':[{'code':'retained_review','message':'Further review required'}]}
    contact=fixture_contact('Anna Beispiel',email=None);contact.data['pattern']=review
    selected=fixture_address(contact,'anna.beispiel@fixture.example.org','generated_pattern');selected.data=details
    monkeypatch.setattr(outreach,'contact_dto',lambda db,c:{'email':'anna.beispiel@fixture.example.org','generate':True,
        'origin':'generated_pattern','email_source_url':'https://fixture.example.org/team/example/'})
    monkeypatch.setattr(outreach,'preferred_address',lambda db,c:selected)
    monkeypatch.setattr(privacy,'suppressed',lambda db:set())
    canonical={row['id']:row for row in fixture_rows([contact],[selected])[0]}
    result=outreach.export_address_state(SimpleNamespace(scalar=lambda query:contact),'A',{'person_id':'person-A'},None,dashboard_rows=canonical)
    assert result['email_source_url'] is None and result['pattern_evidence']==details and result['pattern_review']==review
    result['pattern_evidence']['evidence'][0]['name']='Changed projection'
    result['pattern_review']['reasons'].clear()
    assert details['evidence'][0]['name']=='Jörg Beispiel' and review['reasons']


@pytest.mark.parametrize('kind',['general_company','department',None])
def test_operational_nonindividual_address_cannot_fill_a_person_email(renderer,kind):
    state={'email':'bio@fixture.example.org','generate':False,'origin':'published','kind':kind,
           'email_status':'published_not_delivery_verified','email_source_url':SOURCE,
           'do_not_contact':True,'sent_count':3,'reason':'Previously stopped'}
    path=renderer([{'company_id':'A','outcome':'qualified','data':data([person('Anna Beispiel')])}],
                  outreach_states={('A','anna beispiel'):state})
    row=read_table(path,'Kontakte')[0][0]
    assert row['E-Mail']==row['Generate']==row['Quelle - E-Mail']==''
    assert row['Do not contact']=='true' and row['Sent count']=='3'
    assert 'Personal email withheld' in row['Reason']
    assert read_table(path,'Unternehmen')[0][0]['Allgemeine E-Mail']=='info@fixture.example.org'
    assert all(r['Email']=='' for r in read_table(path,'Contacts')[0] if r['Entity type']=='person')


def test_frozen_position_source_is_not_replaced_by_a_later_operational_role_reference(renderer):
    frozen=person('Anna Beispiel');later='https://fixture.example.org/updated-management/'
    state={'email':None,'origin':'unknown','kind':'individual_business','role_source_url':later}
    path=renderer([{'company_id':'A','outcome':'qualified','data':data([frozen])}],outreach_states={('A','anna beispiel'):state})
    row=read_table(path,'Kontakte')[0][0]
    assert row['Position']=='Geschäftsführerin' and row['Quelle - Position']==SOURCE
    extra=next(r for r in read_table(path,'Quellen')[0] if r['Feld']=='operational.role_source_reference')
    assert extra['Quell-URL / Referenz']==later and 'not frozen role evidence' in extra['Nachweisklassifikation']
    assert any(r['Field']=='operational.role_source_reference' and r['Source URL / reference']==later for r in read_table(path,'Sources')[0])


def test_shared_operational_mailbox_does_not_hide_a_different_frozen_individual_publication(renderer):
    frozen=person('Anna Beispiel','anna@fixture.example.org')
    state={'email':'bio@fixture.example.org','origin':'published','kind':'general_company',
           'email_source_url':'https://fixture.example.org/contact/','do_not_contact':True,'sent_count':3,'reason':'Stopped'}
    path=renderer([{'company_id':'A','outcome':'qualified','data':data([frozen])}],outreach_states={('A','anna beispiel'):state})
    row=read_table(path,'Kontakte')[0][0]
    assert row['E-Mail']==frozen['email'] and row['Quelle - E-Mail']==SOURCE and row['Generate']=='false'
    assert row['Do not contact']=='true' and row['Sent count']=='3'


def test_export_redacts_current_suppression_from_nested_operational_pattern_copies(monkeypatch,renderer):
    from urllib.parse import quote
    from app import outreach,privacy
    from app.config import settings
    from app.quality import phone_key
    monkeypatch.setattr(settings,'session_secret','offline-export-secret-at-least-32-characters')
    email='jörg@fixture.example.org';phone='+49 30 123456789';formatted='+49 (0)30 123456789'
    example=pattern_example(email=email)
    example['evidence'][0].update(value={'email':email,'phone':formatted},
        context='Published '+email+'; '+quote(email,safe='')+'; telephone '+formatted+'; '+quote(phone,safe=''))
    details={'pattern':'first','supporting_people_count':1,'evidence':[example],
             'domain_evidence':[{'url':SOURCE+'?phone='+quote(phone,safe=''),'context':formatted}]}
    review={'status':'withheld','supporting_people_count':1,'evidence':[copy.deepcopy(example)],
            'reasons':[{'code':'blocked','message':'Suppressed observation '+email+' '+phone}]}
    from .test_email_dashboard import contact as fixture_contact,address as fixture_address,rows as fixture_rows
    contact=fixture_contact('Anna Beispiel',email=None,prior=3);contact.data['pattern']=review;contact.do_not_contact=True
    contact.reason='Stopped; original telephone '+formatted
    selected=fixture_address(contact,'anna@fixture.example.org','generated_pattern');selected.data=details
    before=copy.deepcopy((details,review))
    monkeypatch.setattr(outreach,'contact_dto',lambda db,c:{'email':'anna@fixture.example.org','generate':True,
        'origin':'generated_pattern','kind':'individual_business','email_status':'generated_unverified','do_not_contact':True,
        'sent_count':3,'reason':'Stopped; original telephone '+formatted,'last_sent_at':datetime(2026,11,19,tzinfo=timezone.utc),
        'outreach_state_at':datetime(2026,11,20,tzinfo=timezone.utc)})
    monkeypatch.setattr(outreach,'preferred_address',lambda db,c:selected)
    monkeypatch.setattr(privacy,'suppressed',lambda db:{privacy.fingerprint(email),privacy.fingerprint(phone_key(phone))})
    canonical={row['id']:row for row in fixture_rows([contact],[selected])[0]}
    state=outreach.export_address_state(SimpleNamespace(scalar=lambda query:contact),'A',{'person_id':'person-A'},None,dashboard_rows=canonical)
    serialised=json.dumps(state,ensure_ascii=False,default=str)
    for value in (email,phone,formatted,quote(email,safe=''),quote(phone,safe='')):assert value not in serialised
    assert '[suppressed contact]' in serialised
    assert state['do_not_contact'] is True and state['sent_count']==3 and isinstance(state['last_sent_at'],datetime)
    path=renderer([{'company_id':'A','outcome':'qualified','data':data([person('Anna Beispiel')])}],outreach_states={('A','anna beispiel'):state})
    exported=json.dumps([read_table(path,name)[0] for name in ('Kontakte','Contacts','Quellen','Sources')],ensure_ascii=False)
    for value in (email,phone,formatted,quote(email,safe=''),quote(phone,safe='')):assert value not in exported
    assert read_table(path,'Kontakte')[0][0]['Do not contact']=='true'
    assert (details,review)==before,'Export redaction must not mutate retained operational evidence.'


def test_export_reuses_only_matching_operational_revision_and_preserves_old_download(monkeypatch,tmp_path):
    from app import exporting,outreach
    from app.db import Run
    revision=['OFFLINE-revision-1'];commits=[]
    run=SimpleNamespace(id='OFFLINE-run',status='completed',config={'include_review':True,'source':'overture'},dataset={},counters={},warnings=[],
                        created=datetime(2026,11,19,tzinfo=timezone.utc),finished=None)
    records=[SimpleNamespace(id='OFFLINE-old-export',version=1,valid=True,
                             manifest={'export_version':exporting.EXPORT_VERSION,'outreach_revision':revision[0]})]
    folder=tmp_path/'exports';folder.mkdir();old=folder/'OFFLINE-old-export.xlsx';old.write_bytes(b'OFFLINE original saved workbook')
    class CapturedDB:
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def get(self,model,key):assert model is Run;return run
        def scalar(self,statement):return max(r.version for r in records) if 'max(' in str(statement).lower() else records[-1]
        def scalars(self,statement):return SimpleNamespace(all=lambda:[])
        def add(self,row):records.append(row)
        def commit(self):commits.append(True)
    monkeypatch.setattr(exporting,'DB',CapturedDB)
    monkeypatch.setattr(exporting,'privacy_lock',lambda db:None)
    monkeypatch.setattr(exporting.settings,'data_dir',tmp_path)
    monkeypatch.setattr(outreach,'export_revision',lambda db:revision[0])
    assert exporting.generate_export(run.id)=='OFFLINE-old-export' and not commits
    revision[0]='OFFLINE-revision-2'
    new_id=exporting.generate_export(run.id)
    assert new_id!='OFFLINE-old-export' and len(commits)==1
    assert records[-1].manifest['outreach_revision']==revision[0] and records[-1].manifest['outreach_state_at']
    assert old.read_bytes()==b'OFFLINE original saved workbook' and records[0].valid
    with zipfile.ZipFile(folder/(new_id+'.xlsx')) as archive:assert archive.testzip() is None
    assert exporting.generate_export(run.id)==new_id and len(commits)==1


def test_phone_conflict_withholds_phone_without_hiding_a_separately_proven_email(renderer):
    p=person('Anna Beispiel','anna@fixture.example.org')
    p['conflicts']=[{'field':'phone','context':'Company switchboard is not a published direct line.'}]
    path=renderer([{'company_id':'A','outcome':'qualified','data':data([p])}])
    row=read_table(path,'Kontakte')[0][0]
    assert row['E-Mail']=='anna@fixture.example.org' and row['Quelle - E-Mail']==SOURCE
    assert row['Telefon (Person)']=='' and row['Telefon (Firma)']=='+49 30 123450'
    assert row['E-Mail verification classification']=='publicly_attributed_work_email'
    review=read_table(path,'Prüfung erforderlich')[0]
    assert len(review)==1 and 'switchboard' in review[0]['Prüfgrund']


def test_uncertain_and_duplicate_emails_never_fill_person_rows(renderer):
    possible=person('Anna Beispiel','anna@fixture.example.org','needs_verification')
    one=person('Bert Muster','shared@fixture.example.org');two=person('Carla Test','shared@fixture.example.org')
    path=renderer([{'company_id':'A','outcome':'qualified','data':data([possible,one,two])}])
    rows=read_table(path,'Kontakte')[0]
    assert len(rows)==3 and all(r['E-Mail']=='' for r in rows)
    assert all(r['E-Mail verification classification']=='needs_verification' for r in rows)
    assert len(read_table(path,'Prüfung erforderlich')[0])==3
    assert all(r['Email']=='' for r in read_table(path,'Contacts')[0] if r['Entity type']=='person')


def test_hr_address_cells_do_not_promote_website_address_or_identity_check(renderer):
    d=data([person('Anna Beispiel')]);d['registration_status']='manually_verified'
    path=renderer([{'company_id':'A','outcome':'qualified','data':d}])
    row=read_table(path,'Kontakte')[0][0]
    assert row['Adresse (Handelsregister)']==row['PLZ (HR)']==row['Ort (HR)']==''
    assert row['Veröffentlichte Anschrift (Webseite)']=='Teststraße 1, 01001 Teststadt'


def test_company_review_stays_outside_qualified_sheets(renderer):
    q=data([person('Anna Beispiel','anna@fixture.example.org')]);review=data();review.update(legal_name=None,outcome='needs_review',reasons=['Conflicting published legal names require review.'])
    path=renderer([{'company_id':'yes','outcome':'qualified','data':q},{'company_id':'no','outcome':'needs_review','data':review}])
    assert len(read_table(path,'Unternehmen')[0])==1
    assert len(read_table(path,'Companies')[0])==1
    cases=read_table(path,'Prüfung erforderlich')[0]
    assert len(cases)==1 and cases[0]['Art']=='Unternehmen' and 'Conflicting' in cases[0]['Prüfgrund']


def test_formula_malformed_fields_and_unsafe_links_are_literal_or_blank(renderer):
    bad=person('=HYPERLINK("https://bad.example", "Name")','=cmd|evil','publicly_attributed_work_email');bad.update(phone='=1+1',profile_url='file:///private',person_source_url='javascript:alert(1)')
    d=data([bad]);d['legal_name']='=HYPERLINK("https://bad.example", "Firma")'
    d['contacts'].append({'kind':'phone','value':{'broken':True},'association':'company'})
    path=renderer([{'company_id':'A','outcome':'qualified','data':d}])
    row=read_table(path,'Kontakte')[0][0]
    assert row['Firma'].startswith('=HYPERLINK') and row['Person'].startswith('=HYPERLINK')
    assert row['E-Mail']==row['Telefon (Person)']==''
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        assert not any(b'<f>' in z.read(n) for n in z.namelist() if n.startswith('xl/worksheets/sheet'))
        rels=b''.join(z.read(n) for n in z.namelist() if n.endswith('.rels'))
        assert b'javascript:' not in rels and b'file:///' not in rels and b'bad.example' not in rels


def test_real_extraction_reader_and_workbook_keep_two_managers_individually_attributed(tmp_path):
    from app.extraction import extract
    from .fixtures import CANDIDATE,CRAWL,PROFILE
    crawl=copy.deepcopy(CRAWL)
    crawl['pages'][0]['html']=crawl['pages'][0]['html'].replace('GmbH &amp; Co. KG','GmbH').replace('<p>Gesellschafter: Test Holding GmbH</p>','').replace('HRA 12345','HRB 12345')
    result=extract(CANDIDATE,crawl,[PROFILE],['GmbH'])
    assert result['outcome']=='qualified'
    run=SimpleNamespace(id='OFFLINE real pipeline',status='completed',config={'include_review':True},dataset={},counters={},warnings=[],created=datetime(2026,11,10,tzinfo=timezone.utc),finished=None)
    path=tmp_path/'real-pipeline.xlsx';workbook(path,run,[{'company_id':'real-fixture','outcome':'qualified','data':result}],{})
    people=read_table(path,'Kontakte')[0]
    assert len(people)==2 and {p['Person'] for p in people}=={'Anna Beispiel','Bert Muster'}
    anna=next(p for p in people if p['Person']=='Anna Beispiel');bert=next(p for p in people if p['Person']=='Bert Muster')
    assert anna['E-Mail']=='anna@fixture.example.org' and anna['Quelle - E-Mail']=='https://fixture.example.org/impressum'
    assert bert['E-Mail']==bert['Telefon (Person)']==''
    assert all(p['Position']=='Geschäftsführer' for p in people)
    assert read_table(path,'Unternehmen')[0][0]['Allgemeine E-Mail']=='info@fixture.example.org'
