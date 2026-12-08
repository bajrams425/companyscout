"""Fictional public-source fixtures. No email patterns or live requests."""
import copy
import pytest
from app.extraction import extract
from app.decision_makers import decision_makers_for
from app.quality import flags,quality_metrics
from .fixtures import CANDIDATE,PROFILE


LEGAL='<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p><p>Geschäftsführer: Anna Beispiel und Bert Muster</p><p>Registergericht: Amtsgericht Teststadt HRB 67460</p><a href="mailto:info@fixture.example.org">Zentrale</a>'


def parsed(content='',documents=None,legal=LEGAL):
    pages=[{'url':'https://fixture.example.org/impressum','html':legal,'retrieved':'2026-11-10T10:00:00+00:00'}]
    if content:pages.append({'url':'https://fixture.example.org/leadership/','html':content,'retrieved':'2026-11-10T10:01:00+00:00'})
    pages.extend(documents or [])
    return extract(copy.deepcopy(CANDIDATE),{'pages':pages,'attempted':True},[PROFILE],['GmbH'])


def card(name,title,email=None,extra=''):
    return '<article class="team-member"><h3>'+name+'</h3><p>'+title+'</p>'+('<a href="mailto:'+email+'">'+email+'</a>' if email else '')+extra+'</article>'


def test_two_directors_generic_email_is_not_substituted():
    d=parsed();people=decision_makers_for(d,'company-fixture')
    assert {p['name'] for p in people}=={'Anna Beispiel','Bert Muster'}
    assert all(p['email'] is None and p['email_classification']=='generic_company_email' for p in people)
    assert all(p['company_id']=='company-fixture' and p['person_source_url'].endswith('/impressum') for p in people)
    assert d['outcome']=='qualified'


def test_ceo_cto_cfo_and_department_head_preserve_exact_titles():
    html=''.join(card(n,t,e) for n,t,e in [('Carla Beispiel','CEO','carla@fixture.example.org'),('Dirk Muster','Chief Technology Officer','dirk@fixture.example.org'),('Eva Fiktiv','CFO',None),('Frank Nordlicht','Head of Finance',None)])
    people=decision_makers_for(parsed(html))
    assert {'CEO','Chief Technology Officer','CFO','Head of Finance'}<={t for p in people for t in p['titles']}
    assert next(p for p in people if p['name']=='Frank Nordlicht')['category']=='senior_management'
    for p in people:
        if p['email']:assert p['email_classification']=='publicly_attributed_work_email' and p['email_source_url'].endswith('/leadership/')


def test_same_card_exact_email_is_published_not_deliverability_verified():
    d=parsed(card('Anna Beispiel','Geschäftsführerin','anna@fixture.example.org','<p>Telefon: +49 30 9876540</p><a href="https://www.linkedin.com/in/anna-fictional/">Profil</a>'))
    person=next(p for p in decision_makers_for(d) if p['name']=='Anna Beispiel')
    assert person['email']=='anna@fixture.example.org' and person['email_source_url']=='https://fixture.example.org/leadership/'
    assert person['phone']=='+49 30 9876540' and person['profile_url']=='https://www.linkedin.com/in/anna-fictional/'
    assert person['salutation'] is None and 'Geschäftsführerin' in person['titles'] and 'CEO' not in person['titles']
    assert person['email_classification']=='publicly_attributed_work_email'


def test_possible_unattributed_stored_email_remains_blank_and_needs_verification():
    data={'website':'https://fixture.example.org/','collected':'2026-11-10','roles':[{'name':'Anna Beispiel','entity_type':'person','title':'CTO','email':'anna@fixture.example.org'}],'evidence':[]}
    person=decision_makers_for(data)[0]
    assert person['email'] is None and person['email_classification']=='needs_verification'
    assert not flags(data)['person_business_email'] and not flags(data)['management_email']


def test_one_mailbox_for_distinct_people_is_not_duplicated():
    d=parsed(card('Anna Beispiel','CEO','leitung@fixture.example.org')+card('Bert Muster','CTO','leitung@fixture.example.org'))
    people=decision_makers_for(d)
    assert all(p['email'] is None for p in people)
    assert all(p['email_classification']=='needs_verification' for p in people)
    assert d['outcome']=='qualified' and not d['conflicts']


def test_multiple_roles_same_person_one_row_and_cross_company_names_do_not_merge():
    d=parsed(card('Anna Beispiel','CEO','anna@fixture.example.org')+card('Anna Beispiel','CTO','anna@fixture.example.org'))
    a=decision_makers_for(d,'company-a');b=decision_makers_for(d,'company-b')
    anna=next(p for p in a if p['name']=='Anna Beispiel')
    assert {'CEO','CTO'}<=set(anna['titles']) and len([p for p in a if p['name']=='Anna Beispiel'])==1
    assert anna['person_id']!=next(p for p in b if p['name']=='Anna Beispiel')['person_id']


def test_external_agency_and_customer_quote_are_not_our_management():
    d=parsed('<blockquote>'+card('Carla Beispiel','CEO','carla@other.example.org')+'</blockquote>'+card('Dirk Muster','CTO','dirk@other.example.org','<p>Website by external web agency</p>'))
    assert {p['name'] for p in decision_makers_for(d)}=={'Anna Beispiel','Bert Muster'}


def test_management_mailbox_alias_is_generic_even_on_one_person_card():
    d=parsed(card('Anna Beispiel','CEO','ceo@fixture.example.org'))
    p=next(p for p in decision_makers_for(d) if p['name']=='Anna Beispiel')
    assert p['email'] is None and p['email_classification']=='generic_company_email'


def test_conflicting_email_link_is_person_review_without_email_or_invented_salutation():
    d=parsed('<article class="person"><h2>Carla Beispiel</h2><p>CMO</p><a href="mailto:carla@other.example.org">carla@fixture.example.org</a></article>')
    p=next(p for p in decision_makers_for(d) if p['name']=='Carla Beispiel')
    assert p['email'] is None and p['email_classification']=='needs_verification' and p['conflicts']
    assert p['salutation'] is None


def test_pdf_named_work_email_requires_explicit_company_in_passage():
    doc={'url':'https://fixture.example.org/company-brochure.pdf','document_type':'pdf','retrieved':'2026-11-10T10:02:00+00:00',
         'text':'Test Nordstern GmbH\nChief Technology Officer: Carla Beispiel\ncarla@fixture.example.org','html':'<article>Test Nordstern GmbH</article>'}
    d=parsed(documents=[doc]);p=next(p for p in decision_makers_for(d) if p['name']=='Carla Beispiel')
    assert p['email']=='carla@fixture.example.org' and p['email_source_url'].endswith('.pdf')
    assert any('PDF' in e['method'] for e in p['evidence'])
    other=copy.deepcopy(doc);other['text']=other['text'].replace('Test Nordstern GmbH','Other Agency GmbH')
    assert 'Carla Beispiel' not in {p['name'] for p in decision_makers_for(parsed(documents=[other]))}


def test_vcard_explicit_company_works_and_external_same_name_does_not():
    doc={'url':'https://fixture.example.org/anna.vcf','document_type':'vcard','retrieved':'2026-11-10T10:02:00+00:00','html':'<article class="person"></article>',
         'named_contacts':[{'name':'Anna Beispiel','title':'Managing Partner','organisation':'Test Nordstern GmbH','emails':['anna@fixture.example.org'],'phones':['+49 30 987650'],'urls':[]}]}
    d=parsed(documents=[doc]);p=next(p for p in decision_makers_for(d) if p['name']=='Anna Beispiel')
    assert p['email']=='anna@fixture.example.org' and p['email_source_url'].endswith('.vcf')
    assert not flags(d)['explicit_owners']
    other=copy.deepcopy(doc);other['named_contacts'][0]['organisation']='External Agency GmbH'
    assert all(p['email'] is None for p in decision_makers_for(parsed(documents=[other])))


def test_home_only_vcard_and_private_mailbox_are_withheld():
    doc={'url':'https://fixture.example.org/anna.vcf','document_type':'vcard','retrieved':'2026-11-10T10:02:00+00:00','html':'',
         'named_contacts':[{'name':'Anna Beispiel','title':'CEO','organisation':'Test Nordstern GmbH','emails':['private@gmail.com'],'email_types':{'private@gmail.com':['HOME']},'phones':[],'urls':[]}]}
    assert all(p['email'] is None for p in decision_makers_for(parsed(documents=[doc])))


def test_metrics_have_company_denominators_and_separate_person_total():
    d=parsed(card('Carla Beispiel','CFO','carla@fixture.example.org'))
    q=quality_metrics([{'outcome':'qualified','data':d}])
    assert q['counts']['decision_maker_companies']==1 and q['counts']['attributed_email_companies']==1
    assert q['counts']['total_decision_makers']==3 and q['percentages']['total_decision_makers'] is None
    assert not q['counts']['generic_only_companies'] and not q['counts']['no_email_companies']


def test_unicode_email_is_preserved_whole_never_a_fabricated_ascii_suffix():
    d=parsed(card('Jörg Nordlicht','CTO','jörg@fixture.example.org'))
    p=next(p for p in decision_makers_for(d) if p['name']=='Jörg Nordlicht')
    assert p['email']=='jörg@fixture.example.org'
    assert 'rg@fixture.example.org' not in {r.get('email') for r in d['roles']}
    assert not any(e.get('value')=='rg@fixture.example.org' for e in d['evidence'])


def test_malformed_mailbox_is_withheld_without_shortening_it():
    d=parsed(card('Jörg Nordlicht','CTO','bad..address@fixture.example.org'))
    p=next(p for p in decision_makers_for(d) if p['name']=='Jörg Nordlicht')
    assert p['email'] is None
    assert not any(r.get('email')=='address@fixture.example.org' for r in d['roles'])


def test_unresolved_company_identity_does_not_publish_person_attribution():
    d=parsed(card('Anna Beispiel','CEO','anna@fixture.example.org'));d['identity_match']=False
    p=next(p for p in decision_makers_for(d) if p['name']=='Anna Beispiel')
    assert p['email'] is None and p['email_classification']=='needs_verification'
    assert any(c['field']=='company_relationship' for c in p['conflicts'])


def test_general_partner_annotation_is_not_a_published_title_or_verified_person_email():
    from .fixtures import CRAWL
    d=extract(CANDIDATE,CRAWL,[PROFILE],['GmbH & Co. KG'])
    p=next(p for p in decision_makers_for(d) if p['name']=='Anna Beispiel')
    assert p['title']=='Geschäftsführer' and p['email'] is None and p['email_classification']=='needs_verification'
    assert 'general-partner' in next(r for r in d['roles'] if r['name']=='Anna Beispiel')['title']


def test_conflicting_profile_identifiers_are_not_silently_merged_into_a_verified_contact():
    first=card('Anna Beispiel','CEO','anna@fixture.example.org','<a href="https://www.linkedin.com/in/anna-first/">Profil</a>')
    second=card('Anna Beispiel','CTO','anna.other@fixture.example.org','<a href="https://www.linkedin.com/in/anna-second/">Profil</a>')
    p=next(p for p in decision_makers_for(parsed(first+second)) if p['name']=='Anna Beispiel')
    assert p['email'] is None and p['email_classification']=='needs_verification'
    assert p['conflicts'] and p['review_status']=='needs_review'


@pytest.mark.parametrize('prefix',['Dipl.-Phys.','Dipl.-Ing.','Dr.-Ing.'])
def test_exact_academic_prefixes_are_preserved_without_splitting_identity(prefix):
    from app.decision_makers import person_key
    name=prefix+' Markus Nordlicht'
    d=parsed(card(name,'CTO','markus@fixture.example.org'))
    p=next(p for p in decision_makers_for(d) if p['name']==name)
    assert p['email']=='markus@fixture.example.org' and p['title']=='CTO'
    assert person_key(name)==person_key('Markus Nordlicht')
    assert p['salutation'] is None


@pytest.mark.parametrize('mailbox',['projects','projekte'])
def test_department_project_mailboxes_are_not_individual_emails(mailbox):
    d=parsed(card('Carla Beispiel','Head of Operations',mailbox+'@fixture.example.org'))
    p=next(p for p in decision_makers_for(d) if p['name']=='Carla Beispiel')
    assert p['email'] is None and p['email_classification']=='generic_company_email'


def test_nested_inline_title_keeps_its_published_department_continuation():
    html=card('Carla Beispiel','Head of Design &amp;<br><span>Projektmanagement</span>','carla@fixture.example.org')
    p=next(p for p in decision_makers_for(parsed(html)) if p['name']=='Carla Beispiel')
    assert p['titles']==['Head of Design & Projektmanagement']
    assert p['email']=='carla@fixture.example.org'


def test_explicit_owner_and_management_label_is_preserved_without_inferred_shareholding():
    html=card('Anna Beispiel','<span>Inhaber &amp;</span><span>Geschäftsführung</span>','anna@fixture.example.org')
    d=parsed(html);p=next(p for p in decision_makers_for(d) if p['name']=='Anna Beispiel')
    assert 'Inhaber & Geschäftsführung' in p['titles']
    assert flags(d)['explicit_owners'] and flags(d)['owner_business_email']
    assert not any(k in p for k in ['shareholding','shares','ownership_percentage'])
    assert not flags(parsed(card('Anna Beispiel','Geschäftsführerin','anna@fixture.example.org')))['explicit_owners']


def test_reused_company_switchboard_is_withheld_without_discarding_proven_work_email():
    legal=LEGAL+'<p>Telefon: +49 30 9876540</p>'
    html=card('Anna Beispiel','CEO','anna@fixture.example.org','<a href="tel:+49309876540">Telefon</a>')
    d=parsed(html,legal=legal);p=next(p for p in decision_makers_for(d) if p['name']=='Anna Beispiel')
    assert p['email']=='anna@fixture.example.org' and p['phone'] is None
    assert p['phone_source_url'] is None and any(c['field']=='phone' for c in p['conflicts'])
    assert any(c['kind']=='phone' and c['association']=='company' for c in d['contacts'])
    assert not any(e['field']=='roles.phone' for e in p['evidence'])


def test_explicitly_published_direct_line_is_distinct_from_generic_phone_fallback():
    legal=LEGAL+'<p>Telefon: +49 30 9876540</p>'
    html=card('Anna Beispiel','CEO','anna@fixture.example.org','<p>Direkt: +49 30 9876540</p><a href="tel:+49309876540">Durchwahl</a>')
    p=next(p for p in decision_makers_for(parsed(html,legal=legal)) if p['name']=='Anna Beispiel')
    assert p['phone'] is not None and p['phone_source_url'].endswith('/leadership/')


def test_person_phone_is_not_exported_as_a_general_company_telephone():
    legal=LEGAL+'<p>Telefon: +49 30 9876540</p>'
    html=card('Anna Beispiel','CEO','anna@fixture.example.org','<p>Telefon: +49 30 9876549</p>')
    d=parsed(html,legal=legal)
    phones=[c for c in d['contacts'] if c['kind']=='phone']
    assert any(c['association']=='company' and c['value']=='+49 30 9876540' for c in phones)
    assert any(c['association']=='published_person_contact' and c['value']=='+49 30 9876549' for c in phones)
    assert flags(d)['telephone']
    d['contacts']=[c for c in d['contacts'] if not(c['kind']=='phone' and c['association']=='company')]
    assert not flags(d)['telephone'] and flags(d)['usable_contact']


def test_exact_position_source_uses_legal_role_proof_not_later_contact_card():
    d=parsed(card('Anna Beispiel','Geschäftsführerin','anna@fixture.example.org'))
    p=next(p for p in decision_makers_for(d) if p['name']=='Anna Beispiel')
    assert p['position_source_url']=='https://fixture.example.org/impressum'
    assert p['email_source_url']=='https://fixture.example.org/leadership/'
    original=next(e for e in d['evidence'] if e['field']=='roles' and e['url'].endswith('/impressum') and e['value']['name']=='Anna Beispiel')
    assert 'source_url' not in original['value'] and 'context' not in original['value']


def test_service_heading_never_overrides_the_plain_staff_name_in_its_card():
    html='<section><h2>Digital Strategy</h2><div><p>Carla Beispiel</p><p>Head of Content Strategy</p><a href="mailto:carla@fixture.example.org">E-Mail</a><p>Telefon: +49 30 9876549</p></div></section>'
    people=decision_makers_for(parsed(html))
    assert 'Digital Strategy' not in {p['name'] for p in people}
    p=next(p for p in people if p['name']=='Carla Beispiel')
    assert p['title']=='Head of Content Strategy' and p['email']=='carla@fixture.example.org'
    assert not p['conflicts']


def test_multiple_plain_staff_blocks_cannot_cross_assign_names_roles_or_mailboxes():
    html='<section><h2>Digital Strategy</h2><div><p>Carla Beispiel</p><p>Head of Design</p><a href="mailto:carla@fixture.example.org">E-Mail</a></div><div><p>Dirk Muster</p><p>Head of Finance</p><a href="mailto:dirk@fixture.example.org">E-Mail</a></div></section>'
    people=decision_makers_for(parsed(html))
    assert 'Digital Strategy' not in {p['name'] for p in people}
    assert [(p['title'],p['email']) for p in people if p['name']=='Carla Beispiel']==[('Head of Design','carla@fixture.example.org')]
    assert [(p['title'],p['email']) for p in people if p['name']=='Dirk Muster']==[('Head of Finance','dirk@fixture.example.org')]


def test_explicit_combined_owner_label_survives_adjacent_decorative_text():
    html='<div><h2>Anna Beispiel</h2><div>Inhaber &amp; Geschäftsführung Strategie</div><a href="mailto:anna@fixture.example.org">anna@fixture.example.org</a></div>'
    d=parsed(html);p=next(p for p in decision_makers_for(d) if p['name']=='Anna Beispiel')
    assert 'Inhaber & Geschäftsführung' in p['titles'] and flags(d)['explicit_owners']
    assert flags(d)['owner_business_email']


def test_nested_service_section_with_emphasised_name_does_not_invent_a_person():
    html='''<div class="column"><div class="module"><div><h4><strong>Digital Strategy</strong></h4></div></div>
    <div class="row"><div class="column"><div class="module"><div><p><strong>Carla</strong> Beispiel</p></div></div>
    <div class="module"><div><p>Head of<br>Content Strategy</p><p>E-Mail: <a href="mailto:carla@fixture.example.org">carla@fixture.example.org</a><br>Telefon: <a href="tel:+49309876549">+49 30 9876549</a></p></div></div></div></div></div>'''
    people=decision_makers_for(parsed(html))
    assert 'Digital Strategy' not in {p['name'] for p in people}
    person=next(p for p in people if p['name']=='Carla Beispiel')
    assert person['title']=='Head of Content Strategy' and person['email']=='carla@fixture.example.org'
    assert not person['conflicts']


def test_inline_first_name_emphasis_does_not_create_a_surname_only_person():
    html='''<div class="column"><div class="module"><div><p><strong>Carla</strong> Marie Beispiel</p></div></div>
    <div class="module"><div><p>Geschäftsführung /<br>Head of Finance</p><p>E-Mail: <a href="mailto:carla@fixture.example.org">carla@fixture.example.org</a></p></div></div></div>'''
    people=decision_makers_for(parsed(html))
    assert 'Marie Beispiel' not in {p['name'] for p in people}
    person=next(p for p in people if p['name']=='Carla Marie Beispiel')
    assert person['email']=='carla@fixture.example.org' and 'Geschäftsführung / Head of Finance' in person['titles']
    assert not person['conflicts']


def test_inline_person_name_and_title_spans_preserve_compound_senior_role():
    html='<div><div><span class="person-name">Anna Beispiel</span><span class="person-title">Geschäftsführerin | Head of Creative</span></div><a href="mailto:anna@fixture.example.org" aria-label="Mail"></a></div>'
    d=parsed(html);p=next(p for p in decision_makers_for(d) if p['name']=='Anna Beispiel')
    assert 'Geschäftsführerin | Head of Creative' in p['titles']
    assert p['email']=='anna@fixture.example.org' and flags(d)['senior_management_companies']


def test_contact_person_label_is_not_a_second_person_and_does_not_hide_published_phone():
    html='<div><p><strong><span>Euer</span></strong><strong> Ansprechpartner:<br></strong>Anna Beispiel</p><p>E-Mail: info@fixture.example.org</p><p>Telefon: +49 30 9876549</p></div>'
    d=parsed(html);people=decision_makers_for(d)
    assert {p['name'] for p in people}=={'Anna Beispiel','Bert Muster'}
    p=next(p for p in people if p['name']=='Anna Beispiel')
    assert p['phone']=='+49 30 9876549' and p['email'] is None
    assert any(c.get('association')=='published_person_contact' for c in d['contacts'] if c['kind']=='phone')
