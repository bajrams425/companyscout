"""Explainable suggestions from retained, named business email publications.

These pure helpers perform no lookup, delivery check, persistence or sending.
Callers apply installation-wide suppression and keep operational history.
"""
from collections import defaultdict
import copy
from datetime import datetime, timezone
import re
import unicodedata
from urllib.parse import urlsplit

from .decision_makers import ACADEMIC_PREFIX, CONSUMER, category_for, valid_email
from .quality import GENERAL, RESTRICTED


PATTERN_VERSION = '2026-11-20.2'
PATTERNS = ('first.last', 'first_initial.last', 'first_initial_last', 'firstlast', 'first')
MANAGER_CATEGORIES = {'executive', 'managing_director', 'managing_partner', 'board_member', 'senior_management'}
RELATIONSHIP_CONFLICTS = {'company_relationship', 'person_identity', 'legal_identity', 'company_identity', 'email'}
EXCLUDED_RELATIONSHIPS = {'outside_agency', 'agency_contact', 'customer', 'client', 'testimonial', 'subsidiary', 'unrelated', 'former'}
FORMER_WORD = r'(?:former(?:ly)?|ehemalig\w*|ehemals|früher\w*|frueher\w*|previous|retired)'
FORMER = re.compile(r'\b' + FORMER_WORD + r'\b|\bex[- ](?:CEO|CFO|CTO|director|Geschäftsführer)', re.I)
DEPARTMENT = re.compile(r'^(?:legal|hr|personal|people|billing|payments?|purchasing|procurement|orders?|reservations?|events?|webmaster|it|helpdesk|jugendschutz|pressekontakt)(?:[._+-]|@)', re.I)
PREFIX = re.compile(r'^(?:(?:Herr|Frau|' + ACADEMIC_PREFIX + r')\s+)+', re.I)


def _text(value):
    return re.sub(r'\s+', ' ', str(value or '')).strip()


def _name(value):
    return PREFIX.sub('', _text(value)).lower()


def _url(value):
    if not isinstance(value, str) or any(ord(char) < 32 for char in value):
        return False
    try:
        parsed = urlsplit(value)
        return bool(parsed.scheme in ('http', 'https') and parsed.hostname and not parsed.username and not parsed.password)
    except ValueError:
        return False


def _dated(value):
    if not isinstance(value, str):
        return False
    try:
        datetime.fromisoformat(value.replace('Z', '+00:00'))
        return True
    except ValueError:
        return False


def _source(proof):
    return proof.get('url') or proof.get('source_url') or proof.get('reference_url')


def _date(proof):
    return proof.get('retrieved') or proof.get('collected_at') or proof.get('collected') or proof.get('checked_at')


def _proofs(person, address=None):
    result = []
    for item in [*(person.get('evidence') or []), *((address or {}).get('evidence') or [])]:
        if isinstance(item, dict) and item not in result and _url(_source(item)) and _dated(_date(item)):
            result.append(item)
    return result


def _kind(email, declared=None):
    declared = str(declared or '').casefold().replace(' ', '_')
    if valid_email(email) and (RESTRICTED.match(email) or DEPARTMENT.match(email)):
        return 'department'
    if valid_email(email) and GENERAL.match(email):
        return 'general_company'
    if declared in ('general_company', 'department'):
        return declared
    return 'individual_business' if declared in ('individual_business', 'individual') else 'unknown'


def _published_proofs(person, address):
    email = address.get('email') or address.get('value')
    name = _name(person.get('name'))
    result = []
    for proof in _proofs(person, address):
        if (proof.get('document_type') == 'pdf' or str(proof.get('method') or '').startswith('PDF text:')) and proof.get('attribution_scope') != 'single_published_pdf_record':
            # Earlier flattened PDF windows could contain several people's
            # contacts. Only the new bounded single-record evidence is usable.
            continue
        value = proof.get('value')
        matching = isinstance(value, str) and value.lower() == str(email).lower()
        context = _text(proof.get('context')).lower()
        named = bool(name and re.search(r'(?<!\w)' + re.escape(name) + r'(?!\w)', context))
        if matching and proof.get('field') == 'roles.email' and named:
            result.append(proof)
        elif matching and proof.get('field') in ('email', 'person.email') and proof.get('published') is True:
            if proof.get('person_id') == person.get('person_id') and proof.get('company_id') == person.get('company_id') and person.get('person_id'):
                result.append(proof)
    return result


def email_provenance(address, person=None):
    """Return per-address Generate semantics from explicit retained evidence.

    A URL or an origin label on its own does not establish publication for a
    named person. User-provided and unresolved legacy values retain Generate=null.
    """
    person = person or {}
    address = {'email': address} if isinstance(address, str) else copy.deepcopy(address or {})
    email = address.get('email') or address.get('value')
    kind = _kind(email, address.get('kind') or address.get('email_kind'))
    company_scope=[p for p in person.get('company_email_evidence') or [] if isinstance(p,dict) and isinstance(p.get('value'),dict)
                   and str(p['value'].get('value') or '').casefold()==str(email or '').casefold()]
    if company_scope:
        kind='general_company'
        address['evidence']=[*(address.get('evidence') or []),*company_scope]
    proofs = _published_proofs(person, address) if valid_email(email) else []
    if kind in ('general_company', 'department'):
        for proof in _proofs(person, address):
            value = proof.get('value')
            if proof.get('field') == 'contacts' and isinstance(value, dict) and value.get('kind') == 'email':
                if str(value.get('value') or '').lower() == str(email).lower() and value.get('association') in ('company', 'department'):
                    proofs.append(proof)
    origin = address.get('origin') or 'unknown'
    result = {'email': email if valid_email(email) else None, 'origin': origin, 'kind': kind,
              'generate': None, 'status': 'unknown_provenance', 'source_url': None, 'collected_at': None,
              'evidence': [], 'review_required': True, 'sending_eligible': False}
    if address.get('suppressed') is True or address.get('do_not_contact') is True:
        result.update(email=None, origin='unknown', status='suppressed')
    elif not valid_email(email):
        result.update(origin='unknown', status='no_address' if not email else 'invalid_syntax')
    elif proofs:
        result.update(origin='published', generate=False, status='published_source',
                      kind='individual_business' if kind == 'unknown' else kind,
                      source_url=_source(proofs[0]), collected_at=_date(proofs[0]),
                      evidence=copy.deepcopy(proofs), review_required=kind in ('general_company', 'department'))
    elif origin == 'generated_pattern':
        result.update(generate=True, status='generated_unverified')
    elif origin == 'user_provided':
        result.update(status='user_provided_unverified')
    else:
        result.update(origin='unknown', status='legacy_or_publication_unresolved')
    return result


def build_manual_role_check(person, company_id, *, title, reference_url, checked_at,
                            current_role='uncertain', affiliation_confirmed=False,
                            source_kind='manual_other', note=None):
    """Construct a dated manual role fact for the authenticated caller to store.

    checked_at must be supplied by the server. Recording a human LinkedIn check
    records a reference and claim only. It does not request or fetch that page.
    """
    allowed_sources = {'company_website', 'professional_association', 'conference', 'manual_linkedin', 'manual_other'}
    if not person.get('name') or not person.get('person_id') or person.get('company_id') != company_id:
        raise ValueError('A stable person and matching company are required.')
    if not _text(title) or not _url(reference_url) or not _dated(checked_at):
        raise ValueError('A title, HTTP source reference and ISO collection date are required.')
    if current_role not in ('current', 'former', 'uncertain') or source_kind not in allowed_sources:
        raise ValueError('Unsupported role or manual source classification.')
    return {'field': 'manual_role_check', 'company_id': company_id, 'person_id': person['person_id'],
            'name': person['name'], 'title': _text(title), 'reference_url': reference_url,
            'checked_at': checked_at, 'current_role': current_role,
            'affiliation_confirmed': affiliation_confirmed is True, 'source_kind': source_kind,
            'note': _text(note) or None, 'verification_method': 'human_recorded_role_check'}


def effective_role_person(person, role_check, title=None):
    """Apply an operational human review to a copy, never a frozen position.

    A status does not manufacture a role proof. A dated reference can confirm
    the existing published title; former/uncertain status always fails closed.
    No reference is fetched, including human-recorded LinkedIn references.
    """
    result=copy.deepcopy(person)
    if not isinstance(role_check,dict) or not role_check:return result
    status=role_check.get('status')
    result['current_role']=status if status in ('current','former','uncertain') else 'uncertain'
    actual_titles={t for t in [result.get('title'),*(result.get('titles') or [])] if isinstance(t,str) and _text(t)}
    checked_title=role_check.get('checked_title')
    literal_title=checked_title if isinstance(checked_title,str) and checked_title in actual_titles and (title is None or title==checked_title) else None
    identity_bound=(role_check.get('checked_person_id')==result.get('person_id') and
                    role_check.get('checked_company_id')==result.get('company_id'))
    if (_url(role_check.get('reference')) and _dated(role_check.get('role_checked_at'))
            and result.get('name') and result.get('person_id') and _text(literal_title) and identity_bound):
        proof=build_manual_role_check(result,result.get('company_id'),
            title=literal_title,
            reference_url=role_check['reference'],checked_at=role_check['role_checked_at'],
            current_role=result['current_role'],affiliation_confirmed=result['current_role']=='current',
            note=role_check.get('notes'))
        checks=list(result.get('role_checks') or [])
        if proof not in checks:checks.append(proof)
        result['role_checks']=checks
    return result


def _former_role_context(proof, person_name, title):
    """A former-role qualifier must concern the named person's role clause.

    Company histories mentioning an earlier company name do not by themselves
    invalidate a current director. Broader ambiguous contexts remain review data.
    """
    context = str(proof.get('context') or '')
    context = re.sub(ACADEMIC_PREFIX, lambda match: match.group().replace('.', '·'), context, flags=re.I)
    name = _name(person_name)
    if not name or not title or not FORMER.search(context):
        return False
    role = re.escape(_text(title))
    qualifier = re.compile(r'\b' + FORMER_WORD + r'\s+(?:(?:als|der|die|unser|unsere|our|role)\s*:?\s*){0,2}' + role
                           + r'\b|\b' + role + r'\s*[(,:–-]?\s*' + FORMER_WORD + r'\b|\bex[- ]' + role + r'\b', re.I)
    for occurrence in re.finditer(r'(?<!\w)' + re.escape(name) + r'(?!\w)', context, re.I):
        left = context[max(0, occurrence.start()-180):occurrence.start()]
        right = context[occurrence.end():occurrence.end()+180]
        clause = re.split(r'[;\n.!?]', left)[-1] + context[occurrence.start():occurrence.end()] + re.split(r'[;\n.!?]', right)[0]
        if qualifier.search(_text(clause)):
            return True
    return False


def _affiliation(person, company_id, manager=False, *, role_only=False):
    if person.get('company_id') != company_id or not person.get('name') or not person.get('person_id'):
        return [], 'company_affiliation_unestablished'
    if person.get('relationship') in EXCLUDED_RELATIONSHIPS or person.get('company_relationship') in EXCLUDED_RELATIONSHIPS:
        return [], 'outside_or_unrelated_person'
    conflicts = RELATIONSHIP_CONFLICTS - {'email'} if role_only else RELATIONSHIP_CONFLICTS
    if any(not isinstance(c, dict) or c.get('field') in conflicts for c in person.get('conflicts') or []):
        return [], 'conflicting_person_or_company_evidence'
    titles = person.get('titles') or [person.get('title') or '']
    if person.get('current_role') in ('former', 'past') or person.get('role_status') in ('former', 'past') or person.get('current_role') is False or any(FORMER.search(str(t)) for t in titles):
        return [], 'former_role'
    if person.get('current_role') == 'uncertain' or person.get('role_status') == 'uncertain':
        return [], 'current_role_uncertain'
    role_proofs = []
    checks = [*(_proofs(person)), *(person.get('role_checks') or [])]
    manual = [p for p in checks if isinstance(p, dict) and p.get('field') == 'manual_role_check'
              and p.get('company_id') == company_id and p.get('person_id') == person.get('person_id')
              and _url(_source(p)) and _dated(_date(p))]
    if manual:
        def checked_time(proof):
            when = datetime.fromisoformat(_date(proof).replace('Z', '+00:00'))
            return when.replace(tzinfo=when.tzinfo or timezone.utc).timestamp()
        latest = max(manual, key=checked_time)
        if latest.get('current_role') != 'current' or latest.get('affiliation_confirmed') is not True:
            return [], 'former_role' if latest.get('current_role') == 'former' else 'current_role_uncertain'
        role_proofs.append(latest)
    former_proof = False
    for proof in checks:
        if not isinstance(proof, dict) or not _url(_source(proof)) or not _dated(_date(proof)):
            continue
        value = proof.get('value')
        if proof.get('field') == 'roles' and isinstance(value, dict) and _name(value.get('name')) == _name(person['name']):
            if proof.get('external_company_scope'):
                continue
            if value.get('company_id') not in (None, company_id):
                continue
            if FORMER.search(str(value.get('title') or '')) or _former_role_context(proof, person['name'], value.get('title')):
                former_proof = True
            else:
                role_proofs.append(proof)
    if not role_proofs:
        return [], 'former_role' if former_proof else 'company_affiliation_unestablished'
    categories = {category_for(str(p['value'].get('title') or '')) for p in role_proofs if p.get('field') == 'roles'}
    categories.update(category_for(str(p.get('title') or '')) for p in role_proofs if p.get('field') == 'manual_role_check')
    if manager and not categories.intersection(MANAGER_CATEGORIES):
        return [], 'executive_or_management_role_unestablished'
    return role_proofs, None


def _parts(person):
    name = PREFIX.sub('', _text(person.get('name')))
    pieces = name.split()
    if len(pieces) != 2:
        return None, 'middle_or_compound_name_requires_review'
    if any(len(p.replace('-', '').replace("'", '').replace('’', '')) < 2 for p in pieces):
        return None, 'initial_or_short_name_requires_review'
    if any(not all(c.isalpha() or c in "-'’" for c in p) for p in pieces):
        return None, 'name_transformation_requires_review'
    return tuple(p.lower() for p in pieces), None


def _features(parts, pattern):
    used = parts[:1] if pattern == 'first' else (parts[0][:1], parts[1]) if pattern in ('first_initial.last','first_initial_last') else parts
    joined = ''.join(used)
    result = set()
    if any(c in joined for c in 'äöüß'):
        result.add('german_characters')
    if any(not c.isascii() and c not in 'äöüß’' for c in joined):
        result.add('other_diacritics')
    if '-' in joined:
        result.add('hyphen')
    if "'" in joined or '’' in joined:
        result.add('apostrophe')
    return result


def _transform(value, letters, punctuation):
    if letters == 'german_ascii':
        value = value.translate(str.maketrans({'ä': 'ae', 'ö': 'oe', 'ü': 'ue', 'ß': 'ss'}))
    if letters in ('german_ascii', 'strip_diacritics'):
        value = ''.join(c for c in unicodedata.normalize('NFKD', value) if not unicodedata.combining(c))
    if punctuation == 'compact':
        value = value.replace('-', '').replace("'", '').replace('’', '')
    return value


def _local(parts, model):
    pattern, letters, punctuation = model
    first, last = (_transform(v, letters, punctuation) for v in parts)
    if pattern == 'first.last':
        return first + '.' + last
    if pattern == 'first_initial.last':
        return first[0] + '.' + last
    if pattern == 'first_initial_last':
        return first[0] + last
    if pattern == 'firstlast':
        return first + last
    return first


def _domain(email):
    return email.rsplit('@', 1)[1].lower()


def _addresses(person):
    addresses = [a for a in person.get('addresses') or [] if isinstance(a, dict)]
    if person.get('email'):
        addresses = [*addresses, {'email': person['email'], 'kind': 'individual_business'}]
    return addresses


def _reason(code, message):
    return {'code': code, 'message': message}


def suggest_email_patterns(target, examples, *, company_id, email_domain=None, profile_rules=None,
                           domain_evidence=(), known_people=(), existing_addresses=(),
                           suppressed_addresses=(), suppressed_person_ids=()):
    """Suggest only an observed naming convention on an evidenced exact domain.

    Input people use the existing canonical DTO. Ordinary named employees may
    also support a pattern when their dated company-role and email proofs exist.
    Uncertain alternatives remain review data and receive no sending eligibility.
    """
    output = {'version': PATTERN_VERSION, 'status': 'withheld', 'preferred': None, 'alternatives': [],
              'reasons': [], 'patterns': [], 'supporting_people_count': 0, 'evidence': [], 'excluded_examples': []}
    stopped = {str(v).lower() for v in suppressed_addresses}
    if target.get('suppressed') is True or target.get('do_not_contact') is True or target.get('person_id') in set(suppressed_person_ids):
        output['status'] = 'suppressed'
        output['reasons'] = [_reason('suppressed', 'Existing contact suppression blocks generation.')]
        return output
    affiliation, problem = _affiliation(target, company_id)
    if problem:
        output['reasons'] = [_reason(problem, 'Current company affiliation requires dated supporting evidence.')]
        return output
    from .decision_roles import decorate_person
    role_target = decorate_person(target, profile_rules)
    output['target_decision_role'] = {key: copy.deepcopy(role_target.get(key)) for key in
                                     ('normalized_role', 'normalized_roles', 'role_category', 'priority',
                                      'business_profile_relevance', 'role_ranking_version')}
    if role_target.get('is_relevant_decision_maker') is not True:
        output['reasons'] = [_reason('relevant_decision_maker_unestablished',
                                    'A published current decision-maker role relevant to the selected profile is required; a category label alone is insufficient.')]
        return output
    target=role_target
    target_addresses = [*_addresses(target), *(a for a in existing_addresses if a.get('person_id') == target.get('person_id'))]
    if any(str(a.get('email') or a.get('value') or '').lower() in stopped or a.get('suppressed') is True or a.get('do_not_contact') is True for a in target_addresses):
        output['status'] = 'suppressed'
        output['reasons'] = [_reason('suppressed', 'An existing address or contact objection blocks generation.')]
        return output
    published = []
    for address in target_addresses:
        provenance = email_provenance(address, target)
        if provenance['origin'] == 'published' and provenance['kind'] == 'individual_business' and provenance['email'] not in [a['email'] for a in published]:
            published.append(provenance)
    if published:
        output.update(status='published_preferred' if len(published) == 1 else 'multiple_published_addresses',
                      preferred=published[0] if len(published) == 1 else None, alternatives=published[1:] if len(published) == 1 else published)
        return output
    target_parts, problem = _parts(target)
    if problem:
        output['reasons'] = [_reason(problem, 'The published name does not establish an unambiguous naming transformation.')]
        return output
    models = {(p, letters, punctuation) for p in PATTERNS for letters in ('preserve', 'strip_diacritics', 'german_ascii') for punctuation in ('preserve', 'compact')}
    observations = {}
    identities = defaultdict(set)
    for example in examples:
        from .decision_makers import scoped_person_affiliation
        example=scoped_person_affiliation(example,profile_rules)
        if example.get('suppressed') is True or example.get('do_not_contact') is True or example.get('person_id') in set(suppressed_person_ids):
            output['excluded_examples'].append({'person_id': example.get('person_id'), 'reason': 'suppressed'})
            continue
        example_affiliation, problem = _affiliation(example, company_id)
        if problem:
            output['excluded_examples'].append({'person_id': example.get('person_id'), 'reason': problem})
            continue
        parts, problem = _parts(example)
        if problem:
            output['excluded_examples'].append({'person_id': example.get('person_id'), 'reason': problem})
            continue
        for address in _addresses(example):
            provenance = email_provenance(address, example)
            email = provenance['email']
            if provenance['origin'] != 'published' or provenance['kind'] != 'individual_business' or not email or email.lower() in stopped:
                continue
            if _domain(email) in CONSUMER:
                output['excluded_examples'].append({'person_id': example.get('person_id'), 'reason': 'consumer_domain'})
                continue
            domain = _domain(email)
            if email_domain and domain != str(email_domain).lower():
                continue
            local = email.rsplit('@', 1)[0].lower()
            matched = {model for model in models if _local(parts, model) == local}
            key = (_name(example['name']), email.lower())
            identities[_name(example['name'])].add(str(example.get('person_id') or _name(example['name'])))
            proof = {'person_id': example.get('person_id'), 'name': example['name'], 'email': email,
                     'source_url': provenance['source_url'], 'collected_at': provenance['collected_at'],
                     'evidence': copy.deepcopy([*example_affiliation, *provenance['evidence']]), 'conflicts': copy.deepcopy(example.get('conflicts') or [])}
            if key in observations:
                for item in proof['evidence']:
                    if item not in observations[key]['example']['evidence']:
                        observations[key]['example']['evidence'].append(item)
            else:
                observations[key] = {'domain': domain, 'parts': parts, 'models': matched, 'example': proof}
    if not observations:
        output['reasons'] = [_reason('no_supported_named_examples', 'No usable published individual examples establish this company naming convention.')]
        return output
    if any(len(person_ids) > 1 for person_ids in identities.values()):
        output['reasons'] = [_reason('ambiguous_person_identity', 'Several person identities share a name; their supporting examples require review.')]
        return output
    email_owners = defaultdict(set)
    for observation in observations.values():
        email_owners[observation['example']['email'].lower()].add(_name(observation['example']['name']))
    if any(len(owners) > 1 for owners in email_owners.values()):
        output['reasons'] = [_reason('shared_example_mailbox', 'One observed mailbox is associated with several people and cannot establish individual naming.')]
        return output
    domains = {o['domain'] for o in observations.values()}
    output['supporting_people_count'] = len({_name(o['example']['name']) for o in observations.values()})
    if len(domains) != 1:
        output['reasons'] = [_reason('ambiguous_email_domain', 'Published examples use several email domains. Select an evidenced exact domain for review.')]
        return output
    domain = next(iter(domains))
    domain_proofs = [p for p in domain_evidence if isinstance(p, dict) and p.get('company_id') == company_id
                     and str(p.get('email_domain') or '').lower() == domain and _url(_source(p)) and _dated(_date(p))]
    common = set.intersection(*(o['models'] for o in observations.values()))
    evidence = [o['example'] for o in observations.values()]
    output['evidence'] = copy.deepcopy(evidence)
    if not common:
        output['reasons'] = [_reason('conflicting_patterns', 'Published named examples do not establish one consistent supported naming convention.')]
        return output
    candidates = defaultdict(list)
    for model in sorted(common):
        pattern = model[0]
        observed_features = set().union(*(_features(o['parts'], pattern) for o in observations.values()))
        if not _features(target_parts, pattern) <= observed_features:
            continue
        email = _local(target_parts, model) + '@' + domain
        if valid_email(email):
            candidates[email].append(model)
    if not candidates:
        output['reasons'] = [_reason('unestablished_name_transformation', 'The examples do not establish how this name’s accents or separators are transformed.')]
        return output
    unique_people = output['supporting_people_count']
    for email, matching in sorted(candidates.items()):
        if email.lower() in stopped:
            output['reasons'] = [_reason('suppressed_address', 'The suggested address has an existing suppression.')]
            continue
        pattern = matching[0][0]
        namesakes = [p for p in [*known_people, *examples] if p.get('company_id') == company_id and p.get('person_id') != target.get('person_id')]
        collisions = [a for a in existing_addresses if str(a.get('email') or a.get('value') or '').lower() == email.lower() and a.get('person_id') != target.get('person_id')]
        collisions.extend(o['example'] for o in observations.values() if o['example']['email'].lower() == email.lower() and o['example']['person_id'] != target.get('person_id'))
        for other in namesakes:
            parts, problem = _parts(other)
            if not problem and any(_local(parts, model) + '@' + domain == email for model in matching):
                collisions.append({'person_id': other.get('person_id')})
        if collisions:
            output['reasons'] = [_reason('name_or_address_collision', 'This pattern can collide with another known person or retained address.')]
            continue
        normalizations = [{'letters': m[1], 'punctuation': m[2]} for m in matching]
        description = {'pattern': pattern, 'domain': domain, 'normalizations': normalizations,
                       'supporting_people_count': unique_people, 'examples': copy.deepcopy(evidence)}
        output['patterns'].append(description)
        output['alternatives'].append({'email': email, 'origin': 'generated_pattern', 'kind': 'individual_business',
                                      'generate': True, 'status': 'generated_unverified', 'pattern': pattern, 'domain': domain,
                                      'normalizations': normalizations, 'evidence_level': 'low_evidence' if unique_people == 1 else 'consistent_examples',
                                      'supporting_people_count': unique_people, 'evidence': copy.deepcopy(evidence),
                                      'target_affiliation_evidence': copy.deepcopy(affiliation),
                                      'target_decision_role': copy.deepcopy(output['target_decision_role']),
                                      'domain_evidence': copy.deepcopy(domain_proofs),
                                      'review_required': True, 'sending_eligible': False})
    if len(output['alternatives']) == 1:
        output['preferred'] = output['alternatives'].pop()
        output['status'] = 'generated_unverified'
    elif output['alternatives']:
        output['status'] = 'ambiguous'
        output['reasons'] = [_reason('ambiguous_name_transformation', 'Several observed transformations remain possible; no preferred address was selected.')]
    elif not output['reasons']:
        output['reasons'] = [_reason('withheld', 'No preferred suggestion is supported by the retained examples.')]
    return output
