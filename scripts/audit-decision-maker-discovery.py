"""Offline comparison of the exact prior sixty records and saved source pages.

No HTTP client, database connection, mailbox access or manual source labels are
used. Fresh extraction means reprocessing an existing capture, not new crawling.
"""
import argparse
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path
from app.decision_makers import decision_makers_for,CONTACT_VERSION
from app.email_suggestions import suggest_email_patterns,MANAGER_CATEGORIES
from app.extraction import extract,identity_key,EXTRACTOR_VERSION
from app.quality import GENERAL,RESTRICTED

ROOT=Path('/audit')
PREVIOUS=Path('/previous')


def source_hashes():
    return {str(p.relative_to('/app')):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path('/app/app').glob('*.py'))}


def person_rows(row,data,baseline=False):
    people=decision_makers_for(data,row['company_id'])
    for person in people:
        suggestion=None
        if not (person.get('email') and person.get('email_classification')=='publicly_attributed_work_email'):
            if baseline:
                from app.email_suggestions import _affiliation
                eligible=not bool(_affiliation(person,row['company_id'],manager=True)[1])
            else:
                from app.decision_roles import decision_maker_eligible
                eligible=decision_maker_eligible(person,data)
            if eligible:
                kwargs={} if baseline else {'profile_rules':data}
                suggestion=suggest_email_patterns(person,people,company_id=row['company_id'],known_people=people,**kwargs)
        person['suggestion_preview']=suggestion
    generic=sorted({c['value'] for c in data.get('contacts',[]) if c.get('kind')=='email' and
                    c.get('association')=='company' and isinstance(c.get('value'),str) and not RESTRICTED.match(c['value'])})
    return {**{k:row[k] for k in ('company_id','city','source_run_id','snapshot_id','name','website')},
            'people':people,'generic_company_emails':generic,'outcome':data.get('outcome'),
            'company_conflicts':data.get('conflicts',[]),'source_mode':row.get('source_mode')}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--baseline',action='store_true');args=parser.parse_args()
    selection=json.loads((ROOT/'selection.json').read_text())
    baseline=json.loads((ROOT/'baseline-cohort-data.json').read_text())['companies']
    assert len(baseline)==60 and {r['company_id'] for r in baseline}=={r['company_id'] for r in selection['selected']}
    if args.baseline:
        results=[person_rows(row,copy.deepcopy(row['data']),True) for row in baseline]
        result={'contact_version':CONTACT_VERSION,'extractor_version':EXTRACTOR_VERSION,'source_hashes':source_hashes(),'companies':results,
                'method':'Original preserved runtime, exact previous accepted sixty-company audit projection; no new network, DB or manual annotations.'}
        (ROOT/'baseline-contacts.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
        print(json.dumps({'mode':'baseline','contact_version':CONTACT_VERSION,'companies':len(results),'people':sum(len(r['people']) for r in results)}));return
    from app.decision_makers import annotate_decision_makers
    from app.decision_roles import ROLE_RANKING_VERSION
    import runpy
    continuity=runpy.run_path('/scripts/build-executive-quality-cohort.py')['continuity']
    candidates={r['company_id']:r['candidate'] for r in json.loads((ROOT/'candidate-resolution.json').read_text())}
    captures={r['company_id']:r for r in json.loads((ROOT/'capture-results.json').read_text())['companies']}
    cohort=[];contacts=[];fresh=[]
    for row in baseline:
        data=copy.deepcopy(row['data']);config=selection['source_runs'][row['source_run_id']]['filters']
        # Saved run configuration is ranking context, not a new business claim.
        data['profile_rules']=copy.deepcopy(config['profiles'])
        source_mode='retained_structured_evidence';link=copy.deepcopy(row.get('identity_link'))
        capture=captures.get(row['company_id'])
        if capture:
            crawl=json.loads((PREVIOUS/'captures'/Path(capture['capture_path']).name).read_text())
            source=candidates[row['company_id']];assert source and source['source_id']==source['data']['source_id']
            candidate=copy.deepcopy(source['data'])
            current=extract(candidate,crawl,config['profiles'],config['legal_forms'],config)
            old_key=identity_key(data,source['source_id']);key=identity_key(current,source['source_id'])
            assessment={'exact_identity_key_match':old_key==key}
            current_link=continuity(data,current,assessment)
            linked=current_link['status']!='unresolved_identity_link'
            if linked:
                data=current;source_mode='reprocessed_saved_html'
                # Reusing the same source never resolves earlier human review.
                if not link or not link.get('review_required'):link=current_link
            else:
                source_mode='retained_identity_link_review';link=current_link
            fresh.append({**{k:row[k] for k in ('company_id','city','source_run_id','snapshot_id')},
                          'data':current,'contacts':person_rows(row,current),'previous_identity_key':old_key,
                          'identity_key':key,'identity_link':current_link,'used_for_cohort':linked,
                          'capture':capture,'public_network_requests_this_task':0})
        annotate_decision_makers(data,row['company_id'])
        updated={**{k:row[k] for k in ('company_id','city','snapshot_id','source_run_id','name','website')},
                 'data':data,'outcome':data.get('outcome','needs_review'),'source_mode':source_mode,'identity_link':link}
        cohort.append(updated)
        contacts.append({**person_rows(row,data),'source_mode':source_mode,'identity_link':link})
    envelope={'selection_sha256':selection['selection_sha256'],'contact_version':CONTACT_VERSION,'extractor_version':EXTRACTOR_VERSION,
              'role_ranking_version':ROLE_RANKING_VERSION,'public_network_requests_this_task':0,'source_hashes':source_hashes(),
              'method':'Unchanged60-company selection; real extraction on12 existing captures plus safe reader on48 retained records; original per-company filters and dates; no manual result injection.'}
    for name,rows in (('cohort-current-data.json',cohort),('expanded-contacts.json',contacts),('fresh-assessments.json',fresh)):
        (ROOT/name).write_text(json.dumps({**envelope,'companies':rows},ensure_ascii=False,indent=2))
    print(json.dumps({'companies':len(cohort),'people':sum(len(r['people']) for r in contacts),
         'outcomes':dict(Counter(r['outcome'] for r in cohort)),'source_modes':dict(Counter(r['source_mode'] for r in cohort)),
         'fresh_captures':len(fresh),'new_public_requests':0},indent=2))


if __name__=='__main__':main()
