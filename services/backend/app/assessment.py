"""Assessment coverage is separate from the evidence-based outcome.

A budget skip is an unassessed candidate, never a failed company validation.
Also works on historical snapshots without rewriting their recorded decisions.
"""
from collections import Counter


def assessment(data):
    crawl=data.get('crawl',{});skip=crawl.get('skip_reason')
    pages=crawl.get('page_count',len(crawl.get('page_manifest',[])))
    if data.get('outcome')=='excluded' and skip=='source_closed':
        return {'status':'source_excluded','label':'Excluded by source status; website not assessed','categories':['source_closed']}
    if skip=='website_limit':
        return {'status':'not_assessed_budget','label':'Not assessed — website budget reached','categories':['not_attempted_budget']}
    if skip=='rejected_url':
        return {'status':'not_assessed_rejected_url','label':'Not assessed — discovery URL rejected','categories':['rejected_url']}
    if skip=='missing_website' or (not data.get('website') and not pages):
        return {'status':'not_assessed_no_website','label':'Not assessed — no website available','categories':['no_website']}
    if not pages:
        return {'status':'access_failed','label':'No permitted website pages returned','categories':['blocked_or_inaccessible']}
    gaps=[]
    if not data.get('legal_notice_urls'):gaps.append('no_legal_notice')
    if not data.get('legal_form'):gaps.append('unknown_legal_form')
    if not data.get('profiles'):gaps.append('insufficient_profile')
    if not data.get('geographic_match'):gaps.append('uncertain_geography')
    conflicts=data.get('conflicts') or []
    contact_conflicts=[c for c in conflicts if str(c.get('field','')).startswith(('contacts.','roles.email','roles.phone'))]
    if contact_conflicts:gaps.append('conflicting_contacts')
    if not data.get('identity_match') or len(contact_conflicts)!=len(conflicts):gaps.append('conflicting_or_uncertain_identity')
    if data.get('outcome')=='needs_review' and not gaps:gaps.append('other_extraction_or_source_state')
    return {'status':'assessed','label':'Website evidence assessed','categories':gaps}


def assessment_metrics(rows):
    reviews=[r['data'] for r in rows if r['outcome']=='needs_review']
    items=[assessment(d) for d in reviews]
    return {'review_records':len(reviews),'statuses':dict(Counter(x['status'] for x in items)),
            'categories_nonexclusive':dict(Counter(c for x in items for c in x['categories'])),
            'note':'Not-assessed candidates have no company-validation verdict. Missing evidence in an accessed site is uncertainty, not proof of absence. Candidate-cap deferrals are listed separately in the discovery audit.'}


def presented(data,company_id=None):
    """Current presentation of frozen facts; does not rewrite historical rows."""
    info=assessment(data);out={**data,'assessment':info}
    from .decision_makers import decision_makers_for
    out['decision_makers']=decision_makers_for(data,company_id)
    if info['status'].startswith('not_assessed'):
        messages={'not_assessed_budget':'Website not attempted: configured website-attempt limit reached.',
                  'not_assessed_no_website':'No website URL supplied by the discovery source.',
                  'not_assessed_rejected_url':'Website not attempted: discovery URL rejected. '+'; '.join(data.get('crawl',{}).get('errors',[]))}
        out['reasons']=[messages[info['status']]]
    elif data.get('outcome')=='needs_review' and data.get('conflicts'):
        reasons=[r for r in data.get('reasons',[]) if r!='Conflicting company identity evidence requires review.']
        for c in data['conflicts']:
            reason='Conflicting published '+str(c.get('field') or 'company information')+': '+str(c.get('context') or 'Source claims disagree.')
            if c.get('url'):reason+=' Source: '+c['url']
            if reason not in reasons:reasons.append(reason)
        out['reasons']=reasons
    return out
