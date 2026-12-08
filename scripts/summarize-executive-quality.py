"""Reproducible cohort metrics, with explicit person and company denominators."""
import csv
import json
from collections import Counter
from pathlib import Path
from app.decision_makers import decision_makers_for,category_for,CONTACT_VERSION
from app.email_suggestions import _affiliation,MANAGER_CATEGORIES,suggest_email_patterns
from app.quality import flags,GENERAL,RESTRICTED,phone_available

ROOT=Path('/audit')


def management(person):
    proofs,problem=_affiliation(person,person.get('company_id'),role_only=True)
    if problem:return False
    titles=[p.get('value',{}).get('title') if p.get('field')=='roles' else p.get('title') for p in proofs]
    return any(category_for(t) in MANAGER_CATEGORIES for t in titles if isinstance(t,str))


def metrics(rows):
    counts=Counter();cities={}
    for row in rows:
        people=row['people'];managers=[p for p in people if management(p)]
        published=[p for p in managers if p.get('email') and p.get('email_classification')=='publicly_attributed_work_email']
        generated=[]
        for p in managers:
            if p in published:continue
            s=row.get('suggestions',{}).get(p['person_id']) if 'suggestions' in row else suggest_email_patterns(p,people,company_id=row['company_id'])
            if ((s or {}).get('preferred') or {}).get('origin')=='generated_pattern':generated.append(p)
        c={'companies':1,'companies_with_executives':bool(managers),'named_executives':len(managers),
           'executives_published_email':len(published),'executives_generated_unverified':len(generated),
           'executives_without_individual_email':len(managers)-len(published)-len(generated),
           'executives_without_published_individual_email':len(managers)-len(published),
           'all_named_people':len(people),'all_people_published_individual_email':sum(bool(p.get('email')) and p.get('email_classification')=='publicly_attributed_work_email' for p in people),
           'companies_with_generic_email':bool(row.get('generic_company_emails')),'generic_email_values':len(row.get('generic_company_emails') or []),
           'companies_with_conflicts':bool(row.get('company_conflicts')),
           'people_with_attribution_conflicts':sum(bool(p.get('conflicts')) for p in people)}
        counts.update(c);cities.setdefault(row['city'],Counter()).update(c)
        row['executive_metrics']={**c,'executives':[{'name':p['name'],'titles':p.get('titles') or [p.get('title')],
            'published_individual_email':p.get('email') if p in published else None,
            'email_status':'published_individual' if p in published else 'generated_unverified' if p in generated else 'unknown',
            'role_urls':sorted({e.get('url') or e.get('source_url') for e in p.get('evidence',[]) if e.get('url') or e.get('source_url')})} for p in managers]}
    def present(c):
        c=dict(c);n=c.get('companies',0);m=c.get('named_executives',0)
        c['percentages']={'companies_with_executives':round(100*c['companies_with_executives']/n,2) if n else None,
          'companies_with_generic_email':round(100*c['companies_with_generic_email']/n,2) if n else None,
          'executives_published_email':round(100*c['executives_published_email']/m,2) if m else None,
          'executives_generated_unverified':round(100*c['executives_generated_unverified']/m,2) if m else None,
          'executives_without_individual_email':round(100*c['executives_without_individual_email']/m,2) if m else None,
          'executives_without_published_individual_email':round(100*c['executives_without_published_individual_email']/m,2) if m else None}
        return c
    return {'total':present(counts),'cities':{k:present(v) for k,v in cities.items()}}


def main():
    baseline=json.loads((ROOT/'baseline-contacts.json').read_text())['companies']
    for row in baseline:
        row['suggestions']={p['person_id']:p.get('suggestion_preview') for p in row.get('managers',[]) if p.get('person_id')}
    retained=json.loads((ROOT/'retained-after-contacts.json').read_text())['companies']
    cohort=json.loads((ROOT/'cohort-current-data.json').read_text())['companies'];current=[]
    fresh=json.loads((ROOT/'fresh-assessments.json').read_text())['companies']
    freshcontacts=[r['contacts'] for r in fresh]
    for row in cohort:
        d=row['data'];current.append({**{k:row[k] for k in ('city','company_id','name','source_run_id','snapshot_id','source_mode','outcome','identity_link')},
           'people':decision_makers_for(d,row['company_id']),
           'generic_company_emails':sorted({c['value'] for c in d.get('contacts',[]) if c.get('kind')=='email' and c.get('association')=='company' and not RESTRICTED.match(c.get('value',''))}),
           'company_conflicts':d.get('conflicts',[])})
    summary={'contact_version':CONTACT_VERSION,'definition':'Explicit dated target-company roles in executive/managing_director/managing_partner/board_member/senior_management. Standalone representative, owner and procuration separate. No mailbox deliverability claims.',
       'baseline_original_reader_same_role_scope':metrics(baseline),'retained_evidence_new_reader':metrics(retained),
       'current_cohort':metrics(current),'bounded_fresh_12':metrics(freshcontacts),
       'current_outcomes':dict(Counter(r['outcome'] for r in cohort)),
       'source_modes':dict(Counter(r['source_mode'] for r in cohort))}
    (ROOT/'quality-summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False))
    (ROOT/'current-cohort-contacts.json').write_text(json.dumps({'companies':current},indent=2,ensure_ascii=False))
    fields=['city','company_id','name','source_run_id','snapshot_id','source_mode','outcome','companies_with_executives','named_executives','executives_published_email','executives_generated_unverified','executives_without_individual_email','companies_with_generic_email','companies_with_conflicts']
    with (ROOT/'company-completeness.csv').open('w',newline='',encoding='utf-8-sig') as file:
        writer=csv.DictWriter(file,fieldnames=fields);writer.writeheader()
        for row in current:writer.writerow({k:row.get(k,row['executive_metrics'].get(k)) for k in fields})
    print(json.dumps({k:v.get('total',v) for k,v in summary.items() if k not in ('contact_version','definition')},indent=2))


if __name__=='__main__':main()
