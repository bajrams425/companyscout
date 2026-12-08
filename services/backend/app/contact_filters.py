"""Optional contact availability filters; never changes company qualification."""
from .decision_makers import decision_makers_for,other_senior_management
from .quality import DIRECTOR

CONTACT_FILTERS={'all','attributed_email','ceo_director','senior_management','decision_makers','executive_leadership','department_leadership','relevant_manager','profile_relevant'}


def matches_contact_filter(data,kind):
    if kind not in CONTACT_FILTERS:raise ValueError('Unsupported contact filter.')
    if kind=='all':return True
    people=decision_makers_for(data)
    if kind=='attributed_email':return any(p.get('email_classification')=='publicly_attributed_work_email' and p.get('email') for p in people)
    if kind=='ceo_director':return any(DIRECTOR.search(p.get('title','')) for p in people)
    if kind=='decision_makers':return any(p.get('is_decision_maker') is True for p in people)
    if kind=='profile_relevant':return any(p.get('is_relevant_decision_maker') is True for p in people)
    if kind in ('executive_leadership','department_leadership','relevant_manager'):
        return any(p.get('is_decision_maker') is True and p.get('role_category')==kind for p in people)
    return any(other_senior_management(p) for p in people)
