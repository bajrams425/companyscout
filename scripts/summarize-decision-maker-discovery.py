"""Explicit before/after scope and independent email-availability denominators."""
import copy,csv,json
from collections import Counter
from pathlib import Path
from app.decision_roles import decorate_person

ROOT=Path('/audit')


def publication(p):return bool(p.get('email') and p.get('email_classification')=='publicly_attributed_work_email')


def status(p):
    if publication(p):return 'published_individual'
    preferred=((p.get('suggestion_preview') or {}).get('preferred') or {})
    if preferred.get('origin')=='generated_pattern' and preferred.get('generate') is True:return 'generated_unverified'
    if p.get('email_classification')=='needs_verification' or p.get('email_candidates'):return 'uncertain_association'
    return 'not_found'


def metrics(rows):
    c=Counter();priorities=Counter();relevant_tiers=Counter();cities={}
    for row in rows:
        people=row['people'];identified=[p for p in people if p.get('is_decision_maker') is True]
        relevant=[p for p in identified if p.get('is_relevant_decision_maker') is True]
        states=Counter(status(p) for p in relevant)
        local={'companies':1,'companies_with_identified_decision_makers':bool(identified),'companies_with_relevant_decision_makers':bool(relevant),
           'all_named_people':len(people),'identified_decision_makers':len(identified),'relevant_decision_makers':len(relevant),
           'relevant_published_individual_emails':states['published_individual'],'relevant_generated_unverified':states['generated_unverified'],
           'relevant_uncertain_associations':states['uncertain_association'],'relevant_not_found':states['not_found'],
           'relevant_without_individual_email':len(relevant)-states['published_individual']-states['generated_unverified'],
           'relevant_without_published_individual_email':len(relevant)-states['published_individual'],
           'all_people_published_individual_emails':sum(publication(p) for p in people),
           'all_people_generated_unverified':sum(status(p)=='generated_unverified' for p in people),
           'companies_with_generic_email':bool(row.get('generic_company_emails')),
           'generic_email_values':len(row.get('generic_company_emails') or []),
           'companies_with_source_conflicts':bool(row.get('company_conflicts'))}
        for priority in ('P1','P2','P3'):
            local[priority]=sum(p.get('priority')==priority for p in identified)
            local['relevant_'+priority]=sum(p.get('priority')==priority for p in relevant)
        c.update(local);priorities.update(p['priority'] for p in identified);relevant_tiers.update(p['priority'] for p in relevant)
        cities.setdefault(row['city'],Counter()).update(local);row['decision_metrics']=dict(local)
    def present(values):
        values=dict(values);n=values.get('companies',0);r=values.get('relevant_decision_makers',0)
        values['percentages']={'companies_with_relevant_decision_makers':round(100*values['companies_with_relevant_decision_makers']/n,2) if n else None,
          **{key:round(100*values[key]/r,2) if r else None for key in ('relevant_published_individual_emails','relevant_generated_unverified','relevant_uncertain_associations','relevant_not_found','relevant_without_individual_email','relevant_without_published_individual_email')}}
        return values
    return {'total':present(c),'cities':{k:present(v) for k,v in cities.items()}}


def main():
    baseline=json.loads((ROOT/'baseline-contacts.json').read_text())['companies']
    context={r['company_id']:r['data'] for r in json.loads((ROOT/'baseline-cohort-data.json').read_text())['companies']}
    # Retrospective role labels are reported as such; they are not features the
    # original runtime had, and they do not recover people it never returned.
    retrospective=[]
    for row in baseline:
        copied=copy.deepcopy(row);copied['people']=[decorate_person(p,context[row['company_id']]) for p in row['people']]
        retrospective.append(copied)
    primary=json.loads((ROOT/'expanded-primary-contacts.json').read_text())['companies'] if (ROOT/'expanded-primary-contacts.json').exists() else []
    final=json.loads((ROOT/'expanded-contacts.json').read_text())['companies']
    old_keys={(r['company_id'],p['person_id']) for r in baseline for p in r['people']}
    old_public={(r['company_id'],p['person_id'],p['email'].casefold()) for r in baseline for p in r['people'] if publication(p)}
    old_relevant={(r['company_id'],p['person_id']) for r in retrospective for p in r['people'] if p.get('is_relevant_decision_maker') is True}
    changes=[]
    for row in final:
        primary_mode=row.get('source_mode')
        for p in row['people']:
            key=(row['company_id'],p['person_id'])
            if key not in old_keys or p.get('is_relevant_decision_maker') and key not in old_relevant or publication(p) and (*key,p['email'].casefold()) not in old_public:
                changes.append({'company_id':key[0],'city':row['city'],'company':row['name'],'person_id':key[1],'name':p['name'],
                    'published_titles':p.get('titles'),'priority':p.get('priority'),'normalized_roles':p.get('normalized_roles'),
                    'relevance':p.get('business_profile_relevance'),'source_mode':primary_mode,'newly_returned_person':key not in old_keys,
                    'newly_relevant_under_same_role_definition':p.get('is_relevant_decision_maker') is True and key not in old_relevant,
                    'new_publication_claim':publication(p) and (*key,p['email'].casefold()) not in old_public,'email_status':status(p),
                    'person_url':p.get('person_source_url'),'email_url':p.get('email_source_url'),'collected':p.get('collected')})
    report={'method':'Exactsame60records. Oldrecognizedpeople retrospectivelylabelledundernewdefinition; same62-pageprimaryparsercomparison separatefrom additionalstoredoriginals. No newwebsiteaccess.',
       'previous_executive_audit':json.loads((ROOT/'previous-quality-summary.json').read_text())['current_cohort']['total'],
       'baseline_known_people_new_role_definition':metrics(retrospective),'primary_same_pages':metrics(primary) if primary else None,
       'final_all_retained_evidence':metrics(final),'public_network_requests_this_task':0,
       'newly_returned_person_claims':sum(r['newly_returned_person'] for r in changes),
       'new_publication_claims':sum(r['new_publication_claim'] for r in changes),
       'newly_returned_by_source_layer':dict(Counter(r['source_mode'] for r in changes if r['newly_returned_person'])),
       'changes':changes}
    (ROOT/'decision-discovery-summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    fields=['city','company_id','name','source_run_id','snapshot_id','source_mode','outcome','all_named_people','P1','P2','P3','relevant_P1','relevant_P2','relevant_P3',
            'relevant_decision_makers','relevant_published_individual_emails','relevant_generated_unverified','relevant_uncertain_associations','relevant_not_found','companies_with_generic_email']
    with (ROOT/'company-decision-completeness.csv').open('w',newline='',encoding='utf-8-sig') as file:
        writer=csv.DictWriter(file,fieldnames=fields);writer.writeheader()
        for row in final:writer.writerow({key:row.get(key,row['decision_metrics'].get(key)) for key in fields})
    (ROOT/'expanded-contacts-with-metrics.json').write_text(json.dumps({'companies':final},ensure_ascii=False,indent=2))
    print(json.dumps({k:v['total'] if isinstance(v,dict) and 'total' in v else v for k,v in report.items() if k!='changes'},indent=2))


if __name__=='__main__':main()
