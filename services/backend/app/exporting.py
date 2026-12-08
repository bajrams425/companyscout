import json
import copy
import os
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit
import xlsxwriter
from sqlalchemy import select, func
from .db import DB, Run, Snapshot, Company, Export, Candidate, now, uid
from .config import settings
from .privacy import privacy_lock
from .quality import quality_metrics, GENERAL, RESTRICTED, EMAIL, phone_available,phone_key
from .assessment import assessment, assessment_metrics, presented

EXPORT_VERSION='2026-11-20.9'

CONTACT_COLUMNS=['Nr','Firma','Person','Position','E-Mail','Anrede','Hinweis','Telefon (Person)','Telefon (Firma)','Webseite','PLZ','Ort',
                 'Quelle - Firma','Quelle - Person','Quelle - Position','Quelle - E-Mail','Quelle - Telefon','LinkedIn (Person)','LinkedIn (Firma)',
                 'Mitarbeiter','Adresse (Handelsregister)','PLZ (HR)','Ort (HR)','Land','Zona',
                 'E-Mail verification classification','Rechtsform','Registernummer (Webseitenangabe)','Erfasst am','Quellenstatus','Kontakt-Prüfstatus',
                 'Unternehmens-ID','Personen-ID','Managementkategorie','Veröffentlichte Anschrift (Webseite)','Nachweiskontext','Zuordnungskonflikte','Berufliches Profil (Person)']
CONTACT_WIDTHS=[7,32,25,34,34,12,47,23,23,36,10,22,38,38,38,38,38,35,35,14,38,11,24,13,18,35,15,28,24,30,34,38,32,25,42,65,60,40]
CONTACT_COLUMNS.insert(5,'Generate')
CONTACT_WIDTHS.insert(5,12)
OPERATIONAL_COLUMNS=['Email status','Sent count','Do not contact','Reason','Last sent','Outreach state at','Outreach version','Email origin']
CONTACT_COLUMNS.extend(OPERATIONAL_COLUMNS)
CONTACT_WIDTHS.extend([35,13,17,65,26,28,24,24])
PATTERN_COLUMNS=['Email pattern','Recorded pattern support count','Pattern review status','Pattern review reasons','Pattern supporting URLs']
CONTACT_COLUMNS.extend(PATTERN_COLUMNS)
CONTACT_WIDTHS.extend([26,20,32,70,65])
ROLE_COLUMNS=['Normalisierte Rollenkategorie','Normalisierte Rolle','Normalisierte Rollen','Priorität',
              'Geschäftsprofil-Relevanz','Profil-Relevanzscore','Ausgewählte Geschäftsprofile','Relevanzbegründung',
              'Erkannte Entscheidungsperson','Relevante Entscheidungsperson','Rollenranking-Version']
LEGACY_ROLE_COLUMNS=['Role category','Normalized role','Normalized roles','Priority','Business-profile relevance',
                     'Profile relevance score','Selected business profiles','Profile relevance reasons',
                     'Identified decision-maker','Relevant decision-maker','Role ranking version']
LEGACY_PERSON_SOURCE_COLUMNS=['Person source URL','Position source URL','Individual email source URL','Person collected at']
CONTACT_COLUMNS.extend(ROLE_COLUMNS)
CONTACT_WIDTHS.extend([29,32,42,12,25,18,48,75,24,26,25])
PUBLIC_EMAIL='publicly_attributed_work_email'
STATUS_LABELS={PUBLIC_EMAIL:'Öffentlich der Person zugeordnet; keine Zustellbarkeitsprüfung',
               'needs_verification':'Zuordnung muss geprüft werden',
               'generic_company_email':'Nur allgemeine Unternehmens-E-Mail vorhanden',
               'not_found':'Keine individuelle berufliche E-Mail gefunden'}


def _text(value):
    """Excel-safe literal text, including malformed external metadata."""
    if value is None or value=='' or value==[] or value=={}:return ''
    if isinstance(value,bool):return 'true' if value else 'false'
    if isinstance(value,(dict,list,tuple)):value=json.dumps(value,ensure_ascii=False,default=str)
    value=re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', str(value))
    return value[:32760]


def _http_url(value):
    if not isinstance(value,str) or len(value)>2079 or any(ord(c)<32 for c in value):return False
    try:
        p=urlsplit(value)
        return p.scheme in ('http','https') and bool(p.hostname) and not p.username and not p.password
    except ValueError:return False


def _email(value):
    return value if isinstance(value,str) and EMAIL.fullmatch(value) and not GENERAL.match(value) and not RESTRICTED.match(value) else None


def _company_contact(data,kind):
    values=[]
    for c in data.get('contacts',[]):
        if not isinstance(c,dict) or c.get('kind')!=kind or c.get('association')!='company':continue
        value=c.get('value')
        valid=bool(isinstance(value,str) and EMAIL.fullmatch(value) and not RESTRICTED.match(value)) if kind=='email' else phone_available(value)
        if valid and value not in values:values.append(value)
    return '; '.join(values)


def _first_source(data,*fields):
    return next((e['url'] for e in data.get('evidence',[]) if e.get('field') in fields and _http_url(e.get('url'))),None)


def _office(data):
    for loc in data.get('locations',[]):
        if loc.get('kind')=='published_office' and (loc.get('postcode') or loc.get('locality')):return loc
    for loc in data.get('locations',[]):
        for address in loc.get('addresses',[]):
            if address.get('postcode') or address.get('locality'):return address
    return {}


def _linkedin(value):
    if not _http_url(value):return None
    host=(urlsplit(value).hostname or '').casefold()
    return value if host=='linkedin.com' or host.endswith('.linkedin.com') else None


def _person_key(person):
    return person.get('person_id') or person.get('id') or unicodedata.normalize('NFKC',str(person.get('name') or '')).casefold().strip()


def _pattern_export(state):
    """Read retained inference provenance; never generate or reclassify facts."""
    details=state.get('pattern_evidence') if state.get('origin')=='generated_pattern' else {}
    details=details if isinstance(details,dict) else {}
    review=state.get('pattern_review') or {}
    review=review if isinstance(review,dict) else {}
    if state.get('origin')=='published':
        # Publication remains preferred. Historical generation events stay in
        # the ledger, rather than being relabelled as current email evidence.
        return [None,None,None,None,None],[]
    status=review.get('status') or details.get('status')
    reasons=review.get('reasons') or []
    support=details.get('supporting_people_count')
    if support is None and review:
        support=review.get('supporting_people_count')
    observations=details.get('evidence') if details else review.get('evidence')
    observations=observations if isinstance(observations,list) else []
    urls=[];proofs=[]
    def source(proof):
        value=proof.get('source_url') or proof.get('url') or proof.get('reference_url')
        return value if _http_url(value) else None
    def collected(proof):
        return proof.get('collected_at') or proof.get('collected') or proof.get('retrieved') or proof.get('checked_at')
    def append(field,value,url=None,date=None,context=None):
        if url and url not in urls:urls.append(url)
        proofs.append({'field':field,'value':value,'url':url,'retrieved':date,'classification':'pattern_support_not_target_email_publication',
                       'method':'Retained naming-pattern inference provenance; no new extraction',
                       'context':context or 'Supporting observation for an unverified naming-pattern analysis; not direct publication, delivery verification or sending permission for the target email.'})
    if details or review:
        append('generated_pattern.review',{'status':status,'pattern':details.get('pattern'),'domain':details.get('domain'),
               'normalizations':details.get('normalizations'),'recorded_supporting_people_count':support,
               'reasons':reasons,'evidence_level':details.get('evidence_level')})
    for example in observations:
        if not isinstance(example,dict):continue
        observed={'observed_person':example.get('name'),'observed_person_id':example.get('person_id'),
                  'observed_email':example.get('email'),'conflicts':example.get('conflicts') or []}
        append('generated_pattern.supporting_example',observed,source(example),collected(example))
        for proof in example.get('evidence') or []:
            if isinstance(proof,dict):
                append('generated_pattern.supporting_example.evidence',{'observed_person':example.get('name'),'published_proof':proof},source(proof),collected(proof))
    for kind in ('target_affiliation_evidence','domain_evidence'):
        for proof in details.get(kind) or []:
            if isinstance(proof,dict):append('generated_pattern.'+kind,proof,source(proof),collected(proof))
    return [details.get('pattern'),support,status,reasons,urls],proofs


def _role_export(person):
    """Read shared canonical normalization; never infer a role during export."""
    relevance=person.get('business_profile_relevance') or {}
    relevance=relevance if isinstance(relevance,dict) else {}
    return [person.get('role_category'),person.get('normalized_role'),person.get('normalized_roles'),person.get('priority'),
            relevance.get('status'),relevance.get('score'),relevance.get('profiles'),relevance.get('reasons'),
            person.get('is_decision_maker'),person.get('is_relevant_decision_maker'),person.get('role_ranking_version')]


def _export_people(data,company_id,outreach_states=None):
    """Keep frozen positions; apply only the existing operational role review."""
    from .decision_makers import decision_makers_for
    from .decision_roles import decorate_person
    from .email_suggestions import effective_role_person
    people=[]
    for person in decision_makers_for(data,company_id):
        state=(outreach_states or {}).get((company_id,_person_key(person))) or {}
        review=state.get('role_check')
        if isinstance(review,dict) and review:
            # The same status rules drive the dashboard and suggestion gate.
            # Re-rank against THIS snapshot's profile context, never a later
            # operational contact title or the latest Company's profile.
            person=decorate_person(effective_role_person(person,review),data)
            person['_operational_role_check']=copy.deepcopy(review)
        people.append(person)
    return people


def _decision_counts(people):
    named=[p for p in people if p.get('is_decision_maker') is True]
    return {'relevant_decision_makers':sum(p.get('is_relevant_decision_maker') is True for p in people),
            **{priority:sum(p.get('priority')==priority for p in named) for priority in ('P1','P2','P3')},
            **{'relevant_'+priority:sum(p.get('priority')==priority and p.get('is_relevant_decision_maker') is True for p in named) for priority in ('P1','P2','P3')}}


def _legacy_person_sources(person,state):
    return [person.get('person_source_url'),person.get('position_source_url'),
            state.get('email_source_url') if state.get('email') and state.get('generate') is False else None,
            person.get('collected')]


def _role_proof(person):
    """Explain derived ranking alongside, rather than as, published job facts."""
    if not person.get('role_ranking_version'):return None
    relevance=person.get('business_profile_relevance') or {}
    relevance=relevance if isinstance(relevance,dict) else {}
    return {'field':'derived.decision_role_ranking',
            'value':{**dict(zip(LEGACY_ROLE_COLUMNS,_role_export(person))),
                     'Configured role matches (derived)':relevance.get('matches')},
            'url':person.get('position_source_url') or person.get('person_source_url'),
            'retrieved':person.get('collected'),
            'method':'Configurable published-role normalization and business-profile ranking; not a new source fact',
            'classification':'derived_role_relevance_not_authority_or_qualification',
            'context':'Exact published job titles remain separate: '+ '; '.join(person.get('titles') or [person.get('title') or ''])+
                      '. Priority and business-profile relevance do not prove authority, ownership, company qualification, mailbox deliverability or sending permission.'}


def _operational_role_proof(person):
    check=person.get('_operational_role_check')
    if not isinstance(check,dict) or not check:return None
    from .email_suggestions import _dated
    value={key:check.get(key) for key in ('status','reference','role_checked_at','recorded_at','method','notes','checked_title','checked_person_id','checked_company_id') if key in check}
    return {'field':'operational.role_status_review','value':value,
            'url':check.get('reference') if _http_url(check.get('reference')) else None,
            'retrieved':check.get('role_checked_at') if _dated(check.get('role_checked_at')) else None,
            'method':'Retained operational human role-status review; no page fetched during export',
            'classification':'operational_role_review_not_new_published_position',
            'context':'This operational current/former/uncertain status can withhold priority and relevance. The exact published snapshot title, source URL and collection date remain unchanged; this is not a new website publication or registry verification.'}


def _german_sheets(sheet,run,results,qualified,included,quality,manifest,outreach_states=None):
    from .decision_roles import decision_rank
    people=[]
    for snap in qualified:
        for person in _export_people(snap['data'],snap['company_id'],outreach_states):people.append((snap,person))
    owners={}
    for snap in included:
        for p in _export_people(snap['data'],snap['company_id'],outreach_states):
            email=_email(p.get('email'))
            if p.get('email_classification')==PUBLIC_EMAIL and email:
                owners.setdefault((snap['company_id'],email.casefold()),set()).add(_person_key(p))
    def usable_email(snap,p):
        value=_email(p.get('email'))
        email_conflict=any(not isinstance(c,dict) or c.get('field')!='phone' for c in p.get('conflicts') or [])
        if p.get('email_classification')!=PUBLIC_EMAIL or not value or not _http_url(p.get('email_source_url')) or email_conflict:return None
        return value if len(owners.get((snap['company_id'],value.casefold()),set()))==1 else None
    def address_state(snap,p):
        published=usable_email(snap,p)
        state={'email':published,'generate':False if published and p.get('collected') else None,
               'email_status':p.get('email_classification') or 'unknown','sent_count':0,'do_not_contact':False,
               'reason':'No sends recorded in CompanyScout; permission unknown','last_sent_at':None,
               'email_source_url':p.get('email_source_url') if published else None,'role_source_url':p.get('position_source_url'),
               'outreach_state_at':manifest.get('outreach_state_at'),'outreach_version':manifest.get('outreach_version'),
               'origin':'published' if published else 'unknown','kind':'individual_business'}
        current=(outreach_states or {}).get((snap['company_id'],_person_key(p)))
        if current:
            state.update(current)
            state['kind']=current.get('kind')
            # A new guess cannot displace an individually evidenced publication.
            if published and not state.get('publication_conflicted') and (state.get('origin')!='published' or (state.get('kind')!='individual_business' and state.get('email')!=published)):
                state.update(email=published,generate=False,email_status=PUBLIC_EMAIL,origin='published',kind='individual_business',email_source_url=p.get('email_source_url'))
                state['email_publication_evidence']=[] # Frozen proofs are emitted from p.evidence below.
        if state.get('origin')=='generated_pattern':state['email_source_url']=None
        value=_email(state.get('email'))
        if state.get('kind')!='individual_business':
            if value:state['reason']=str(state.get('reason') or '')+'; Personal email withheld: stored address kind is '+str(state.get('kind') or 'unknown')
            value=None
        if not value:state.update(email=None,generate=None,email_source_url=None)
        # Operational addresses do not rewrite frozen extraction facts. Known
        # duplicate/unresolved public claims still need individual attribution.
        if current and current.get('origin')=='published' and not published and p.get('email')==value:
            state.update(email=None,generate=None,email_status='needs_verification')
        return state
    people.sort(key=lambda item:(not bool(usable_email(*item)),str(item[0]['data'].get('legal_name') or item[0]['data'].get('trading_name') or '').casefold(),decision_rank(item[1])))
    contact_rows=[];review_rows=[];person_sources=[]
    for index,(snap,p) in enumerate(people,1):
        data=snap['data'];office=_office(data);operational=address_state(snap,p);email=operational.get('email')
        classification=p.get('email_classification') if p.get('email_classification') in STATUS_LABELS else 'not_found'
        duplicate=bool(_email(p.get('email')) and len(owners.get((snap['company_id'],p['email'].casefold()),set()))>1)
        if duplicate:classification='needs_verification'
        elif classification==PUBLIC_EMAIL and not usable_email(snap,p):classification='needs_verification'
        reasons=list(p.get('conflicts') or [])
        if operational.get('publication_conflicted'):
            classification='needs_verification'
            reasons.append({'field':'email','context':'Current retained identity or shared-mailbox evidence requires individual attribution review.'})
        note=STATUS_LABELS[classification]
        if operational.get('origin')=='published' and operational.get('generate') is False and email:
            classification=PUBLIC_EMAIL;note=STATUS_LABELS[PUBLIC_EMAIL]
        elif operational.get('origin')=='generated_pattern' and email:
            classification='generated_unverified'
            note='Generierter Namensmustervorschlag; nicht veröffentlicht, nicht zustellbar bestätigt und keine Versandfreigabe.'
        elif operational.get('origin') in ('user_provided','unknown') and email:
            classification=operational.get('email_status') or 'legacy_provenance_unknown'
            note='Adressherkunft nicht als Veröffentlichung belegt; Generate bleibt leer. Keine Zustellbarkeitsprüfung oder Versandfreigabe.'
        if duplicate:note+='; dieselbe veröffentlichte Adresse ist mehreren Personen zugeordnet'
        titles=p.get('titles') if isinstance(p.get('titles'),list) else [p.get('title')]
        title='; '.join(dict.fromkeys(t for t in titles if isinstance(t,str) and t))
        profile_url=p.get('profile_url') if _http_url(p.get('profile_url')) else None
        person_phone=p.get('phone') if phone_available(p.get('phone')) and _http_url(p.get('phone_source_url')) else None
        # The frozen run stores website-published addresses and identity checks,
        # not independently verified register-address fields. HR cells stay blank.
        row=[str(index),data.get('legal_name') or data.get('trading_name'),p.get('name'),title,email,p.get('salutation'),note,
             person_phone,_company_contact(data,'phone'),data.get('website'),office.get('postcode'),office.get('locality'),
             _first_source(data,'legal_name','identity_match'),p.get('person_source_url'),p.get('position_source_url') or p.get('person_source_url'),operational.get('email_source_url') if email else None,
             p.get('phone_source_url') if person_phone else None,_linkedin(profile_url),_linkedin(data.get('company_profile_url')),
             data.get('employee_count') if any(e.get('field')=='employee_count' for e in data.get('evidence',[])) else None,
             None,None,None,office.get('country'),None,
             classification,data.get('legal_form'),data.get('register_number'),p.get('collected'),
             'Veröffentlichte Quellen; nicht extern verifiziert' if operational.get('generate') is False else 'Musterinferenz; unbestätigt' if operational.get('generate') is True else 'Adressherkunft unbekannt',
             'Quellenzuordnung belegt' if email and operational.get('generate') is False else 'Individuelle Kontaktdaten prüfen',snap['company_id'],_person_key(p),
             p.get('category'),data.get('registered_address'),p.get('context'),reasons,profile_url]
        row.insert(5,operational.get('generate'))
        row.extend([operational.get(key) for key in ('email_status','sent_count','do_not_contact','reason','last_sent_at','outreach_state_at','outreach_version','origin')])
        pattern_values,pattern_proofs=_pattern_export(operational)
        row.extend(pattern_values)
        row.extend(_role_export(p))
        contact_rows.append(row)
        if classification!=PUBLIC_EMAIL or reasons:
            review_rows.append(['Kontakt',snap['company_id'],data.get('legal_name') or data.get('trading_name'),p.get('name'),title,classification,
                                note if not reasons else note+'; '+_text(reasons),p.get('person_source_url'),p.get('collected'),list(dict.fromkeys([*(p.get('email_candidates') or []),*(operational.get('email_candidates') or [])])),None])
        for e in p.get('evidence',[]):
            if isinstance(e,dict):person_sources.append([snap['company_id'],p.get('name'),e.get('field'),e.get('value'),e.get('url'),e.get('retrieved') or e.get('collected'),e.get('classification') or classification,e.get('method'),e.get('context')])
        for e in pattern_proofs:
            person_sources.append([snap['company_id'],p.get('name'),e['field'],e['value'],e['url'],e['retrieved'],e['classification'],e['method'],e['context']])
        role_proof=_role_proof(p)
        if role_proof:
            e=role_proof
            person_sources.append([snap['company_id'],p.get('name'),e['field'],e['value'],e['url'],e['retrieved'],e['classification'],e['method'],e['context']])
        e=_operational_role_proof(p)
        if e:person_sources.append([snap['company_id'],p.get('name'),e['field'],e['value'],e['url'],e['retrieved'],e['classification'],e['method'],e['context']])
        for e in operational.get('email_publication_evidence') or []:
            if isinstance(e,dict) and email and str(e.get('value') or '').casefold()==email.casefold():
                person_sources.append([snap['company_id'],p.get('name'),'operational.email_publication',e.get('value'),e.get('url') or e.get('source_url') or e.get('reference_url'),e.get('retrieved') or e.get('collected_at') or e.get('collected') or e.get('checked_at'),PUBLIC_EMAIL,e.get('method'),'Current operational named-email publication; frozen position evidence remains separate. '+str(e.get('context') or '')])
        later_role_source=operational.get('role_source_url')
        if _http_url(later_role_source) and later_role_source!=p.get('position_source_url'):
            person_sources.append([snap['company_id'],p.get('name'),'operational.role_source_reference',None,later_role_source,None,
                                   'Current operational reference; not frozen role evidence','Retained operational metadata',
                                   'This later reference does not establish or replace the position title in the frozen research result.'])
    sheet('Kontakte',CONTACT_COLUMNS,contact_rows,widths=CONTACT_WIDTHS,freeze_cols=3,contact=True)
    company_cols=['Unternehmens-ID','Firma','Rechtsform','Allgemeine E-Mail','Telefon (Firma)','Webseite','Branche / Profile','Geschäftstätigkeiten','PLZ','Ort',
                  'Veröffentlichte Anschrift (Webseite)','Standorte','Explizite Servicegebiete','Registergericht (Webseitenangabe)','Registerart (Webseitenangabe)',
                  'Registernummer (Webseitenangabe)','Register-Nachweisstatus','Impressum / Quelle','Erfasst am','Qualifikation','Benannte Entscheidungspersonen',
                  'Relevante Entscheidungspersonen','P1-Kontakte','P2-Kontakte','P3-Kontakte']
    company_rows=[]
    for snap in qualified:
        data=snap['data'];office=_office(data);persons=_export_people(data,snap['company_id'],outreach_states)
        company_rows.append([snap['company_id'],data.get('legal_name') or data.get('trading_name'),data.get('legal_form'),_company_contact(data,'email'),_company_contact(data,'phone'),data.get('website'),
                             data.get('profiles'),data.get('services'),office.get('postcode'),office.get('locality'),data.get('registered_address'),data.get('locations'),data.get('service_areas'),
                             data.get('register_court'),data.get('register_type'),data.get('register_number'),data.get('registration_status'),_first_source(data,'legal_name') or (data.get('legal_notice_urls') or [None])[0],
                             data.get('collected'),'qualified',str(len(persons)),
                             *[_decision_counts(persons)[key] for key in ('relevant_decision_makers','P1','P2','P3')]])
        if not persons:review_rows.append(['Kontaktrecherche',snap['company_id'],data.get('legal_name') or data.get('trading_name'),None,None,'not_found',
                                          'Keine benannte Entscheidungsperson gefunden; Unternehmensqualifikation unverändert.',data.get('website'),data.get('collected'),None,None])
    sheet('Unternehmen',company_cols,company_rows,widths=[38,35,16,34,25,37,40,50,11,24,45,55,40,27,19,26,30,42,25,20,24,26,16,16,16],freeze_cols=2)
    for snap in included:
        if snap['outcome']!='needs_review':continue
        d=presented(snap['data'])
        review_rows.append(['Unternehmen',snap['company_id'],d.get('legal_name') or d.get('trading_name'),None,None,assessment(d)['label'],
                            '; '.join(d.get('reasons') or []),d.get('website'),d.get('collected'),None,None])
        for p in _export_people(d,snap['company_id'],outreach_states):
            review_rows.append(['Kontakt / Unternehmen',snap['company_id'],d.get('legal_name') or d.get('trading_name'),p.get('name'),'; '.join(p.get('titles') or [p.get('title') or '']),
                                p.get('email_classification'),'Unternehmen muss geprüft werden; '+ '; '.join(d.get('reasons') or []),p.get('person_source_url'),p.get('collected'),p.get('email_candidates'),usable_email(snap,p)])
            for e in p.get('evidence',[]):
                if isinstance(e,dict):person_sources.append([snap['company_id'],p.get('name'),e.get('field'),e.get('value'),e.get('url'),e.get('retrieved') or e.get('collected'),e.get('classification') or p.get('email_classification'),e.get('method'),e.get('context')])
            for e in _pattern_export(address_state(snap,p))[1]:
                person_sources.append([snap['company_id'],p.get('name'),e['field'],e['value'],e['url'],e['retrieved'],e['classification'],e['method'],e['context']])
            e=_role_proof(p)
            if e:person_sources.append([snap['company_id'],p.get('name'),e['field'],e['value'],e['url'],e['retrieved'],e['classification'],e['method'],e['context']])
            e=_operational_role_proof(p)
            if e:person_sources.append([snap['company_id'],p.get('name'),e['field'],e['value'],e['url'],e['retrieved'],e['classification'],e['method'],e['context']])
    sheet('Prüfung erforderlich',['Art','Unternehmens-ID','Firma','Person','Position','Status','Prüfgrund','Quelle','Erfasst am','Veröffentlichte E-Mail-Kandidaten (nicht zugeordnet)','Individuelle E-Mail (nur öffentlich zugeordnet)'],review_rows,
          widths=[24,38,35,28,35,38,80,45,25,48,40],freeze_cols=3)
    company_sources=[[s['company_id'],None,e.get('field'),e.get('value'),e.get('url'),e.get('retrieved'),e.get('classification') or 'Veröffentlichter Quellenbeleg',e.get('method'),e.get('context')]
                     for s in included for e in s['data'].get('evidence',[])]
    sheet('Quellen',['Unternehmens-ID','Person','Feld','Veröffentlichter Wert','Quell-URL / Referenz','Abgerufen am','Nachweisklassifikation','Methode','Nachweiskontext'],company_sources+person_sources,
          widths=[38,28,28,55,55,25,38,40,85],freeze_cols=2)
    detail_rows=[['Lauf-ID',run.id],['Status',run.status],['Erstellt',run.created.isoformat()],['Abgeschlossen',run.finished.isoformat() if run.finished else None],
                 ['Suchfilter',run.config],['Datensätze / Herkunft',run.dataset],['Laufzähler',run.counters],['Qualifizierte Unternehmen',len(qualified)],
                 ['Benannte Entscheidungspersonen',len(contact_rows)],['Personen mit öffentlich zugeordneter beruflicher E-Mail',sum(bool(r[4]) and r[5] is False for r in contact_rows)],
                 ['Kontaktvollständigkeit',quality],['Entscheidungspersonen nach belegter Rolle',_decision_counts([p for _,p in people])],
                 ['Unternehmen mit relevanten Entscheidungspersonen',len({s['company_id'] for s,p in people if p.get('is_relevant_decision_maker') is True})],
                 ['Rollenpriorisierung','P1/P2/P3 und Profilrelevanz ordnen belegte veröffentlichte Rollen. Sie beweisen weder Autorität noch Unternehmensqualifikation, Zustellbarkeit oder Versanderlaubnis.'],
                 ['Prüfstatus-Abdeckung',assessment_metrics(results)],['Warnungen',run.warnings],['Exportmanifest',manifest],
                 ['Kontaktklassen',STATUS_LABELS],['Verifikation','Grün bedeutet öffentlich zugeordnet, nicht SMTP-geprüft, nicht zustellbar bestätigt und nicht von einem externen Dienst verifiziert.'],
                 ['Generate','true = Namensmustervorschlag; false = der Person öffentlich zugeordnet; leer = keine Adresse oder Herkunft unbekannt. Kein Wert bestätigt Zustellbarkeit oder Versanderlaubnis.'],
                 ['Musterbelege','Email pattern, recorded support count and pattern review reasons refer to retained inference. Supporting named examples, publication URLs and original dates appear in Quellen / Sources as generated_pattern.*; they never establish direct publication of the target suggestion.'],
                 ['Aktueller Versandstatus',{'outreach_state_at':manifest.get('outreach_state_at'),'outreach_version':manifest.get('outreach_version'),'note':'Heruntergeladene Dateien sind eingefrorene Momentaufnahmen. Vor jedem Versand werden aktuelle Sperren, Zähler und Berechtigungen geprüft.'}],
                 ['Nutzung','Öffentlich auffindbar bedeutet keine Einwilligung in Werbenachrichten und keine Versandfreigabe.'],
                 ['Handelsregister','HR-Adressspalten bleiben leer: eigenständige Register-Adressbelege sind nicht Teil der eingefrorenen Laufdaten. Webseitenanschriften sind separat bezeichnet.'],
                 ['Grenzen','Unbekannte Felder bleiben leer. Erlaubte Namensmustervorschläge sind ausdrücklich als Generate=true markiert; keine abgeleiteten Anreden oder Eigentumsverhältnisse. Quellen-/Kontaktverfügbarkeit ist keine unabhängige Richtigkeits- oder Zustellbarkeitsprüfung.']]
    sheet('Laufdetails',['Einstellung / Kennzahl','Wert'],detail_rows,widths=[55,115],freeze_cols=1)
    person_rows=[[snap['company_id'],p.get('name'),'person','; '.join(p.get('titles') or [p.get('title') or '']),address_state(snap,p).get('email'),address_state(snap,p).get('generate'),
             p.get('phone') if phone_available(p.get('phone')) and _http_url(p.get('phone_source_url')) else None,
             *[address_state(snap,p).get(key) for key in ('email_status','sent_count','do_not_contact','reason','last_sent_at','outreach_state_at','outreach_version','origin')],
             *_pattern_export(address_state(snap,p))[0],*_role_export(p),*_legacy_person_sources(p,address_state(snap,p))]
            for snap in included for p in _export_people(snap['data'],snap['company_id'],outreach_states)]
    return person_rows,[row for row in person_sources if str(row[2]).startswith(('generated_pattern.','derived.decision_role_')) or row[2] in ('operational.role_source_reference','operational.email_publication','operational.role_status_review')]


def workbook(path, run, results, manifest, candidates=None,outreach_states=None):
    with xlsxwriter.Workbook(str(path), {'strings_to_formulas':False,'strings_to_urls':False}) as book:
        book.set_properties({'title':'CompanyScout – Kontakte und Unternehmensrecherche','author':'CompanyScout','comments':'Öffentliche Quellen; keine Zustellbarkeitsprüfung oder Versandfreigabe.'})
        header=book.add_format({'bold':True,'bg_color':'#17365D','font_color':'white','font_name':'Calibri','font_size':11,'text_wrap':True,'valign':'vcenter','border':0})
        formats={}
        def cell_format(bg,link=False):
            key=(bg,link)
            if key not in formats:
                props={'font_name':'Calibri','font_size':11,'text_wrap':True,'valign':'top','bg_color':bg,'num_format':'@','bottom':1,'bottom_color':'#E4E9EF'}
                if link:props.update(font_color='#1F4E79',underline=1)
                formats[key]=book.add_format(props)
            return formats[key]
        def sheet(name, cols, rows, widths=None,freeze_cols=1,contact=False):
            ws=book.add_worksheet(name)
            for i,c in enumerate(cols): ws.write_string(0,i,c,header)
            for row_idx,row in enumerate(rows,1):
                stripe='#FFFFFF' if row_idx%2 else '#F2F5F9'
                for col_idx,value in enumerate(row):
                    bg=stripe
                    if contact and col_idx in (4,5,CONTACT_COLUMNS.index('E-Mail verification classification'),CONTACT_COLUMNS.index('Kontakt-Prüfstatus')):
                        bg='#E2F0D9' if row[CONTACT_COLUMNS.index('E-Mail verification classification')]==PUBLIC_EMAIL and row[4] and row[5] is False else '#FFF2CC'
                    text=_text(value);fmt=cell_format(bg)
                    # Every non-URL value is a literal string, including leading
                    # = + - @, zero-prefixed postcodes, phone numbers and IDs.
                    if _http_url(text):ws.write_url(row_idx,col_idx,text,cell_format(bg,True),string=text)
                    elif text:ws.write_string(row_idx,col_idx,text,fmt)
                    else:ws.write_blank(row_idx,col_idx,None,fmt)
            ws.freeze_panes(1,freeze_cols)
            ws.autofilter(0,0,max(1,len(rows)),len(cols)-1)
            ws.set_column(0,len(cols)-1,28)
            if widths:
                for i,width in enumerate(widths):ws.set_column(i,i,width)
            ws.set_row(0,36)
            ws.hide_gridlines(2)
            ws.set_landscape();ws.fit_to_pages(1,0);ws.repeat_rows(0)
            return ws
        cols=['Company ID','Trading name','Legal name','Website','Legal form','Registered address','Office locations','Business profiles','Services / specialities','Explicit service areas','Owner / shareholder entities','Management (actual titles)','CEO (explicit title only)','Company email','Company phone','Owner email (explicit)','CEO email (explicit)','Other management contacts','Register court','Register type','Register number','Registration evidence status','Collected at','Ranking reasons','Managing directors (explicit title)','Director email (published)','Impressum URLs','Qualification status','Assessment coverage',
              'Relevant decision-makers','P1 contacts','P2 contacts','P3 contacts']
        def company_row(s):
            d=s['data']; roles=d.get('roles',[])
            from .email_suggestions import _affiliation,MANAGER_CATEGORIES,_dated
            from .decision_makers import category_for
            from .decision_roles import explicit_owner_title,normalized_role_claims
            owners=[];managers=[];directors=[];ceos=[]
            canonical_people=_export_people(d,s['company_id'],outreach_states)
            for person in canonical_people:
                proofs,problem=_affiliation(person,s['company_id'],role_only=True)
                if problem:continue
                values=[p.get('value',{}).get('title') if p.get('field')=='roles' else p.get('title') for p in proofs]
                titles=list(dict.fromkeys(t for t in values if isinstance(t,str) and t))
                def retain(target,predicate):
                    actual=[t for t in titles if isinstance(t,str) and predicate(t)]
                    if actual:target.append({'name':person['name'],'entity_type':'person','title':'; '.join(actual)})
                def own_role(title,role):
                    return any(claim['normalized_role']==role for claim in normalized_role_claims(title))
                retain(managers,lambda t:category_for(t) in MANAGER_CATEGORIES)
                retain(directors,lambda t:own_role(t,'managing_director') and bool(re.search(r'\b(?:Geschäftsführ\w*|Managing Directors?)\b',t,re.I)))
                retain(ceos,lambda t:own_role(t,'chief_executive') and bool(re.search(r'\b(?:CEO|Chief Executive Officer)\b',t,re.I)))
                retain(owners,explicit_owner_title)
            owners += [r for r in roles if isinstance(r,dict) and r.get('entity_type')=='organisation' and explicit_owner_title(str(r.get('title') or '')) and any(
                isinstance(e,dict) and e.get('field')=='roles' and isinstance(e.get('value'),dict) and e['value'].get('name')==r.get('name') and
                e['value'].get('title')==r.get('title') and _http_url(e.get('url')) and _dated(e.get('retrieved')) for e in d.get('evidence') or [])]
            summary=lambda items:[{k:r.get(k) for k in ('name','entity_type','title')} for r in items]
            return [s['company_id'],d.get('trading_name'),d.get('legal_name'),d.get('website'),d.get('legal_form'),d.get('registered_address'),d.get('locations'),d.get('profiles'),d.get('services'),d.get('service_areas'),summary(owners),summary(managers),summary(ceos),
                    _company_contact(d,'email'),_company_contact(d,'phone'),
                    None,None,None,d.get('register_court'),d.get('register_type'),d.get('register_number'),d.get('registration_status'),d.get('collected'),d.get('ranking_reasons'),summary(directors),
                    None,d.get('legal_notice_urls'),s['outcome'],assessment(d)['label'],
                    *[_decision_counts(canonical_people)[key] for key in ('relevant_decision_makers','P1','P2','P3')]]
        qualified=[s for s in results if s['outcome']=='qualified']
        included=qualified+[s for s in results if s['outcome']=='needs_review'] if run.config.get('include_review') else qualified
        quality=quality_metrics(results)
        person_rows,pattern_sources=_german_sheets(sheet,run,results,qualified,included,quality,manifest,outreach_states)
        contact_key=lambda kind,value:phone_key(value) if kind=='phone' else value.casefold()
        personal_values={(r[0],kind,contact_key(kind,r[col])) for r in person_rows for kind,col in [('email',4),('phone',6)] if r[col]}
        def anonymous_contact(s,c):
            if c.get('association')=='published_person_contact':return False
            if c.get('association')=='company':return True
            value=c.get('value');kind=c.get('kind')
            return not (isinstance(value,str) and kind in ('email','phone') and (s['company_id'],kind,contact_key(kind,value)) in personal_values)
        sheet('Companies',cols,[company_row(s) for s in qualified])
        sheet('Quality metrics',['Metric','Companies with field','Qualified companies','Present percent','Missing percent','Definition'],
              [[k,v,quality['qualified'] if k!='total_decision_makers' else None,quality.get('percentages',{}).get(k),quality.get('missing_percentages',{}).get(k),
                'Named people total, not a company percentage. '+quality['note'] if k=='total_decision_makers' else quality['note']] for k,v in quality['counts'].items()])
        sheet('Contacts',['Company ID','Entity / name','Entity type','Actual role / association','Email','Generate','Phone',*OPERATIONAL_COLUMNS,*PATTERN_COLUMNS,*LEGACY_ROLE_COLUMNS,*LEGACY_PERSON_SOURCE_COLUMNS],person_rows+[
            [s['company_id'],r.get('name'),'organisation',r.get('title'),None,None,None,*([None]*(len(OPERATIONAL_COLUMNS)+len(PATTERN_COLUMNS)+len(LEGACY_ROLE_COLUMNS)+len(LEGACY_PERSON_SOURCE_COLUMNS)))] for s in included for r in s['data'].get('roles',[]) if isinstance(r,dict) and r.get('entity_type')=='organisation']+[
            [s['company_id'],None,'company' if c.get('association')=='company' else 'unknown',c.get('association'),c.get('value') if c.get('kind')=='email' else None,None,c.get('value') if c.get('kind')=='phone' else None,*([None]*(len(OPERATIONAL_COLUMNS)+len(PATTERN_COLUMNS)+len(LEGACY_ROLE_COLUMNS)+len(LEGACY_PERSON_SOURCE_COLUMNS)))]
            for s in included for c in s['data'].get('contacts',[]) if isinstance(c,dict) and anonymous_contact(s,c)])
        sheet('Sources',['Company ID','Field','Value','Source URL / reference','Retrieved at','Extraction method','Supporting context'],[
            [s['company_id'],e['field'],e.get('value'),e['url'],e['retrieved'],e['method'],e['context']] for s in included for e in s['data'].get('evidence',[])]+[
            [row[0],row[2],{'target_person':row[1],'retained_pattern_value' if str(row[2]).startswith('generated_pattern.') else 'derived_role_ranking' if str(row[2]).startswith('derived.decision_role_') else 'operational_reference':row[3],'provenance_classification':row[6]},row[4],row[5],row[7],row[8]]
            for row in pattern_sources])
        qualified_people=[(s,p) for s in qualified for p in _export_people(s['data'],s['company_id'],outreach_states)]
        sheet('Run details',['Setting','Value'],[['Run ID',run.id],['Status',run.status],['Created',run.created.isoformat()],['Finished',run.finished.isoformat() if run.finished else None],['Configuration',run.config],['Pinned datasets',run.dataset],['Counters',run.counters],['Assessment coverage',assessment_metrics(results)],
              ['Decision-maker role counts',_decision_counts([p for _,p in qualified_people])],
              ['Companies with relevant decision-makers',len({s['company_id'] for s,p in qualified_people if p.get('is_relevant_decision_maker') is True})],
              ['Role ranking','Canonical source-bound P1/P2/P3 and configured profile relevance rank contacts; they do not establish authority, ownership, qualification, deliverability or sending permission.'],
              ['Warnings',run.warnings],['Manifest',manifest],['Coverage','Overture candidate coverage is incomplete. A location/operating status and company Impressum are not official registry verification. Collection does not imply marketing consent.']])
        notices=[['Overture','https://docs.overturemaps.org/attribution/','Preserve per-provider notices; source-specific licences are in each record.'],['BKG VG250','https://www.govdata.de/dl-de/by-2-0','© BKG '+str(now().year)+' dl-de/by-2-0; 1:250,000 generalisation; transformed to WGS84; https://sgx.geodatenzentrum.de/web_public/gdz/datenquellen/datenquellen_vg_nuts.pdf']]
        if run.config.get('source') in ('osm','both'):
            notices.append(['OpenStreetMap / Geofabrik','https://opendatacommons.org/licenses/odbl/1-0/','© OpenStreetMap contributors. ODbL 1.0. https://www.openstreetmap.org/copyright . Preserve attribution and licence notices. Public use/distribution of a derivative database triggers ODbL share-alike and machine-readable access obligations (sections 4.4–4.6). OSM-derived discovery records are supplied separately in the Discovery candidates sheet; company-site evidence retains its own provenance.'])
        notices += [[s['company_id'],src.get('license'),src] for s in included for src in s['data'].get('sources',[])]
        sheet('Licences and notices',['Dataset / provider','Licence / notice','Attribution / source record'],notices)
        if candidates is not None:
            sheet('Discovery candidates',['Candidate ID','Processing state','Decision','Name','Websites','Source record ID','Discovery source','Coordinates','Address','Original discovery tags / taxonomy','Source notices','Website attempted (original collection)','Crawl skip reason','Crawl errors','Evidence replay of','Saved queue order','Discovery priority (not qualification)'],[
                [c.source_id,c.status,c.data.get('processing_decision'),r.get('name'),r.get('websites'),r['source_id'],r.get('source_adapter'),r.get('coordinates'),r.get('addresses'),r.get('osm_tags') or r.get('taxonomy'),r.get('sources'),
                 (c.data.get('crawl_decision') or {}).get('attempted'),(c.data.get('crawl_decision') or {}).get('skip_reason'),(c.data.get('crawl_decision') or {}).get('errors'),run.config.get('evidence_replay_of'),c.data.get('queue_order'),c.data.get('priority')]
                for c in candidates for r in c.data.get('discovery_records') or [c.data]])
        if run.config.get('include_review'):
            sheet('Needs review',cols+['Review categories','Reasons'],[company_row(s)+[assessment(s['data'])['categories'],presented(s['data']).get('reasons')] for s in results if s['outcome']=='needs_review'])


def generate_export(run_id):
    with DB() as db:
        privacy_lock(db)
        from .outreach import export_revision
        outreach_revision=export_revision(db)
        run=db.get(Run,run_id)
        if run.status not in ('completed','completed_with_warnings','cancelled','failed','interrupted'):
            raise ValueError('Export is available after the run stops.')
        existing=db.scalar(select(Export).where(Export.run_id==run_id,Export.valid==True).order_by(Export.version.desc()))
        if existing and existing.manifest.get('export_version')==EXPORT_VERSION and existing.manifest.get('outreach_revision')==outreach_revision and (settings.data_dir/'exports'/f'{existing.id}.xlsx').exists(): return existing.id
        snaps=db.scalars(select(Snapshot).join(Company).where(Snapshot.run_id==run_id,Company.suppressed==False).order_by(Snapshot.rank.desc(),Snapshot.company_id)).all()
        rows=[{'company_id':s.company_id,'outcome':s.outcome,'data':s.data} for s in snaps]
        version=(db.scalar(select(func.max(Export.version)).where(Export.run_id==run_id)) or 0)+1
        export=Export(id=uid(),run_id=run_id,version=version,manifest={'version':version,'export_version':EXPORT_VERSION,'created':now().isoformat(),'snapshot_count':len(rows),'annotations':'Frozen run data only. Current manual checks are displayed separately in the application.'})
        from .outreach import export_address_state,VERSION as OUTREACH_VERSION
        from .decision_makers import decision_makers_for
        from .decision_roles import ROLE_RANKING_VERSION
        from .email_dashboard import load_dashboard
        export_people=[(s,p) for s in rows for p in decision_makers_for(s['data'],s['company_id'])]
        dashboard_rows={row['id']:row for row in load_dashboard(db)[0]} if export_people else {}
        outreach_states={(s['company_id'],_person_key(p)):export_address_state(db,s['company_id'],p,p.get('email'),dashboard_rows=dashboard_rows)
                         for s,p in export_people}
        export.manifest={**export.manifest,'outreach_state_at':now().isoformat(),'outreach_version':OUTREACH_VERSION,'outreach_revision':outreach_revision,
                         'role_ranking_version':ROLE_RANKING_VERSION,
                         'annotations':'Frozen research facts with current operational address/history state captured at outreach_state_at. Older downloaded files do not represent live suppression or permission.'}
        folder=settings.data_dir/'exports'; folder.mkdir(parents=True,exist_ok=True)
        temp=folder/f'{export.id}.tmp'; final=folder/f'{export.id}.xlsx'
        try:
            candidates=db.scalars(select(Candidate).where(Candidate.run_id==run_id,Candidate.status!='suppressed').order_by(Candidate.source_id)).all()
            from .candidates import saved_order
            candidates.sort(key=lambda c:saved_order(c.data))
            workbook(temp,run,rows,export.manifest,candidates,outreach_states)
            os.replace(temp,final)
            db.add(export); db.commit()
        except BaseException:
            temp.unlink(missing_ok=True); final.unlink(missing_ok=True); raise
        return export.id
