"""Availability measures from stored evidence; never guesses or ranking scores."""
import re
from urllib.parse import unquote

MANAGEMENT=re.compile(r'\b(?:Geschäftsführ\w*|Managing Directors?|Managing Partners?|CEO|CFO|CTO|COO|CIO|CMO|CSO|Chief (?:Executive|Financial|Technology|Technical|Operating|Information|Marketing|Strategy|Sales|Security) Officer|Vorstand\w*|Board Member|Geschäftsleitung|Head of|Department Head|Division Director|Bereichsleiter\w*|Abteilungsleiter\w*|Leiter\w*|Direktor\w*|Vertreten durch|Vertretungsberechtigt\w*|Represented by)\b',re.I)
DIRECTOR=re.compile(r'\b(?:Geschäftsführ\w*|Managing Directors?|CEO|Chief Executive Officer)\b',re.I)
OWNER=re.compile(r'\b(?:Owner|Inhaber(?:in)?|Gesellschafter(?:in)?|Shareholders?)\b',re.I)
PERSON_LABEL=re.compile(r'^(?:Rechtliche Angaben|Legal (?:information|details|notice)|Contact (?:details|information)|Registereintrag|Gesetzliche Vertretung|Weitere Informationen|Umsatzsteuer ID|ER GESCHÄFTSFÜHRER)$',re.I)
GENERAL=re.compile(r'^(?:info|kontakt|contact|office|hello|hallo|email|mail|zentrale|service|support|enquiries|inquiries|sales|vertrieb|anfrage|anfragen|team|marketing|management|geschaeftsfuehrung|geschäftsführung|vorstand|ceo|cfo|cto|coo|cio|cmo|cso|ciso|finance|buchhaltung|accounting|admin|sekretariat|assistenz|poststelle|post|presse|press|projects?|projekt(?:e|anfragen?)?)(?:[._-][a-z]{2,4})?@',re.I)
RESTRICTED=re.compile(r'^(?:jobs?|career|karriere|bewerbung(?:en)?|recruit\w*|security|datenschutz|privacy|compliance|dpo|abuse|noreply|no-reply|academy)@',re.I)
EMAIL=re.compile(r'[^\s@]+@[^\s@]+\.[^\s@]+')


def phone_key(value):
    value=unquote(value)
    text=re.sub(r'\(0\)','',value.strip()) if value.strip().startswith(('+','00')) else value
    digits=re.sub(r'\D','',text)
    if digits.startswith('00'):return '+'+digits[2:]
    if text.strip().startswith('+'):return '+'+digits
    if digits.startswith('0'):return '+49'+digits[1:]
    return digits


def phone_available(value):
    return isinstance(value,str) and not any(ord(c)<32 for c in value) and bool(re.fullmatch(r'\+?[\d ()/.\-‐‑‒–—]{7,60}',value)) and 7<=len(re.sub(r'\D','',value))<=15


def flags(data):
    roles=[r for r in data.get('roles') or [] if isinstance(r,dict)];contacts=[c for c in data.get('contacts') or [] if isinstance(c,dict)]
    from .decision_makers import valid_email
    email=lambda value:bool(valid_email(value) and not RESTRICTED.match(value))
    general=any(c.get('kind')=='email' and c.get('association')=='company' and email(c.get('value')) for c in contacts)
    phone=any(c.get('kind')=='phone' and c.get('association')=='company' and phone_available(c.get('value')) for c in contacts)
    from .decision_makers import decision_makers_for,other_senior_management
    from .email_suggestions import _affiliation,MANAGER_CATEGORIES,_url,_dated
    named=decision_makers_for(data)
    from .decision_makers import category_for
    from .decision_roles import explicit_owner_title
    proved={}
    for person in named:
        source_roles,problem=_affiliation(person,person.get('company_id'),role_only=True)
        if problem:continue
        titles=[proof.get('value',{}).get('title') if proof.get('field')=='roles' else proof.get('title') for proof in source_roles]
        proved[person.get('person_id')]=[title for title in titles if isinstance(title,str) and title]
    managers=[p for p in named if any(category_for(t) in MANAGER_CATEGORIES for t in proved.get(p.get('person_id'),[]))]
    directors=[p for p in managers if any(DIRECTOR.search(t) for t in proved.get(p.get('person_id'),[]))]
    owners=[p for p in named if any(explicit_owner_title(t) for t in proved.get(p.get('person_id'),[]))]
    # Organisation ownership is not a person/management inference. Preserve
    # separately published legal-owner claims only with their actual source.
    organisation_owners=[r for r in roles if r.get('entity_type')=='organisation' and explicit_owner_title(str(r.get('title') or '')) and any(
        isinstance(e,dict) and e.get('field')=='roles' and isinstance(e.get('value'),dict) and e['value'].get('name')==r.get('name') and
        e['value'].get('title')==r.get('title') and _url(e.get('url')) and _dated(e.get('retrieved')) for e in data.get('evidence') or [])]
    attributed=[p for p in named if p['email_classification']=='publicly_attributed_work_email' and p.get('email')]
    personal=bool(attributed)
    proofs=[e for e in data.get('evidence') or [] if isinstance(e,dict)]
    possible=any(c.get('kind')=='email' and email(c.get('value')) and c.get('association') not in ('company','restricted_business_contact','conflicting_link_target') and any(str(e.get('url') or '').startswith(('http://','https://')) and c.get('value') in str(e.get('value','')) for e in proofs) for c in contacts)
    possible=possible or any(p.get('email_candidates') and any(isinstance(e,dict) and str(e.get('url') or '').startswith(('http://','https://')) and any(isinstance(value,str) and value in str(e.get('value','')) for value in p.get('email_candidates') or []) for e in p.get('evidence') or []) for p in named)
    service=bool(data.get('profiles')) and any(e.get('field')=='profiles' and str(e.get('url') or '').startswith(('https://','http://')) and 'discovery' not in str(e.get('method') or '').lower() for e in proofs)
    return {'general_email':general,'telephone':phone,'management_names':bool(managers),
            'management_email':any(p in managers for p in attributed),
            'director_names':bool(directors),'director_email':any(p in directors for p in attributed),
            'person_business_email':personal,'explicit_owners':bool(owners or organisation_owners),
            'owner_business_email':any(p in owners for p in attributed),
            'verified_service_categories':service,'usable_contact':general or phone or personal or any(p.get('phone') for p in named),
            'legal_name':bool(data.get('legal_name')),'legal_form':bool(data.get('legal_form')),
            'legal_notice':bool(data.get('legal_notice_urls')),'registered_address':bool(data.get('registered_address')),
            'geographic_evidence':bool(data.get('geographic_match')),'service_areas':bool(data.get('service_areas')),
            'decision_maker_companies':bool(named),'attributed_email_companies':personal,'generic_only_companies':general and not personal and not possible,
            'no_email_companies':not general and not personal and not possible,'senior_management_companies':any(other_senior_management({**p,'titles':proved.get(p.get('person_id'),[])}) for p in managers)}


def quality_metrics(rows):
    qualified=[r['data'] for r in rows if r['outcome']=='qualified']
    count=len(qualified);items=[flags(d) for d in qualified]
    names=list(flags({}))
    counts={key:sum(item[key] for item in items) for key in names}
    from .decision_makers import decision_makers_for
    total=sum(len(decision_makers_for(d)) for d in qualified)
    return {'denominator':'qualified company snapshots only','qualified':count,'counts':{**counts,'total_decision_makers':total},
            'percentages':{**{k:round(100*v/count,1) if count else None for k,v in counts.items()},'total_decision_makers':None},
            'missing_percentages':{**{k:round(100*(count-v)/count,1) if count else None for k,v in counts.items()},'total_decision_makers':None},
            'note':'Availability is not independent accuracy or deliverability verification. Management does not imply ownership. Service verification means company-site evidence, not registry certification.'}
