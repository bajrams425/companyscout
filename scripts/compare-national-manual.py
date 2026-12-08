"""Read-only paired manual-review loader; base and held-out cohorts stay separate.

Labels must have been frozen from source evidence before viewing extraction.
This emits exact claim comparisons and missingness; it never injects labels or
counts offline corrections as new company investigations.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
import unicodedata

sys.path.insert(0, '/app')


def load(path): return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def file_hash(path):
    with Path(path).open('rb') as stream: return hashlib.file_digest(stream, 'sha256').hexdigest()


def name_key(value):
    text=str(value or '').strip()
    text=re.sub(r'^(?:(?:Dr\.-Ing\.|Dr\.|Prof\.|Herr|Frau)\s*)+', '', text, flags=re.I)
    text=re.sub(r'^Dipl\.[- ](?:Phys|Ing|Inf|Informatiker|Kfm|Kffr|Psych)\.?(?:\s*\((?:FH|Univ\.?)\))?\s*', '', text, flags=re.I)
    return re.sub(r'[^a-z0-9]', '', ''.join(c for c in unicodedata.normalize('NFKD',text.casefold()) if not unicodedata.combining(c)))


def complete_person_name(value):
    text=re.sub(r'^(?:(?:Dr\.-Ing\.|Dr\.|Prof\.|Herr|Frau)\s*)+', '',str(value or '').strip(),flags=re.I)
    tokens=text.split()
    return len(tokens)>=2 and not any(re.fullmatch(r'[A-ZÄÖÜ]\.?',token) for token in tokens)


def source_people(label, adjudications=()):
    people=[]
    for value in label.get('people') or []:
        priority=value.get('expected_tier',value.get('suggested_priority',value.get('priority')))
        # Frozen policy adjudication: bare legal representation never proves P1.
        # Keep the named source person, literal role and original label intact.
        roles=value.get('actual_roles') or [value.get('actual_published_role') or value.get('actual_role') or '']
        for adjudication in adjudications:
            if adjudication.get('case')==label['case'] and name_key(adjudication.get('name'))==name_key(value['name']):
                priority=adjudication.get('adjudicated_priority')
        people.append({'name':value['name'],'key':name_key(value['name']),
            'source_roles':roles,'manual_priority':priority if priority in ('P1','P2','P3') else None,
            'complete_name':complete_person_name(value['name']),
            'published_individual_email':value.get('individual_email',value.get('published_individual_business_email',value.get('published_individual_email'))),
            'source_observation':value})
    for name in label.get('named_team_without_role_proof') or []:
        people.append({'name':name,'key':name_key(name),'source_roles':[],
                       'manual_priority':None,'complete_name':complete_person_name(name),'published_individual_email':None,'source_observation':{'name':name}})
    return people


def compare_claims(label, people, data, adjudications=()):
    sources=source_people(label,adjudications)
    by_name={p['key']:p for p in sources}
    claimed=[]
    for person in people:
        source=by_name.get(name_key(person.get('name')))
        email=person.get('email') if person.get('email_classification')=='publicly_attributed_work_email' else None
        expected_email=source.get('published_individual_email') if source else None
        claimed.append({'name':person.get('name'),'actual_title':person.get('title'),
            'priority':person.get('priority'),'is_decision_maker':person.get('is_decision_maker') is True,
            'is_relevant_decision_maker':person.get('is_relevant_decision_maker') is True,
            'name_source_label':'supported' if source else 'not_matched_requires_manual_review',
            'source_roles':source['source_roles'] if source else [],
            'manual_priority':source['manual_priority'] if source else None,
            'tier_comparison':'same' if source and source['manual_priority']==person.get('priority') else 'review_boundary_or_missing_source',
            'asserted_published_email':email,
            'email_source_label':'supported' if email and isinstance(expected_email,str) and email.casefold()==expected_email.casefold()
                else 'not_asserted' if not email else 'requires_manual_source_card_review',
            'person_source_url':person.get('person_source_url'),'email_source_url':person.get('email_source_url'),
            'actual_role_evidence':person.get('evidence') or []})
    observed={name_key(p.get('name')) for p in people}
    expected=[p for p in sources if p['manual_priority'] and p['complete_name']]
    return {'company_legal_name':data.get('legal_name'),'source_legal_name':label.get('legal_entity',label.get('legal_name')),
        'company_legal_form':data.get('legal_form'),'source_legal_form':label.get('legal_form'),
        'outcome':data.get('outcome'),'geographic_match':data.get('geographic_match'),
        'geographic_conflicts':data.get('geographic_conflicts'),'reasons':data.get('reasons'),
        'locations':data.get('locations'),'registered_address':data.get('registered_address'),'profiles':data.get('profiles'),
        'conflicts':data.get('conflicts') or [],'claimed_people':claimed,
        'expected_complete_priority_people':len(expected),
        'expected_priority_people_captured_as_named_people':sum(p['key'] in observed for p in expected),
        'missing_expected_priority_people':[p['source_observation'] for p in expected if p['key'] not in observed],
        'counts':{'claimed_people':len(claimed),'source_supported_names':sum(p['name_source_label']=='supported' for p in claimed),
            'claimed_decision_makers':sum(p['is_decision_maker'] for p in claimed),
            'claimed_relevant_decision_makers':sum(p['is_relevant_decision_maker'] for p in claimed),
            'asserted_published_email_associations':sum(bool(p['asserted_published_email']) for p in claimed),
            'automatically_matched_source_email_associations':sum(p['email_source_label']=='supported' for p in claimed)}}


def select_corrected_snapshot(original, candidates):
    contributors=set(original.get('candidate_ids') or [])
    return [row for row in candidates if contributors.intersection(row['data'].get('candidate_ids') or [])]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit',default='/audit')
    parser.add_argument('--correction-map',default='correction-map.json')
    parser.add_argument('--output',default='national-manual-paired-comparison.json')
    args=parser.parse_args();root=Path(args.audit)
    destination=root/args.output
    if destination.exists():raise ValueError('Frozen paired comparison already exists; never overwrite it.')
    mapping=load(root/args.correction_map)
    if mapping.get('status')!='complete' or mapping.get('new_network_requests')!=0:
        raise ValueError('A complete zero-network correction map is required.')
    base=load(root/'national-manual-selection.json')
    original25=load(root/'national-manual-observed-extraction.json')
    supplement=load(root/'national-geography-supplement-selection.json')
    labels25=[*load(root/'national-manual-source-labels-01-13.json')['cases'],
              *load(root/'national-manual-source-labels-14-25.json')['cases']]
    labels8=load(root/'national-geography-supplement-source-labels.json')['cases']
    adjudication=root/'national-geography-supplement-policy-adjudication.json'
    if not adjudication.exists():raise ValueError('Held-out bare-representation policy adjudication is required.')
    policy=load(adjudication)
    if policy.get('frozen_source_labels_sha256')!=file_hash(root/'national-geography-supplement-source-labels.json'):
        raise ValueError('Source/policy adjudication does not identify unchanged held-out labels.')
    if original25.get('selection_sha256')!=base['selected_sha256']:
        raise ValueError('Original version6 observations do not identify the frozen base selection.')
    base_policy_path=root/'national-manual-policy-adjudication-14-25.json'
    base_policy=load(base_policy_path)
    if base_policy.get('frozen_label_sha256')!=file_hash(root/'national-manual-source-labels-14-25.json'):
        raise ValueError('Base policy adjudication does not identify unchanged source labels.')
    from sqlalchemy import select,text
    from app.config import settings
    from app.db import DB,Run,Snapshot
    from app.decision_makers import decision_makers_for
    if settings.app_origin!='http://localhost:3105':raise ValueError('Read-only benchmark clone only.')
    groups={'base25':{'cases':[]},'heldout8':{'cases':[]}}
    before25={r['snapshot_id']:r for r in original25['rows']}
    with DB() as db:
        db.execute(text('SET TRANSACTION READ ONLY'))
        after_cache={}
        for group,selection,labels in [('base25',base['selected'],labels25),('heldout8',supplement['selected'],labels8)]:
            if len(selection)!=len(labels):raise ValueError('Every frozen selected case must have a source-review label.')
            policies=[policy] if group=='heldout8' else [*base_policy.get('exclude_from_complete_decision_maker_recall',[]),*base_policy.get('tier_adjudications',[])]
            for number,(selected,label) in enumerate(zip(selection,labels),1):
                if label['case']!=number:raise ValueError('Frozen source labels and case order disagree.')
                original=db.get(Snapshot,selected['snapshot_id'])
                if not original or original.run_id!=selected['run_id']:raise ValueError('Original frozen snapshot missing.')
                linked=mapping['runs'].get(original.run_id)
                if not linked:raise ValueError('Correction map omits a sampled source run.')
                corrected_run=linked['correction_run_id']
                run=db.get(Run,corrected_run)
                if not run or run.config.get('national_correction_of')!=original.run_id:raise ValueError('Incorrect correction-run relationship.')
                if corrected_run not in after_cache:
                    after_cache[corrected_run]=[{'id':s.id,'company_id':s.company_id,'data':s.data}
                        for s in db.scalars(select(Snapshot).where(Snapshot.run_id==corrected_run))]
                matched=select_corrected_snapshot(original.data,after_cache[corrected_run])
                if group=='base25':
                    recorded=before25[original.id];before_data=recorded['data'];before_people=recorded['canonical_people']
                    before_basis='Frozen version6 canonical observations captured after source-first labels.'
                else:
                    before_data=original.data;before_people=original.data.get('decision_makers')
                    if not isinstance(before_people,list):raise ValueError('Held-out original materialized version6 people are missing; never recompute old results with new code.')
                    before_basis='Original frozen version6 snapshot materialized people; read only after held-out source labels were frozen.'
                result={'case':number,'state':selected['state'],'municipality':selected['municipality'],
                    'original_snapshot_id':original.id,'original_company_id':original.company_id,'original_run_id':original.run_id,
                    'before_basis':before_basis,'before':compare_claims(label,before_people,before_data,policies),
                    'corrected_run_id':corrected_run,'corrected_matches':len(matched)}
                if len(matched)==1:
                    after=matched[0];people=decision_makers_for(after['data'],after['company_id'])
                    result.update(corrected_snapshot_id=after['id'],corrected_company_id=after['company_id'],
                        after=compare_claims(label,people,after['data'],policies))
                else:result['after_unavailable_reason']='No unique source-contributor correspondence; no fuzzy company/domain substitution.'
                groups[group]['cases'].append(result)
        db.rollback()
    for value in groups.values():
        value['summary']={}
        for phase in ('before','after'):
            total=Counter()
            for case in value['cases']:
                if phase in case:
                    total.update(case[phase]['counts'])
                    total['expected_complete_priority_people']+=case[phase]['expected_complete_priority_people']
                    total['expected_priority_people_captured_as_named_people']+=case[phase]['expected_priority_people_captured_as_named_people']
            value['summary'][phase]=dict(total)
    report={'source_first_paired_review':True,'read_only_database':True,'database_mutations':0,'new_network_requests':0,
        'new_investigations':0,'base_and_heldout_denominators_separate':True,
        'interpretation':'Name/source-email literal matches are descriptive checks. Unmatched role/tier/email cases require manual adjudication, not automatic false-positive grading. No registry/mailbox verification.',
        'correction_map_sha256':file_hash(root/args.correction_map),
        'label_hashes':{name:file_hash(root/name) for name in ('national-manual-source-labels-01-13.json',
            'national-manual-source-labels-14-25.json','national-geography-supplement-source-labels.json',
            'national-geography-supplement-policy-adjudication.json','national-manual-policy-adjudication-14-25.json')},'cohorts':groups}
    with destination.open('x',encoding='utf-8') as output:json.dump(report,output,ensure_ascii=False,indent=2)
    print(json.dumps({name:group['summary'] for name,group in groups.items()},ensure_ascii=False))


if __name__=='__main__':main()
