"""Published role normalization and profile relevance, never authority inference.

Weights rank proved contacts. They do not qualify companies, establish consent,
verify mailboxes or resolve legal identity. Profile overrides are stored in the
existing profile JSON; absent overrides use the versioned taxonomy mappings.
"""
import copy
import re
import unicodedata

ROLE_RANKING_VERSION='2026-11-20.2'


def folded(value):
    text=''.join(c for c in unicodedata.normalize('NFKD',str(value or '').casefold()) if not unicodedata.combining(c))
    text=text.replace('geschaefts','geschafts').replace('fuehr','fuhr')
    return re.sub(r'\s+',' ',re.sub('[‐‑‒–—]','-',text)).strip()


# These are actual position forms, not unbounded substring guesses. Exact
# original titles remain on the canonical person; these IDs are only labels.
_SPECS=[
 ('chief_executive','P1',r'\b(?:ceo|chief executive officer)\b'),
 ('chief_technology','P1',r'\b(?:cto|chief (?:technology|technical) officer)\b'),
 ('chief_information','P1',r'\b(?:cio|chief information officer)\b'),
 ('chief_information_security','P1',r'\b(?:ciso|chief information security officer|chief security officer)\b'),
 ('chief_finance','P1',r'\b(?:cfo|chief financial officer)\b'),
 ('chief_operations','P1',r'\b(?:coo|chief operating officer)\b'),
 ('chief_marketing','P1',r'\b(?:cmo|chief marketing officer)\b'),
 ('chief_strategy_sales','P1',r'\b(?:cso|chief (?:strategy|sales) officer)\b'),
 ('managing_director','P1',r'\b(?:geschaftsfuhr\w*|managing directors?|gf)\b'),
 ('executive_management','P1',r'\bgeschaftsleitung\b'),
 ('managing_partner','P1',r'\bmanaging partners?\b'),
 ('executive_board','P1',r'(?<!aufsichts)\b(?:vorstand\w*|executive board members?|members? of (?:the )?executive board|board members?)\b'),
 ('explicit_owner','P1',r'(?<!product )\b(?:inhaber(?:in)?|owner)\b'),
 ('head_of_sales','P2',r'\b(?:head(?:s)? of (?:global )?sales|sales (?:director|head)|director of sales|(?:vp|vice president)(?: of)? sales|vertriebs[ -]?(?:leiter(?:in)?|leitung)|leiter(?:in)?(?: des)? vertriebs?|direktor(?:in)? vertrieb)\b'),
 ('head_of_marketing','P2',r'\b(?:head(?:s)? of (?:global )?marketing|marketing (?:director|head)|director of marketing|(?:vp|vice president)(?: of)? marketing|marketing[ -]?(?:leiter(?:in)?|leitung)|leiter(?:in)? marketing|direktor(?:in)? marketing)\b'),
 ('head_of_it','P2',r'\b(?:head(?:s)? of (?:it|information technology)|director of (?:it|information technology)|(?:it|edv)[ -]?(?:leiter(?:in)?|leitung|director)|leiter(?:in)?(?: der)? (?:it|edv|informationstechnologie)|(?:information technology|it) director)\b'),
 ('head_of_operations','P2',r'\b(?:head(?:s)? of operations|operations director|director of operations|betriebs[ -]?(?:leiter(?:in)?|leitung)|leiter(?:in)?(?: des)? betriebs?)\b'),
 ('head_of_engineering','P2',r'\b(?:head(?:s)? of engineering|engineering director|director of engineering|technical director|technische[rsn]? (?:leiter(?:in)?|direktor(?:in)?)|technische leitung|entwicklungs[ -]?(?:leiter(?:in)?|leitung)|leiter(?:in)?(?: der)? entwicklung)\b'),
 ('head_of_production','P2',r'\b(?:head(?:s)? of production|production director|director of production|produktions[ -]?(?:leiter(?:in)?|leitung)|leiter(?:in)?(?: der)? produktion)\b'),
 ('head_of_digital_transformation','P2',r'\b(?:head(?:s)? of (?:digital transformation|digitali[sz]ation)|(?:digital transformation|digitali[sz]ation) director|leiter(?:in)? (?:digitalisierung|digitale transformation)|leitung digitalisierung)\b'),
 ('head_of_consulting','P2',r'\b(?:head(?:s)? of consulting|consulting director|director of consulting|leiter(?:in)?(?: der)? (?:consulting|beratung)|leitung (?:consulting|beratung))\b'),
 ('business_development_director','P2',r'\b(?:business development director|director(?: of)? business development|head(?:s)? of business development|leiter(?:in)? (?:business development|geschaftsentwicklung))\b'),
 ('head_of_finance','P2',r'\b(?:head(?:s)? of finance|finance director|finanz(?:leiter(?:in)?|leitung)|leiter(?:in)? finanzen)\b'),
 ('head_of_hr','P2',r'\b(?:head(?:s)? of (?:hr|human resources)|hr director|personal(?:leiter(?:in)?|leitung))\b'),
 ('head_of_creative_design','P2',r'\b(?:head(?:s)? of (?:design|creative)|creative director|design director|leiter(?:in)? (?:design|kreation)|kreativleitung)\b'),
 ('head_of_customer_support','P2',r'\b(?:head(?:s)? of (?:customer )?support|leiter(?:in)? (?:kundenservice|support)|supportleitung)\b'),
 ('department_director','P2',r'\b(?:department (?:director|head)|division director|head(?:s)? of [\w -]+|bereichsleiter(?:in)?|abteilungsleiter(?:in)?|direktor(?:in)?)\b'),
 ('business_development_manager','P3',r'\b(?:business[ -]development[ -]manager|bd manager|bdm|manager(?:in)? (?:business development|geschaftsentwicklung))\b'),
 ('digital_transformation_manager','P3',r'\b(?:digital[ -]transformation[ -]manager|digitali[sz]ation manager|digitalisierungsmanager(?:in)?)\b'),
 ('marketing_manager','P3',r'\b(?:(?:online[ -]|digital[ -])?marketing[ -]manager(?:in)?)\b'),
 ('it_manager','P3',r'\b(?:(?:it|edv)[ -]manager(?:in)?|information technology manager)\b'),
 ('sales_manager','P3',r'\b(?:sales[ -]manager|vertriebsmanager(?:in)?|verkaufsmanager(?:in)?)\b'),
 ('engineering_manager','P3',r'\b(?:engineering[ -]manager|entwicklungsmanager(?:in)?)\b'),
 ('project_manager','P3',r'\b(?:project[ -]manager|projektmanager(?:in)?|projektleiter(?:in)?|project lead)\b'),
 ('account_manager','P3',r'\b(?:(?:key )?account[ -]manager|kundenmanager(?:in)?)\b'),
 ('sales_specialist','P3',r'^(?:(?:beratung\s*(?:und|&)\s*)?(?:vertrieb|sales)(?:\s*(?:und|&)\s*beratung)?|vertriebsberater(?:in)?|sales (?:consultant|specialist))$'),
 ('marketing_specialist','P3',r'^(?:(?:online[ -]|digital[ -])?marketing(?: (?:specialist|spezialist(?:in)?|berater(?:in)?))?)$'),
 ('technical_consultant','P3',r'\b(?:it[ -](?:consultant|berater(?:in)?)|technical consultant|technische[rsn]? berater(?:in)?|software architect|softwarearchitekt(?:in)?)\b'),
 ('it_support_specialist','P3',r'^(?:(?:it|software|technisch(?:e[rsn]?)?)[ -]?support|anwendersupport|support|helpdesk|it[ -]service(?:s)?)$'),
 ('consulting_specialist','P3',r'^(?:consulting|beratung|berater(?:in)?|consultant)(?:\s*[/&-]\s*(?:entwicklung|development))?$'),
 ('software_development_specialist','P3',r'^(?:(?:software|web)[ -]?(?:development|developer|entwickl\w*)|entwicklung|development)(?:\s*(?:&|/|und)\s*(?:operations|consulting|beratung))?$'),
 ('engineering_specialist','P3',r'^(?:(?:software|technical|systems?|electrical|mechanical)[ -])?(?:engineer|ingenieur(?:in)?)$'),
 ('creative_design_specialist','P3',r'^(?:art[ -]?(?:direction|director|direktion)|(?:final[ -]?)?artwork|konzeption|concept(?:ion)?|(?:graphic|grafik|web|creative|communication)[ -]?(?:design|designer(?:in)?))$'),
 ('project_specialist','P3',r'^(?:projektmanagement|project management)$'),
 ('business_development_specialist','P3',r'^business[ -]development$'),
 ('training_specialist','P3',r'^(?:(?:it|software)[ -]?(?:training|trainer|schulung(?:en)?)|schulung(?:en)?|seminare)$'),
 ('product_owner','P3',r'\bproduct owner\b'),
]
ROLE_SPECS={key:{'priority':priority,'pattern':re.compile(pattern,re.I)} for key,priority,pattern in _SPECS}
ROLE_IDS=frozenset(ROLE_SPECS)
ROLE_CATEGORIES={'P1':'executive_leadership','P2':'department_leadership','P3':'relevant_manager'}

# Fallbacks are explicit mappings from existing supported profile families.
# Company/discovery classification does not read these weights.
PROFILE_ROLE_WEIGHTS={
 'marketing':{'chief_marketing':100,'head_of_marketing':100,'head_of_sales':90,'business_development_director':88,'marketing_manager':85,'business_development_manager':78,'managing_director':75,'managing_partner':70,'sales_manager':75,'marketing_specialist':70,'sales_specialist':65,'account_manager':65,'project_manager':60,'department_director':55},
 'it':{'chief_technology':100,'chief_information':100,'head_of_it':100,'head_of_digital_transformation':96,'head_of_engineering':94,'chief_information_security':92,'digital_transformation_manager':85,'it_manager':85,'engineering_manager':80,'technical_consultant':75,'project_manager':75,'head_of_consulting':75,'head_of_sales':65,'business_development_director':70,'business_development_manager':65,'sales_manager':60,'sales_specialist':55,'account_manager':55,'department_director':55},
 'management_consulting':{'managing_partner':100,'managing_director':95,'head_of_consulting':95,'business_development_director':90,'business_development_manager':80,'head_of_digital_transformation':78,'digital_transformation_manager':75,'head_of_sales':70,'head_of_finance':65,'project_manager':65,'technical_consultant':60,'sales_manager':60,'sales_specialist':55,'department_director':55},
 'industrial':{'head_of_engineering':100,'head_of_production':98,'head_of_operations':96,'chief_technology':94,'chief_operations':92,'engineering_manager':85,'head_of_it':75,'head_of_digital_transformation':78,'digital_transformation_manager':75,'technical_consultant':70,'project_manager':70,'business_development_director':70,'business_development_manager':65,'head_of_sales':65,'sales_manager':60,'sales_specialist':55,'department_director':55},
}
PROFILE_ROLE_WEIGHTS['marketing'].update(head_of_creative_design=97,creative_design_specialist=78,software_development_specialist=60,project_specialist=60,business_development_specialist=70)
PROFILE_ROLE_WEIGHTS['it'].update(head_of_creative_design=70,head_of_customer_support=85,it_support_specialist=65,consulting_specialist=70,software_development_specialist=75,engineering_specialist=60,project_specialist=65,business_development_specialist=65,training_specialist=60,product_owner=75)
PROFILE_ROLE_WEIGHTS['management_consulting'].update(consulting_specialist=80,project_specialist=65,business_development_specialist=75)
PROFILE_ROLE_WEIGHTS['industrial'].update(engineering_specialist=75,consulting_specialist=65,software_development_specialist=60,project_specialist=65,business_development_specialist=65,training_specialist=55)
TAXONOMY_FAMILIES={'business_consulting':'management_consulting','it_consultant':'it','automation_service':'it','b2b_marketing_consultant':'marketing','marketing_agency':'marketing','advertising_agency':'marketing','internet_marketing_service':'marketing','manufacturing_and_industrial_consultant':'industrial'}
PROJECT_DOMAIN={'marketing':r'marketing|werbung|kommunikation|advertis|kampagn|campaign',
 'it':r'\bit\b|software|cloud|digital|informatik|informationstechnolog|automatisier',
 'management_consulting':r'consulting|beratung|transformation|strategie|organisation',
 'industrial':r'engineering|technik|technisch|produktion|fertigung|industrial|maschinen|entwicklung'}


def validate_role_weights(value):
    if value is None:return None
    if not isinstance(value,dict) or len(value)>len(ROLE_IDS):raise ValueError('Role weights must be a mapping of supported normalized role IDs to integers 0–100.')
    if any(key not in ROLE_IDS or type(weight) is not int or not 0<=weight<=100 for key,weight in value.items()):raise ValueError('Use supported decision-role IDs and integer weights 0–100; booleans and unknown roles are not accepted.')
    return dict(value)


def explicit_owner_title(title):
    """An ownership title, excluding ownership of a product/process/system."""
    text=re.sub(r'\b(?:product|service|process|system|platform|data|business(?: process)?)[ -]+owner\b','',' / '.join(operational_role_texts(title)))
    return bool(re.search(r'\b(?:inhaber(?:in)?|owner|gesellschafter(?:in)?|shareholders?)\b',text))


ASSISTANT_ROLE=re.compile(r'\b(?:(?:executive|personal|administrative|pers[oö]nliche[rsn]?)\s+)?(?:assistant|assistenz|assistent(?:in)?|assistance)\b',re.I)


def operational_role_texts(title):
    """An assistant's reporting line is not their own executive office."""
    result=[]
    for clause in re.split(r'\s*[/|;·]\s*',folded(title)):
        match=ASSISTANT_ROLE.search(clause)
        if not match:result.append(clause);continue
        prefix=clause[:match.start()].strip()
        # Preserve only a separately stated, unambiguous operational office.
        # 'Assistant to CEO & CFO' remains wholly an assistance clause.
        independent=re.fullmatch(r'(.+?)\s*(?:&|\band\b|\bund\b)\s*',prefix)
        if independent:
            office=independent[1].strip()
            if any(s['priority'] in ('P1','P2') and s['pattern'].search(office) for s in ROLE_SPECS.values()):result.append(office)
    return result


def normalized_role_claims(title):
    text=' / '.join(operational_role_texts(title))
    text=re.sub(r'^(?:senior|junior|lead|principal)\s+','',text)
    text=re.sub(r'^marketing management$','marketing specialist',text)
    if re.search(r'\b(?:aufsichtsrat|supervisory|non[ -]executive)\b',text):
        # A separately explicit operational office can coexist, but an owner or
        # board word inside a product/supervisory label is never enough.
        allowed={'chief_executive','chief_technology','chief_information','chief_information_security','chief_finance','chief_operations','chief_marketing','chief_strategy_sales','managing_director','managing_partner'}
    else:allowed=ROLE_IDS
    variants=list(dict.fromkeys([text,*[part.strip() for part in re.split(r'\s*(?:[/|&,;·]|\bund\b)\s*',text) if part.strip()]]))
    result=[{'normalized_role':key,'priority':spec['priority'],'role_category':ROLE_CATEGORIES[spec['priority']]} for key,spec in ROLE_SPECS.items() if key in allowed and any(spec['pattern'].search(part) for part in variants) and (key!='explicit_owner' or explicit_owner_title(text))]
    if any(row['priority']=='P2' and row['normalized_role']!='department_director' for row in result):
        result=[row for row in result if row['normalized_role']!='department_director']
    return result


def _profiles(context):
    if isinstance(context,dict):source=context.get('profile_rules') or context.get('profiles') or []
    else:source=context or []
    if not isinstance(source,(list,tuple)):return []
    result=[]
    for value in source:
        if isinstance(value,str):value={'name':value}
        if not isinstance(value,dict):continue
        row={**(value.get('config') if isinstance(value.get('config'),dict) else {}),**value}
        families={TAXONOMY_FAMILIES[t] for t in row.get('taxonomy') or [] if t in TAXONOMY_FAMILIES}
        name=folded(row.get('name'))
        if not families:
            if re.search(r'marketing|werbe|advertis',name):families.add('marketing')
            if re.search(r'\bit\b|software|automat|digital',name):families.add('it')
            if re.search(r'management|business.*consult|unternehmensberat|strategie',name):families.add('management_consulting')
            if re.search(r'industr|engineer|ingenieur',name):families.add('industrial')
        override=row.get('decision_role_weights')
        # Malformed historical JSON must fail closed without crashing read-only
        # rendering or mutating stored profiles.
        try:override=validate_role_weights(override)
        except ValueError:
            result.append({'name':str(row.get('name') or row.get('id') or 'Unknown profile'),'families':families,'weights':{},'invalid_override':True});continue
        weights={}
        for family in families:
            for key,weight in PROFILE_ROLE_WEIGHTS[family].items():weights[key]=max(weight,weights.get(key,0))
        if override is not None:weights.update(override)
        result.append({'name':str(row.get('name') or row.get('id') or 'Unknown profile'),'families':families,'weights':weights,'invalid_override':False})
    return result


def decorate_person(person,data_or_profiles=None):
    """Return source-bound metadata; never edits a person/snapshot/profile."""
    from .decision_makers import scoped_person_affiliation
    result=scoped_person_affiliation(person,data_or_profiles)
    from .email_suggestions import _affiliation
    proofs,problem=_affiliation(result,result.get('company_id'),role_only=True)
    from .decision_makers import invalid_person_label,unsafe_retained_role_proof
    if invalid_person_label(result.get('name')):
        proofs=[];problem='Published label is not an eligible personal identity; original contact history remains retained.'
    elif proofs:
        proofs=[proof for proof in proofs if not proof.get('external_company_scope') and not unsafe_retained_role_proof(proof)]
        if not proofs:problem='Retained role excerpt does not establish the complete published person name; source re-extraction is required.'
    titles=[]
    for proof in proofs:
        title=proof.get('value',{}).get('title') if proof.get('field')=='roles' else proof.get('title')
        if isinstance(title,str) and title:titles.append(title)
    claims=[]
    if not problem:
        for title in dict.fromkeys(titles):
            for claim in normalized_role_claims(title):
                if claim not in claims:claims.append(claim)
    claims.sort(key=lambda c:(c['priority'],c['normalized_role']))
    profiles=_profiles(data_or_profiles);matches=[];reasons=[];insufficient_specialization=False
    for profile in profiles:
        if profile['invalid_override']:reasons.append('Invalid stored role-weight configuration; profile relevance is unknown for '+profile['name'])
        for claim in claims:
            key=claim['normalized_role'];weight=profile['weights'].get(key,0)
            if key in ('project_manager','project_specialist') and weight:
                context=' '.join([*titles,*[str(p.get('context') or '') for p in proofs]])
                if not any(re.search(PROJECT_DOMAIN[f],folded(context)) for f in profile['families']):
                    insufficient_specialization=True
                    reasons.append('Project-manager role lacks published specialization for '+profile['name']);continue
            if weight>0:matches.append({'profile':profile['name'],'normalized_role':key,'score':weight})
    p1=any(c['priority']=='P1' for c in claims)
    if matches:
        score=max(m['score'] for m in matches);status='high' if score>=85 else 'relevant'
        reasons.append('Published role matches configured business-profile roles; ranking is not proof of authority or qualification.')
    elif p1:
        score=50;status='global';reasons.append('Explicit executive leadership/ownership is eligible across profiles; no functional match is assumed.')
    else:
        score=None;status='unknown' if problem or insufficient_specialization or not profiles or any(p['invalid_override'] for p in profiles) else 'not_relevant'
        reasons.append(problem or ('No selected profile role mapping is available.' if not profiles else 'No positive role match in the selected business-profile mappings.'))
    priority=claims[0]['priority'] if claims else None
    normalized=list(dict.fromkeys(c['normalized_role'] for c in claims))
    # Choose the highest-seniority normalized role as the main label. Within a
    # tier prefer the configured functional fit, preserving every other label.
    if normalized:
        best=sorted([c for c in claims if c['priority']==priority],key=lambda c:(-max([m['score'] for m in matches if m['normalized_role']==c['normalized_role']] or [0]),c['normalized_role']))[0]['normalized_role']
    else:best=None
    result.update(normalized_role=best,normalized_roles=normalized,role_category=ROLE_CATEGORIES.get(priority),priority=priority,
       role_assignments=claims,is_decision_maker=bool(claims),is_relevant_decision_maker=bool(claims) and status in ('high','relevant','global'),
       business_profile_relevance={'status':status,'score':score,'profiles':[p['name'] for p in profiles],
            'reasons':list(dict.fromkeys(reasons)),'matches':matches},role_ranking_version=ROLE_RANKING_VERSION)
    return result


def decision_maker_eligible(person,data_or_profiles=None):
    # Re-evaluate proof rather than trusting a manually supplied metadata flag.
    return decorate_person(person,data_or_profiles).get('is_relevant_decision_maker') is True


def decision_rank(person):
    relevance=person.get('business_profile_relevance') or {}
    return (not bool(person.get('is_relevant_decision_maker')),-(relevance.get('score') or 0),person.get('priority') or 'P9',str(person.get('name') or '').casefold(),str(person.get('person_id') or ''))
