import copy
import re
from urllib.parse import urlsplit
from urllib.parse import unquote
from shapely.geometry import shape, Point
from .extraction import folding,tokens,legal_form

QUALIFICATION_VERSION='2026-11-20.2'


def normalise_retained_facts(d):
    """Decode a published URI, not a guessed contact; works on saved evidence."""
    from .quality import phone_key,phone_available,GENERAL,RESTRICTED
    for role in d.get('roles',[]):
        email=role.get('email')
        if not email or not (GENERAL.match(email) or RESTRICTED.match(email)):continue
        role['email']=None
        association='restricted_business_contact' if RESTRICTED.match(email) else 'company'
        contact={'kind':'email','value':email,'association':association}
        proofs=[e for e in d.get('evidence',[]) if e.get('field')=='roles.email' and e.get('value')==email]
        if proofs and not any(c.get('kind')=='email' and c.get('value')==email for c in d.get('contacts',[])):d.setdefault('contacts',[]).append(contact)
        for proof in proofs:
            proof['field']='contacts';proof['value']=dict(contact)
            proof['method']=proof.get('method','DOM rules')+'; shared-purpose mailbox, no personal attribution'
        for proof in d.get('evidence',[]):
            if proof.get('field')=='roles' and isinstance(proof.get('value'),dict) and proof['value'].get('email')==email:proof['value']['email']=None
        d['field_warnings']=list(dict.fromkeys(d.get('field_warnings',[])+['A shared-purpose mailbox was removed from a named role; it does not establish a person-specific email.']))
    for proof in d.get('evidence',[]):
        value=proof.get('value')
        if proof.get('field')!='contacts' or not isinstance(value,dict) or value.get('kind')!='phone' or not proof.get('url','').startswith(('http://','https://')):continue
        original=value['value'];decoded=unquote(original).strip()
        if decoded!=original and phone_available(decoded):
            proof['value']={**value,'value':decoded,'published_uri_value':original}
            proof['method']=proof.get('method','DOM rules')+'; published telephone URI percent-decoded'
    contacts=[]
    for contact in d.get('contacts',[]):
        if contact.get('kind')!='phone':contacts.append(contact);continue
        original=contact['value'];decoded=unquote(original).strip()
        proofs=[e for e in d.get('evidence',[]) if e.get('field')=='contacts' and isinstance(e.get('value'),dict) and original in (e['value'].get('value'),e['value'].get('published_uri_value')) and e.get('url','').startswith(('http://','https://'))]
        if decoded!=original and proofs and phone_available(decoded):
            contact={**contact,'value':decoded}
        if not phone_available(contact['value']):
            d['field_warnings']=list(dict.fromkeys(d.get('field_warnings',[])+['A malformed or incomplete published telephone value was withheld; no corrected number was guessed.']))
            for proof in proofs:proof['field']='rejected_contact'
            continue
        existing=next((c for c in contacts if c.get('kind')=='phone' and phone_key(c['value'])==phone_key(contact['value'])),None)
        if existing is None:contacts.append(contact)
        elif contact.get('association')=='company':contacts[contacts.index(existing)]=contact
    d['contacts']=contacts
    court=d.get('register_court')
    if court:
        corrected=re.split(r'\s+(?:unter|zur|mit|gemäß)\b',court,flags=re.I)[0]
        if corrected!=court:
            proofs=[e for e in d.get('evidence',[]) if e.get('field')=='register_court' and e.get('value')==court]
            if proofs:
                d['register_court']=corrected
                for proof in proofs:
                    proof['value']=corrected;proof['method']=proof.get('method','DOM rules')+'; court clause boundary'


def attribution_guards(d,candidate):
    from .quality import PERSON_LABEL
    label_name=re.compile(r'^(?:(?:er|der|die|name|herr|frau)\s+)?(?:geschäftsführ\w*|vertretungsberechtigt\w*|vorstand\w*|managing directors?|chief executive officer|ceo)$',re.I)
    bad={r['name'] for r in d.get('roles',[]) if r.get('entity_type')=='person' and (label_name.fullmatch(r['name'].strip()) or PERSON_LABEL.fullmatch(r['name'].strip()))}
    if bad:
        d['roles']=[r for r in d['roles'] if r['name'] not in bad]
        d['evidence']=[e for e in d.get('evidence',[]) if not (e.get('field')=='roles' and isinstance(e.get('value'),dict) and e['value'].get('name') in bad)]
        d['field_warnings']=list(dict.fromkeys(d.get('field_warnings',[])+['A management-role label was rejected as a person name; the actual name remains unknown unless separately evidenced.']))
    published=d.get('legal_name')
    if not published:return
    generic={'services','service','systems','system','solutions','solution','group','company','consultants','business','technology','international','berlin','hamburg','munchen','muenchen','systemhaus'}
    names=[r.get('legal_name') or r.get('name') or '' for r in candidate.get('discovery_records') or [candidate]]
    def stem(value):
        return re.sub(r'[^a-z0-9]','',folding(re.sub(r'\b(?:GmbH|AG|UG|OHG|KG|haftungsbeschränkt)\b','',value,flags=re.I)))
    same_name=any(stem(n)==stem(published) or bool((tokens(n)-generic)&(tokens(published)-generic)) for n in names)
    branch=any(re.search(r'/(?:standorte?|locations?|branches?)/',urlsplit(u).path,re.I) for u in candidate.get('websites') or [] if isinstance(u,str))
    branch_unresolved=branch and not any(legal_form(n)==d.get('legal_form') for n in names)
    reason=None
    relation=d.get('explicit_operator_relationship') or {}
    linked=relation.get('legal_name')==published and any(tokens(n) and len(tokens(n)&tokens(relation.get('brand','')))/len(tokens(n))>=.75 for n in names)
    source_forms={legal_form(n) for n in names if legal_form(n)}
    if source_forms and d.get('legal_form') not in source_forms:
        reason='The discovered and published legal forms identify potentially different entities; the relationship is not established.'
    elif not same_name and not linked:
        reason='The retained evidence does not establish the relationship between the discovered trading name and the published legal entity. Third-party references are not company identity evidence.'
    elif branch_unresolved and not linked:
        reason='A group website legal notice does not establish the local branch/subsidiary legal entity; attribution requires specific company evidence.'
    if reason:
        name_proofs=[copy.deepcopy(e) for e in d.get('evidence',[]) if e.get('field')=='legal_name']
        d.setdefault('entity_diagnostics',[]).append({'unattributed_legal_name':published,'reason':reason,
                'observed_roles_not_attributed':[{k:r.get(k) for k in ('name','title','entity_type')} for r in d.get('roles',[])],
                'observed_register_not_attributed':{k:d.get(k) for k in ('register_court','register_type','register_number')},
                'source_urls':[e['url'] for e in d.get('evidence',[]) if e.get('field')=='legal_name']})
        d['conflicts']=d.get('conflicts',[])+[{'field':'legal_identity','context':reason}]
        for key in ('legal_name','legal_form','registered_address','register_court','register_type','register_number'):d[key]=None
        d['roles']=[];d['identity_match']=False;d['entity_attribution_reason']=reason
        d['locations']=[loc for loc in d.get('locations',[]) if loc.get('kind')!='published_office']
        for contact in d.get('contacts',[]):contact['association']='unattributed_business_contact'
        for entry in d.get('evidence',[]):
            if entry.get('field')=='contacts' and isinstance(entry.get('value'),dict):entry['value']['association']='unattributed_business_contact'
        fields={'legal_name','legal_form','registered_address','register_court','register_type','register_number','roles','roles.email','roles.phone'}
        d['evidence']=[e for e in d.get('evidence',[]) if e.get('field') not in fields]
        for proof in name_proofs:
            d['evidence'].append({**proof,'field':'unattributed_legal_entity','method':'observed legal entity; relationship to researched company unproven','context':reason})
        d['registration_status']='not_attributed'


def _published_candidate_address_matches(location,address):
    """Full street/house number and five-digit postcode, never city prefixes."""
    postcode=str(location.get('postcode') or '').strip()
    supplied_postcode=str(address.get('postcode') or '').strip()
    if not re.fullmatch(r'\d{5}',postcode):return False
    freeform=str(address.get('freeform') or '')
    if not supplied_postcode:
        match=re.search(r'(?<!\d)(\d{5})(?!\d)',freeform)
        supplied_postcode=match[1] if match else ''
    if postcode!=supplied_postcode:return False
    def street_key(value):
        value=folding(str(value or '')).replace('ß','ss')
        value=re.sub(r'strasse\b|str\.', 'str',value)
        return re.sub(r'[^a-z0-9]','',value)
    published=str(location.get('street') or str(location.get('address') or '').split(postcode)[0]).strip(' ,')
    supplied=re.split(r'(?<!\d)'+re.escape(postcode)+r'(?!\d)',freeform,maxsplit=1)[0].strip(' ,')
    return bool(re.search(r'\d',published) and street_key(published) and street_key(published)==street_key(supplied))


def finalize(d,candidate,profiles,allowed,geography=None):
    from .claims import reconcile_claims
    reconcile_claims(d)
    normalise_retained_facts(d)
    attribution_guards(d,candidate)
    d['qualification_version']=QUALIFICATION_VERSION
    coords=candidate.get('coordinates')
    inside=bool(coords and (not geography or shape(geography['geometry']).covers(Point(*coords))))
    geo=bool(candidate.get('source_adapter') in ('overture','osm') and inside and candidate.get('geographic_match'))
    if not geo and geography:
        for loc in d.get('locations',[]):
            if loc.get('kind')!='published_office':continue
            for area in geography.get('areas',[]):
                if area.get('id','').startswith('municipality:') and folding(loc.get('locality'))==folding(area['name']):
                    if area.get('same_name_count',1)==1 or (loc.get('region') and folding(loc['region']) in (folding(area.get('state')),folding(area.get('district')))):geo=True
                if area.get('id','').startswith('state:') and loc.get('region') and folding(loc['region'])==folding(area['name']):geo=True
            if not geo and inside:
                for address in candidate.get('addresses') or []:
                    supplied=folding(address.get('freeform'))
                    street=folding(loc.get('street') or loc.get('address','').split(loc.get('postcode') or '\x00')[0]).strip(' ,')
                    if street and street in supplied and loc.get('postcode') and loc['postcode'] in supplied:geo=True
    # A provider point in a selected municipality is discovery evidence, not a
    # resolution of a contradictory current company-published office. A head
    # office elsewhere is legitimate when a selected-area branch is published
    # too; otherwise preserve both claims and ask for review, never exclusion.
    selected=[a for a in (geography or {}).get('areas',[]) if a.get('id','').startswith('municipality:')]
    published=[loc for loc in d.get('locations',[]) if loc.get('kind')=='published_office' and loc.get('locality')]
    corroborated=any(folding(loc['locality'])==folding(area['name']) and
        (area.get('same_name_count',1)==1 or (loc.get('region') and folding(loc['region']) in (folding(area.get('state')),folding(area.get('district')))))
        for loc in published for area in selected)
    # A short locality or municipal subdivision need not equal the full
    # administrative name. Only an exact published street/house-number and
    # postcode match to this discovered address, at a point inside the stored
    # selected polygon, can corroborate that case. No name-prefix aliases.
    if not corroborated and selected and inside and candidate.get('source_adapter') in ('overture','osm'):
        corroborated=any(_published_candidate_address_matches(loc,address)
            for loc in published for address in candidate.get('addresses') or [])
    outside=selected and published and not corroborated
    d.pop('geographic_conflicts',None)
    if outside:
        geo=False
        d['geographic_conflicts']=[{'field':'geographic_match','url':loc.get('source_url'),
            'selected_municipalities':[a['name'] for a in selected],
            'published_locality':loc['locality'],
            'context':'Published office does not corroborate an office in the selected municipality; discovery coordinates alone cannot resolve this geographic uncertainty.'}
            for loc in published]
    d['geographic_match']=geo
    crawl=d.get('crawl',{})
    reasons=[]
    if candidate.get('operating_status')=='permanently_closed':
        outcome='excluded';reasons=['Discovery reports permanently closed; this is not registry status.']
    elif d.get('profile_exclusions'):
        outcome='excluded';reasons=['Profile exclusions override matches: '+', '.join(d['profile_exclusions'])]
    elif d.get('identity_match') and d.get('legal_form') and d['legal_form'] not in allowed:
        outcome='excluded';reasons=['Published legal form '+d['legal_form']+' is outside the selected allowlist.']
    else:
        if d.get('entity_attribution_reason'):reasons.append(d['entity_attribution_reason'])
        if not candidate.get('websites'):reasons.append('No website URL supplied by the discovery source.')
        elif crawl.get('skip_reason')=='rejected_url':reasons.append('Website not attempted: discovery URL rejected. '+'; '.join(crawl.get('errors',[])))
        elif crawl.get('skip_reason')=='website_limit':reasons.append('Website not attempted: configured website-attempt limit reached.')
        elif not crawl.get('page_count',len(crawl.get('page_manifest',[]))):
            reasons.append('Website unavailable: '+'; '.join(crawl.get('errors') or ['No permitted company page returned.']))
        if not d.get('identity_match'):reasons.append('Candidate-to-website identity is insufficiently corroborated.')
        if outside:
            reasons.append('Published office locality ('+', '.join(dict.fromkeys(loc['locality'] for loc in published))+') does not corroborate an office in the selected municipality ('+', '.join(a['name'] for a in selected)+'); discovery coordinates alone cannot resolve this geographic uncertainty.')
        elif not geo:reasons.append('No evidenced business office in the selected areas; an uncorroborated CSV location is insufficient.')
        if not d.get('profiles'):reasons.append('No selected business-profile evidence found on the visited company pages: '+', '.join(p['name'] for p in profiles)+'.')
        if not d.get('legal_form'):
            reasons.append('Allowed legal form not explicitly established from company legal identity.')
            if not d.get('legal_notice_urls'):reasons.append('No Impressum/legal notice fetched within the crawl limits.')
        if d.get('conflicts'):reasons.append('Conflicting company identity evidence requires review.')
        if candidate.get('operating_status') not in (None,'open'):reasons.append('Discovery reports a temporary closure or suspect operating state; review the office evidence.')
        if crawl.get('skip_reason') in ('website_limit','missing_website','rejected_url') and not crawl.get('page_count'):
            # No company-site validation took place. Do not present untested
            # identity/legal/profile fields as failed extraction checks.
            reasons=[{'website_limit':'Website not attempted: configured website-attempt limit reached.',
                      'missing_website':'No website URL supplied by the discovery source.',
                      'rejected_url':'Website not attempted: discovery URL rejected. '+'; '.join(crawl.get('errors',[]))}[crawl['skip_reason']]]
        outcome='needs_review' if reasons else 'qualified'
    d['outcome']=outcome;d['reasons']=reasons
    from .assessment import assessment
    d['assessment']=assessment(d)
    d['ranking_reasons']=[label for yes,label in [(geo,'Evidenced office in selected geography'),(d.get('identity_match'),'Company identity corroborated'),(d.get('profiles'),'Company-site service evidence'),(d.get('legal_form') in allowed,'Published allowed legal form')] if yes]
    d['rank']=int(geo)*1000+int(bool(d.get('identity_match')))*500+int(bool(d.get('profiles')))*200+int(d.get('legal_form') in allowed)*100+min(99,len(d.get('evidence',[])))
    return d


def requalify(saved,candidate,config):
    return finalize(copy.deepcopy(saved),candidate,config['profiles'],config['legal_forms'],config)
