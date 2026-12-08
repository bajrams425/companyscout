"""Build an isolated audit projection from genuine frozen/fresh pipeline facts.

The production DB and original snapshot JSON are never modified. Fresh facts
are linked only by exact legal identity or corroborating explicit name,
registration and website evidence, with missing identity fields left unknown.
"""
import copy
import json
import re
from pathlib import Path
from urllib.parse import urlsplit
from app.extraction import folding

ROOT=Path('/audit')


def host(value):
    return (urlsplit(value or '').hostname or '').lower().removeprefix('www.')


def continuity(old,new,assessment):
    name_key=lambda value:re.sub(r'[^\w]','',folding(value or ''))
    identifiers_consistent=all(not old.get(k) or not new.get(k) or folding(str(old[k]))==folding(str(new[k])) for k in ('legal_form','register_type','register_number','register_court'))
    explicit_name_consistent=bool(old.get('legal_name') and new.get('legal_name') and name_key(old['legal_name'])==name_key(new['legal_name']))
    # A fallback key may just be a discovery source ID, not a legal identifier.
    # It never overrides changed identity facts at the same discovery record.
    if assessment['exact_identity_key_match'] and explicit_name_consistent and identifiers_consistent and host(old.get('website'))==host(new.get('website')):
        return {'status':'exact_identity_key_with_consistent_published_name','review_required':False}
    same_name=bool(old.get('legal_name') and new.get('legal_name') and folding(old['legal_name'])==folding(new['legal_name']))
    registration=all(old.get(k) and new.get(k) and str(old[k]).replace(' ','')==str(new[k]).replace(' ','') for k in ('register_type','register_number'))
    courts=not old.get('register_court') or not new.get('register_court') or folding(old['register_court'])==folding(new['register_court'])
    if same_name and registration and courts and identifiers_consistent and host(old.get('website'))==host(new.get('website')):
        return {'status':'corroborated_name_registration_website','review_required':True,
                'reason':'Name and published registration type/number match at the same website; identity-key change reflects missing fields. Unknown court/address are not inferred. Human verification remains appropriate.'}
    # The identical retained legal-notice URL republishes the same legal name.
    # Punctuation is not a new legal identity; absent old registration data is
    # not filled in. Any actual contradictory legal identifiers refuse linking.
    same_name=explicit_name_consistent
    legal_urls=set(old.get('legal_notice_urls') or []) & set(new.get('legal_notice_urls') or [])
    if same_name and legal_urls and identifiers_consistent and host(old.get('website'))==host(new.get('website')):
        return {'status':'same_published_legal_name_and_retained_legal_notice','review_required':True,
                'reason':'Same explicit legal name (punctuation normalized), website and retained legal-notice URL; no contradictory published registration identifiers. Identity-key changed after extraction corrections. Preserve fresh conflicts and original data separately; human verification remains appropriate.'}
    return {'status':'unresolved_identity_link','review_required':True,
            'reason':'Fresh source identity could not be conservatively linked to the selected legal company; fresh people are not assigned to it.'}


def main():
    frozen=json.loads((ROOT/'frozen-data.json').read_text())['companies']
    fresh={r['company_id']:r for r in json.loads((ROOT/'fresh-assessments.json').read_text())['companies']}
    rows=[]
    for row in frozen:
        data=copy.deepcopy(row['data']);mode='retained_snapshot';link=None
        assessment=fresh.get(row['company_id'])
        if assessment:
            link=continuity(data,assessment['data'],assessment)
            if link['status']!='unresolved_identity_link' and assessment['crawl'].get('pages',0):
                data=copy.deepcopy(assessment['data']);mode='bounded_current_capture'
            else:mode='historical_retained_identity_review'
        rows.append({**{k:row[k] for k in ('company_id','city','snapshot_id','source_run_id','name','website')},
                     'outcome':data.get('outcome','needs_review'),'data':data,'source_mode':mode,'identity_link':link})
    result={'selection_sha256':json.loads((ROOT/'selection.json').read_text())['selection_sha256'],
       'method':'Unchanged per-company production qualification; separate immutable historical baseline; no manual contact facts injected.',
       'companies':rows}
    (ROOT/'cohort-current-data.json').write_text(json.dumps(result,indent=2,ensure_ascii=False))
    print(json.dumps({'companies':len(rows),'current_capture':sum(r['source_mode']=='bounded_current_capture' for r in rows),
      'retained_only':sum(r['source_mode']=='retained_snapshot' for r in rows),'identity_link_review':sum(bool((r['identity_link'] or {}).get('review_required')) for r in rows),
      'outcomes':{name:sum(r['outcome']==name for r in rows) for name in ('qualified','needs_review','excluded')}},indent=2))


if __name__=='__main__':main()
