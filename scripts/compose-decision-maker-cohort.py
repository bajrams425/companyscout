"""Conservative audit projection from actual extraction on saved originals.

The original snapshots, prior audit and production data stay unchanged. A failed
identity link becomes review under existing production qualification; it never
assigns another entity's new people to the selected old record.
"""
import copy,json,runpy
from pathlib import Path
from collections import Counter
from app.qualification import finalize
from app.decision_makers import annotate_decision_makers

ROOT=Path('/audit')


def main():
    module=runpy.run_path('/scripts/audit-decision-maker-discovery.py')
    source_hashes=module['source_hashes'];read_people=module['person_rows']
    primary=json.loads((ROOT/'cohort-current-data.json').read_text())
    primary_people=json.loads((ROOT/'expanded-contacts.json').read_text())
    additional=json.loads((ROOT/'additional-retained-assessments.json').read_text())
    assert primary['source_hashes']==additional['source_hashes']==source_hashes(),'Replay artifacts must match the same frozen source'
    assert not any(r['source_mode'].startswith('additional_') for r in primary['companies']),'Run primary replay before composing; do not compose twice'
    (ROOT/'cohort-primary-data.json').write_text(json.dumps(primary,indent=2,ensure_ascii=False))
    (ROOT/'expanded-primary-contacts.json').write_text(json.dumps(primary_people,indent=2,ensure_ascii=False))
    config=json.loads((ROOT/'selection.json').read_text())['source_runs']
    candidates={r['company_id']:r['candidate'] for r in json.loads((ROOT/'candidate-resolution.json').read_text())}
    assessments={r['company_id']:r for r in additional['companies']}
    rows=[];people=[];decisions=[]
    for row in primary['companies']:
        row=copy.deepcopy(row);extra=assessments.get(row['company_id'])
        if extra and extra.get('identity_link'):
            link=extra['identity_link'];prior_link=row.get('identity_link')
            if link['status']!='unresolved_identity_link':
                row['data']=copy.deepcopy(extra['data']);row['source_mode']='additional_retained_originals'
                row['identity_link']=prior_link if prior_link and prior_link.get('review_required') else copy.deepcopy(link)
                action='independently_extracted_same_legal_identity'
            else:
                # Keep historical identity/person facts as historical claims,
                # with an explicit conflicting-identity gate. New entity facts
                # and new people are not merged into this company ID.
                data=copy.deepcopy(row['data'])
                conflict={'field':'company_identity','context':'Additional saved-source extraction cannot be conservatively linked to this historical legal company. Historical facts retained for human review; new person facts are withheld.',
                          'historical_legal_name':data.get('legal_name'),'observed_legal_name':extra['data'].get('legal_name'),
                          'source_urls':extra['data'].get('legal_notice_urls') or [],'method':'Derived identity-link review; no independent registry verification'}
                if conflict['source_urls']:conflict['url']=conflict['source_urls'][0]
                if conflict not in data.setdefault('conflicts',[]):data['conflicts'].append(conflict)
                current=config[row['source_run_id']]['filters'];candidate=candidates[row['company_id']]
                row['data']=finalize(data,candidate['data'],current['profiles'],current['legal_forms'],current)
                assert row['data']['outcome']=='needs_review'
                row['source_mode']='additional_identity_link_review';row['identity_link']=copy.deepcopy(link)
                action='new_identity_facts_not_assigned_historical_record_requires_review'
            row['data']['decision_source_audit']={'source_mode':row['source_mode'],'original_capture_sha256':extra['capture']['original_sha256'],
               'identity_link':row['identity_link'],'public_network_requests':0,'new_people_merged':action=='independently_extracted_same_legal_identity'}
            decisions.append({'company_id':row['company_id'],'name':row['name'],'action':action,'identity_link':row['identity_link']})
        annotate_decision_makers(row['data'],row['company_id'])
        row['outcome']=row['data']['outcome'];rows.append(row)
        people.append({**read_people(row,row['data']),'source_mode':row['source_mode'],'identity_link':row.get('identity_link')})
    base={k:v for k,v in primary.items() if k!='companies'}
    base['method']='Exact60 selected records; primary same62-page comparison plus all additional saved originals. Independent legal-identity links only; failed links reviewed through unchanged production qualification. No manual contact facts or new website requests.'
    (ROOT/'cohort-current-data.json').write_text(json.dumps({**base,'companies':rows},indent=2,ensure_ascii=False))
    (ROOT/'expanded-contacts.json').write_text(json.dumps({**base,'companies':people},indent=2,ensure_ascii=False))
    (ROOT/'retained-source-composition.json').write_text(json.dumps({'decisions':decisions,'source_hashes':source_hashes(),'public_network_requests':0,
      'outcomes':dict(Counter(r['outcome'] for r in rows)),'source_modes':dict(Counter(r['source_mode'] for r in rows))},indent=2,ensure_ascii=False))
    print(json.dumps({'companies':len(rows),'people':sum(len(r['people']) for r in people),'outcomes':dict(Counter(r['outcome'] for r in rows)),
      'source_modes':dict(Counter(r['source_mode'] for r in rows)),'public_network_requests':0},indent=2))


if __name__=='__main__':main()
