"""Retained individual labels cannot override explicit company mailbox scope."""
import copy
from types import SimpleNamespace as NS

import pytest

from app import email_dashboard as dashboard
from .test_email_dashboard import contact, address, DATE


def company(email='office-routing@company.example',company_id='company-a'):
    value={'kind':'email','value':email,'association':'company'}
    return NS(id=company_id,data={'legal_name':'Fictional Services GmbH',
        'legal_notice_urls':['https://company.example/impressum'],
        'evidence':[{'field':'contacts','value':value,'url':'https://company.example/impressum',
                     'retrieved':DATE.isoformat(),'method':'Published legal contact block',
                     'context':'Fictional Services GmbH, Teststraße 1; Email: '+email}]})


@pytest.mark.parametrize('origin',['published','generated_pattern'])
def test_company_scope_withholds_old_individual_labels_without_erasing_ledger(origin):
    email='office-routing@company.example'
    who=contact(email=email,prior=3);who.do_not_contact=True;who.reason_code='unsubscribed'
    who.reason='Existing opt-out'
    stored=address(who,email,origin)
    before=copy.deepcopy((vars(who),vars(stored)))
    rows,_=dashboard.build_rows([who],[stored],[],[],[],[],[company()],global_reason='Sending disabled')
    row=rows[0]
    assert not row['published_individual'] and not row['generated_suggestion']
    assert row['missing_individual_email'] and not row['_uncertain']
    assert row['is_decision_maker'] is True,'An unknown personal email does not erase a published executive role.'
    assert any(c['reason_code']=='company_general_mailbox' for c in row['attribution_conflicts'])
    shown=dashboard.present_row(row)
    assert shown['email'] is None and shown['generate'] is None and shown['do_not_contact'] is True
    detail=dashboard.detail_address(stored,who,published_ids=set(),general_ids=row['_company_general_ids'])
    assert detail['email']==email and detail['stored_kind']=='individual_business'
    assert detail['kind']=='general_company' and detail['email_status']=='generic_company_email'
    assert detail['individual_association'] is False and detail['generate'] is None
    assert (vars(who),vars(stored))==before,'Read-only classification must preserve history, counters and addresses.'


def test_explicit_named_email_stays_published_with_a_different_general_company_mailbox():
    who=contact(email='ada@company.example');stored=address(who)
    rows,_=dashboard.build_rows([who],[stored],[],[],[],[],[company()],global_reason='Sending disabled')
    assert rows[0]['published_individual'] and not rows[0]['missing_individual_email']
    shown=dashboard.present_row(rows[0],'published')
    assert shown['email']=='ada@company.example' and shown['generate'] is False


def test_another_legal_companys_general_mailbox_is_not_a_global_address_blacklist():
    email='ada@company.example';who=contact(email=email);stored=address(who,email)
    companies=[NS(id='company-a',data={'legal_name':'Target Company GmbH'}),company(email,'company-b')]
    rows,_=dashboard.build_rows([who],[stored],[],[],[],[],companies,global_reason='Sending disabled')
    assert rows[0]['published_individual'] and not rows[0]['_company_general_ids']
