"""Fictional PDF/vCard/management-frontier controls; no network or mailbox."""
import copy
import pytest
from app.crawler import CompanySpider,link_priority
from app.documents import parse_vcard,parse_pdf
from app.decision_makers import decision_makers_for
from .test_executive_contacts import parsed
from .test_contact_documents import real_pdf

DATE='2026-11-20T10:00:00+00:00'


def pdf(lines):
    page=parse_pdf(real_pdf(lines))
    return {**page,'url':'https://fixture.example.org/company-brochure.pdf','retrieved':DATE}


def vcard(fields):
    page=parse_vcard(('BEGIN:VCARD\nVERSION:3.0\n'+fields+'\nEND:VCARD\n').encode())
    return {**page,'url':'https://fixture.example.org/person.vcf','retrieved':DATE}


def person(data,name):
    return next(p for p in decision_makers_for(data) if p['name']==name)


def test_legal_heading_compound_name_and_collective_management_suffix():
    legal='<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p><p><strong>Geschäftsführer</strong><br>Dr. Holger von Fiktiv, Alexander Beispiel, Guido Muster</p><p>Amtsgericht Teststadt HRB 67460</p>'
    people=decision_makers_for(parsed(legal=legal))
    assert {p['name'] for p in people}=={'Dr. Holger von Fiktiv','Alexander Beispiel','Guido Muster'}
    assert all(p['category']=='managing_director' for p in people)
    assert all(p['name'] in p['context'] for p in people)
    legal='<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p><p>Vertreten durch:</p><p>Meike Beispiel, Jörn Muster (Geschäftsführung)</p><p>Amtsgericht Teststadt HRB 67460</p>'
    people=decision_makers_for(parsed(legal=legal))
    assert {p['name'] for p in people}=={'Meike Beispiel','Jörn Muster'}
    assert all(p['category']=='managing_director' and p['titles']==['Vertreten durch (Geschäftsführung)'] for p in people)


def test_sibling_span_name_role_preserves_particles_and_does_not_cross_cards():
    html='<ul><li><span>Günter Beispiel</span><span>Geschäftsführer / Vertrieb</span><p>Softwareberatung</p></li><li><span>Tobias vom Muster</span><span>Leiter Consulting</span><p>Unser Team</p></li></ul>'
    people=decision_makers_for(parsed(html))
    assert next(p for p in people if p['name']=='Günter Beispiel')['titles']==['Geschäftsführer / Vertrieb']
    assert next(p for p in people if p['name']=='Tobias vom Muster')['titles']==['Leiter Consulting']
    assert not any('Leiter Consulting' in p['titles'] for p in people if p['name']=='Günter Beispiel')


def test_supported_ciso_it_leadership_and_separate_authorized_signatory():
    from app.quality import flags
    html='<div><h3>Aline Beispiel</h3><p>Geschäftsführerin</p></div><div><h3>Giuseppe Vito Lo Muster</h3><p>CISO</p></div><div><h2>Robert Beispiel</h2><p>IT-Leitung</p></div><div><h3>Nicole Muster</h3><p>Prokuristin · Vertrieb</p><a href="mailto:nm@fixture.example.org">nm@fixture.example.org</a></div>'
    data=parsed(html)
    assert person(data,'Giuseppe Vito Lo Muster')['category']=='executive'
    assert person(data,'Robert Beispiel')['category']=='senior_management'
    p=person(data,'Nicole Muster')
    assert p['category']=='authorized_signatory' and p['email']=='nm@fixture.example.org'
    signatory=parsed('<article class="person"><h3>Nicole Muster</h3><p>Prokuristin · Vertrieb</p><a href="mailto:nm@fixture.example.org">nm@fixture.example.org</a></article>',legal='<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p><p>Amtsgericht Teststadt HRB 67460</p>')
    assert flags(signatory)['person_business_email']
    assert not flags(signatory)['management_names'] and not flags(signatory)['senior_management_companies'] and not flags(signatory)['explicit_owners']
    from app.decision_makers import category_for
    assert category_for('Prokuristin / Head of Finance')=='senior_management'
    assert category_for('Prokuristin / Geschäftsführerin')=='managing_director'
    assert category_for('Chief Information Security Officer')=='executive'
    p=person(parsed('<div class="person"><h3>Anna Beispiel</h3><p>CISO</p><a href="mailto:ciso@fixture.example.org">ciso@fixture.example.org</a></div>'),'Anna Beispiel')
    assert p['email'] is None


def test_explicit_site_provider_and_insurer_are_not_legal_operator_or_team_guard():
    legal='<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p><p>Vertreten durch:</p><p>Aline Beispiel</p><p>Amtsgericht Teststadt HRB 67460</p><h2>Angaben zur Berufshaftpflichtversicherung</h2><p>Other Insurer AG</p><p>Fremdweg 3</p><p>10115 Berlin</p><h2>Website Konzeption, Umsetzung und Betreuung</h2><p>Foreign Web Agency GmbH</p><p>Geschäftsführer: Fremd Muster</p>'
    data=parsed('<div><h3>Aline Beispiel</h3><p>Geschäftsführerin</p></div>',legal=legal)
    assert not any(d['multiple_operators'] for d in data['entity_diagnostics'])
    assert person(data,'Aline Beispiel')['category']=='managing_director'
    assert 'Fremd Muster' not in {p['name'] for p in decision_makers_for(data)}
    assert not any('Fremdweg' in str(a) for a in data.get('locations',[]))


def test_regulatory_chamber_address_is_not_company_address_or_person_contact():
    legal='<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p><p>Geschäftsführerin: Anna Beispiel</p><p>Amtsgericht Teststadt HRB 67460</p><h2>Aufsichtsbehörde</h2><p>Handelskammer Teststadt</p><p>Fremdplatz 8</p><p>10115 Berlin</p><a href="mailto:aufsicht@chamber.example.org">aufsicht@chamber.example.org</a><h2>Berufsbezeichnung und berufsrechtliche Regelungen</h2><p>Zuständige Kammer:</p><p>Handelskammer Teststadt</p><p>Fremdplatz 8</p><p>10115 Berlin</p>'
    data=parsed(legal=legal)
    assert data['registered_address'] is None
    assert not any('Fremdplatz' in str(a) for a in data.get('locations',[]))
    assert not any('chamber.example.org' in c.get('value','') for c in data['contacts'])
    assert person(data,'Anna Beispiel')['email'] is None


def test_conflicting_phone_link_target_is_not_company_phone_but_valid_own_line_survives():
    from app.quality import flags,phone_key
    legal='<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p><p>Geschäftsführerin: Anna Beispiel</p><p>Amtsgericht Teststadt HRB 67460</p><p>Telefon: <a href="tel:0049309876540">+49 30 9876540</a></p><footer><a href="tel:+40(0)309876540">+49 30 9876540</a></footer>'
    data=parsed(legal=legal)
    phones=[c for c in data['contacts'] if c['kind']=='phone' and c['association']=='company']
    assert len(phones)==1 and phone_key(phones[0]['value'])=='+49309876540'
    assert any(c['association']=='conflicting_link_target' and c['value']=='+40(0)309876540' for c in data['contacts'])
    assert any(c['field']=='contacts.phone' and c['target']=='+40(0)309876540' for c in data['conflicts'])
    assert flags(data)['telephone'] and data['outcome']=='needs_review'


def test_only_conflicting_phone_link_is_review_candidate_not_general_telephone():
    from app.quality import flags
    data=parsed('<p>Telefon: <a href="tel:+40309876540">+49 30 9876540</a></p>')
    assert not flags(data)['telephone']
    assert all(c['association']!='company' for c in data['contacts'] if c['kind']=='phone')
    assert any(p['field']=='contacts' and p['value'].get('association')=='conflicting_link_target' for p in data['evidence'])


def test_phone_formatting_equivalence_does_not_create_a_conflict():
    from app.quality import flags
    data=parsed('<p>Telefon: <a href="tel:+49309876540">030 / 987 654 0</a></p>')
    assert flags(data)['telephone'] and not any(c['field']=='contacts.phone' for c in data['conflicts'])


def test_explicit_third_party_hotline_section_stays_separate_from_own_contacts():
    from app.quality import phone_key
    html='<section><h2>Telefonverzeichnis</h2><h3>Unser Unternehmen</h3><p><a href="tel:+49309876540">Zentrale +49 30 9876540</a></p><h3>Support-Hotlines der Anbieter</h3><h4>Support</h4><div><a href="tel:+49309876541">Provider Support +49 30 9876541</a><p>Telefon: +49 30 9876542</p></div><h4>Spezial-Hotlines</h4><div><a href="tel:+498001234567">0800 1234567</a></div><h3>Eigener Support</h3><p><a href="tel:+49309876543">+49 30 9876543</a></p></section><section><h3>Anwendersupport</h3><a href="tel:+49309876541">+49 30 9876541</a></section>'
    data=parsed(html)
    own={phone_key(c['value']) for c in data['contacts'] if c['kind']=='phone' and c['association']=='company'}
    assert own=={'+49309876540','+49309876543'}
    thirdparty=[p for p in data['evidence'] if p['field']=='published_third_party_contact']
    assert {phone_key(p['value']['value']) for p in thirdparty}=={'+49309876541','+498001234567'}
    assert all(p['url'].endswith('/leadership/') and p['retrieved'] for p in thirdparty)
    assert not any(p['field']=='contacts.phone' for p in data['conflicts'])
    assert any(c['kind']=='phone' and c['association']=='third_party_or_shared_support' for c in data['contacts'])


def test_generic_support_label_alone_does_not_discard_own_telephone():
    from app.quality import flags
    data=parsed('<section><h3>Support</h3><a href="tel:+49309876540">+49 30 9876540</a></section>')
    assert flags(data)['telephone'] and not any(p['field']=='published_third_party_contact' for p in data['evidence'])


def test_same_phone_own_and_provider_claims_stay_visible_without_silently_resolving_ownership():
    from app.quality import flags
    from .test_executive_contacts import LEGAL
    data=parsed('<section><h3>Support-Hotlines der Anbieter</h3><a href="tel:+49309876540">+49 30 9876540</a></section>',legal=LEGAL+'<p>Telefon Zentrale: <a href="tel:+49309876540">+49 30 9876540</a></p>')
    assert not flags(data)['telephone']
    assert any(c['kind']=='phone' and c['association']=='third_party_or_shared_support' and c['association_conflict']['company_page_urls'] for c in data['contacts'])
    assert any(p['field']=='published_third_party_contact' for p in data['evidence'])
    assert any(c['field']=='contacts.phone_association' and c['provider_page_urls'] for c in data['conflicts'])


def test_person_phone_conflict_withholds_both_values_without_losing_named_email():
    data=parsed('<article class="person"><h3>Anna Beispiel</h3><p>Geschäftsführerin</p><a href="mailto:anna@fixture.example.org">anna@fixture.example.org</a><p>Telefon: <a href="tel:+40309876540">+49 30 9876540</a></p></article>')
    p=person(data,'Anna Beispiel')
    assert p['email']=='anna@fixture.example.org' and p['phone'] is None
    assert any(c['field']=='phone' and c.get('target')=='+40309876540' for c in p['conflicts'])


def test_hyphen_alias_uses_registered_legal_block_not_footer_but_distinct_ids_remain_review():
    from app.extraction import entity_scope
    blocks=['Test Nord-Stern GmbH','Geschäftsführerin: Anna Beispiel','Amtsgericht Teststadt HRB 67460','Test Nord Stern GmbH']
    scoped,name,multiple=entity_scope(blocks,'Test Nord Stern GmbH')
    assert name=='Test Nord-Stern GmbH' and not multiple and 'Geschäftsführerin: Anna Beispiel' in scoped
    _,_,multiple=entity_scope([*blocks,'Amtsgericht Teststadt HRB 98765'],'Test Nord Stern GmbH')
    assert multiple
    scoped,name,multiple=entity_scope(['Test Nordstern GmbH','Amtsgericht Teststadt HRB 67460','Test Nordstern GmbH','Amtsgericht Teststadt HRB 98765'],'Test Nordstern GmbH')
    assert multiple and not scoped and name is None
    legal='<h1>Test Nordstern GmbH</h1><div><p>Test Nordstern GmbH<br>Am Amtsgerichtsplatz 8<br>10115 Berlin</p><p>Geschäftsführerin: Anna Beispiel</p><p>Registergericht: AG Berlin Charlottenburg</p><p>Registernummer: HRB 67460</p></div><p>IT-Beratung</p>'
    assert person(parsed(legal=legal),'Anna Beispiel')['category']=='managing_director'


def test_real_multiple_operators_still_block_unspecified_group_roster():
    legal='<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p><p>Geschäftsführer: Anna Beispiel</p><p>Amtsgericht Teststadt HRB 67460</p><h2>Foreign Division AG</h2><p>Geschäftsführer: Otto Muster</p><p>Schweiz</p>'
    data=parsed('<li><span>Fremd Beispiel</span><span>CEO</span><p>Foreign Division AG</p><a href="mailto:fremd@other.example.org">fremd@other.example.org</a></li>',legal=legal)
    assert any(d['multiple_operators'] for d in data['entity_diagnostics'])
    assert {p['name'] for p in decision_makers_for(data)}=={'Anna Beispiel'}


def test_pdf_neighbouring_nonmanager_email_is_not_given_to_named_cto():
    data=parsed(documents=[pdf(['Contact: Carla Beispiel','carla@fixture.example.org','Test Nordstern GmbH','Dirk Muster','CTO'])])
    p=person(data,'Dirk Muster')
    assert p['titles']==['CTO'] and p['email'] is None and p['email_source_url'] is None
    assert data['outcome']=='qualified'


def test_two_pdf_records_retain_each_name_title_and_only_own_mailbox():
    data=parsed(documents=[pdf(['Test Nordstern GmbH','Marta Müller','CTO','marta@fixture.example.org',
                               'Test Nordstern GmbH','Nora Beispiel','CFO','nora@fixture.example.org'])])
    for name,title,email in [('Marta Müller','CTO','marta@fixture.example.org'),('Nora Beispiel','CFO','nora@fixture.example.org')]:
        p=person(data,name)
        assert p['titles']==[title] and p['email']==email
        proof=next(e for e in p['evidence'] if e['field']=='roles.email')
        assert proof['attribution_scope']=='single_published_pdf_record' and proof['document_type']=='pdf'
        assert proof['retrieved']==DATE and proof['url'].endswith('.pdf')


def test_title_between_distinct_pdf_names_is_ambiguous_not_an_invented_role():
    data=parsed(documents=[pdf(['Test Nordstern GmbH','Carla Beispiel','CTO','Dirk Muster','dirk@fixture.example.org'])])
    assert not {'Carla Beispiel','Dirk Muster'}.intersection(p['name'] for p in decision_makers_for(data))


@pytest.mark.parametrize('line',['Former management','Ehemalige Geschäftsführung','Our client: Other Agency GmbH'])
def test_pdf_former_or_customer_management_is_not_current_own_management(line):
    data=parsed(documents=[pdf(['Test Nordstern GmbH',line,'Dirk Muster','CTO','dirk@fixture.example.org'])])
    assert 'Dirk Muster' not in {p['name'] for p in decision_makers_for(data)}


def test_pdf_generic_mailbox_never_becomes_individual_contact():
    p=person(parsed(documents=[pdf(['Test Nordstern GmbH','CTO: Dirk Muster','info@fixture.example.org'])]),'Dirk Muster')
    assert p['email'] is None and p['email_classification']=='generic_company_email'


def test_vcard_structured_organisation_keeps_department_and_matches_exact_legal_entity():
    doc=vcard('FN:Carla Beispiel\nTITLE:CTO\nORG:Test Nordstern GmbH;Management\nEMAIL;TYPE=WORK:carla@fixture.example.org')
    card=doc['named_contacts'][0]
    assert card['organisation']=='Test Nordstern GmbH' and card['organisation_units']==['Management']
    assert card['organisation_full']=='Test Nordstern GmbH ; Management'
    p=person(parsed(documents=[doc]),'Carla Beispiel')
    assert p['email']=='carla@fixture.example.org' and p['email_source_url'].endswith('.vcf')
    assert 'Management' in p['context']


@pytest.mark.parametrize('org',['ORG:Other Agency GmbH;Management','ORG:Test Nordstern GmbH;Other Agency GmbH',
                               'ORG:Test Nordstern GmbH\nORG:Other Agency GmbH'])
def test_vcard_foreign_entity_or_ambiguous_multiple_organisations_is_not_silently_merged(org):
    doc=vcard('FN:Carla Beispiel\nTITLE:CTO\n'+org+'\nEMAIL;TYPE=WORK:carla@fixture.example.org')
    assert 'Carla Beispiel' not in {p['name'] for p in decision_makers_for(parsed(documents=[doc]))}


def test_vcard_n_fallback_preserves_published_additional_prefix_and_suffix_fields():
    doc=vcard('N:Beispiel;Anna;Maria;Dr.;Jr.\nTITLE:CEO\nORG:Test Nordstern GmbH\nEMAIL;TYPE=WORK:anna@fixture.example.org')
    card=doc['named_contacts'][0]
    assert card['name']=='Dr. Anna Maria Beispiel Jr.'
    assert card['name_components']==['Beispiel','Anna','Maria','Dr.','Jr.']
    assert person(parsed(documents=[doc]),'Dr. Anna Maria Beispiel Jr.')['email']=='anna@fixture.example.org'


def test_vcard_escaped_family_separator_is_preserved_not_an_invented_person():
    doc=vcard('N:Beispiel\\; Zweig;Anna;;;\nTITLE:CEO\nORG:Test Nordstern GmbH\nEMAIL;TYPE=WORK:anna@fixture.example.org')
    assert doc['named_contacts'][0]['name']=='Anna Beispiel; Zweig'
    assert doc['named_contacts'][0]['name_components'][:2]==['Beispiel; Zweig','Anna']
    assert 'Zweig Beispiel' not in {p['name'] for p in decision_makers_for(parsed(documents=[doc]))}


def test_vcard_fn_remains_the_published_display_name_without_guessing_salutation():
    doc=vcard('FN:Anna Beispiel\nN:Beispiel;Anna;Maria;Dr.;Jr.\nTITLE:CEO\nORG:Test Nordstern GmbH')
    assert doc['named_contacts'][0]['name']=='Anna Beispiel'
    assert doc['named_contacts'][0]['salutation'] is None


def test_firstparty_staff_blog_biography_has_priority_but_unrelated_blog_stays_out():
    assert link_priority('https://fixture.example.org/blog/team/anna-beispiel/','Anna Beispiel')==850
    assert link_priority('https://fixture.example.org/blog/management-software/','Management software')==0
    assert link_priority('https://fixture.example.org/blog/our-client-ceo/','Customer CEO story')==0


def test_general_contact_index_dedup_does_not_hide_person_contact_children():
    spider=CompanySpider('https://fixture.example.org/',8,'/unused')
    spider.pages=[{'url':'https://fixture.example.org/kontakt'}]
    spider.scheduled.add('https://fixture.example.org/kontakt')
    spider.frontier={'https://fixture.example.org/en/contact':(800,1),
                     'https://fixture.example.org/kontakt/anna-beispiel':(800,2)}
    requests=list(spider.next_request())
    assert len(requests)==1 and requests[0].url.endswith('/kontakt/anna-beispiel')
    spider.pages=[{'url':'https://fixture.example.org/kontakt/anna-beispiel'}]
    spider.scheduled={'https://fixture.example.org/','https://fixture.example.org/kontakt/anna-beispiel'}
    assert list(spider.next_request())[0].url.endswith('/en/contact')


def legacy_pdf(email='wrong@fixture.example.org'):
    role={'name':'Dirk Muster','entity_type':'person','title':'CTO','email':email,'phone':'+49 30 9876540'}
    base={'url':'https://fixture.example.org/company-brochure.pdf','retrieved':DATE,
          'method':'PDF text: bounded named leadership and company passage',
          'context':'Contact: Carla Beispiel '+email+' Test Nordstern GmbH Dirk Muster CTO Telefon +49 30 9876540'}
    return {'website':'https://fixture.example.org/','roles':[role],
            'evidence':[{**base,'field':'roles','value':copy.deepcopy(role)},
                        {**base,'field':'roles.email','value':email},{**base,'field':'roles.phone','value':role['phone']}]}


def test_legacy_pdf_proximity_is_review_with_original_candidates_proofs_and_no_mutation():
    data=legacy_pdf();before=copy.deepcopy(data);p=person(data,'Dirk Muster')
    assert p['email'] is None and p['phone'] is None and p['email_classification']=='needs_verification'
    assert p['email_candidates']==['wrong@fixture.example.org'] and p['phone_candidates']==['+49 30 9876540']
    assert any(c.get('reason_code')=='unsafe_legacy_pdf_proximity' for c in p['conflicts'])
    assert p['email_candidate_evidence'][0]['source']['url'].endswith('.pdf')
    assert next(e for e in p['evidence'] if e['field']=='roles.email')['classification']=='needs_verification'
    assert data==before


def test_independent_html_email_survives_an_unproved_legacy_pdf_value():
    data=legacy_pdf();data['roles'].append({'name':'Dirk Muster','entity_type':'person','title':'CTO','email':'dirk@fixture.example.org'})
    data['evidence'].append({'field':'roles.email','value':'dirk@fixture.example.org','url':'https://fixture.example.org/team/',
                             'retrieved':DATE,'method':'bounded first-party leadership card','context':'Dirk Muster CTO dirk@fixture.example.org'})
    before=copy.deepcopy(data);p=person(data,'Dirk Muster')
    assert p['email']=='dirk@fixture.example.org' and p['email_classification']=='publicly_attributed_work_email'
    assert p['email_source_url']=='https://fixture.example.org/team/' and p['phone'] is None
    assert not any(c['field']=='email' for c in p['conflicts'])
    assert p['email_candidates']==['wrong@fixture.example.org'] and data==before


def test_management_availability_uses_recovered_source_roles_without_rewriting_raw_rows():
    from app.quality import flags
    from .test_retained_management import retained
    data=retained('Carla Beispiel',title='Geschäftsführerin:');before=copy.deepcopy(data)
    assert not data['roles']
    result=flags(data)
    assert result['management_names'] and result['director_names'] and not result['explicit_owners']
    assert not result['management_email'] and data==before


def test_representative_is_not_management_and_management_never_implies_owner():
    from app.quality import flags
    data=parsed(legal='<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p><p>Vertreten durch: Carla Beispiel</p>')
    assert person(data,'Carla Beispiel')['category']=='company_representative'
    assert not flags(data)['management_names'] and not flags(data)['director_names'] and not flags(data)['explicit_owners']
    from .test_retained_management import retained
    data=retained('Carla Beispiel',title='Geschäftsführerin:')
    data['roles'].append({'name':'Carla Beispiel','title':'Owner','entity_type':'person'})
    assert flags(data)['director_names'] and not flags(data)['explicit_owners']


def test_email_uncertainty_does_not_erase_an_independently_published_management_role():
    from app.quality import flags
    content='<article class="person"><h2>Carla Beispiel</h2><p>CTO</p><a href="mailto:carla@other.example">carla@fixture.example.org</a></article>'
    data=parsed(content,legal='<h1>Test Nordstern GmbH</h1><p>IT-Beratung</p>')
    result=flags(data)
    assert result['management_names'] and result['senior_management_companies']
    assert not result['management_email'] and not result['person_business_email']


def test_explicit_person_owner_requires_its_own_source_not_only_a_director_proof():
    from app.quality import flags
    role={'name':'Carla Beispiel','entity_type':'person','title':'Gesellschafterin'}
    data={'roles':[role],'evidence':[{'field':'roles','value':copy.deepcopy(role),'url':'https://fixture.example.org/impressum',
                                    'retrieved':DATE,'method':'Explicit published ownership','context':'Gesellschafterin: Carla Beispiel'}]}
    result=flags(data)
    assert result['explicit_owners'] and not result['management_names'] and not result['director_names']


def test_missing_canonical_identity_does_not_crash_metrics_or_invent_a_proved_manager(monkeypatch):
    from app import decision_makers
    from app.quality import flags
    incomplete={'name':'Carla Beispiel','title':'CTO','titles':['CTO'],'email':None,'email_classification':'not_found','conflicts':[],'evidence':[]}
    monkeypatch.setattr(decision_makers,'decision_makers_for',lambda data,company_id=None:[copy.deepcopy(incomplete)])
    result=flags({})
    assert not result['management_names'] and not result['director_names'] and not result['management_email']
