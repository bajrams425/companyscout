"""Preserve contradictory company publications; never choose a legal name by brand."""
import re
import unicodedata


def claim_key(value,field):
    value=''.join(c for c in unicodedata.normalize('NFKD',str(value).casefold()) if not unicodedata.combining(c)).replace('ß','ss')
    if field=='registered_address':
        value=re.sub(r'strasse\b|str\.', 'str',value)
        value=re.sub(r'\b(?:deutschland|germany|de)\b|\bd[ -](?=\d{5})','',value)
    return re.sub(r'[^a-z0-9]','',value)


def reconcile_claims(data):
    for field,key in [('legal_name','published_legal_names'),('registered_address','published_legal_addresses')]:
        claims=[dict(c) for c in data.get(key,[])]
        for proof in data.get('evidence',[]):
            if proof.get('field')==field and isinstance(proof.get('value'),str) and proof.get('url','').startswith(('http://','https://')):
                item={'value':proof['value'],'url':proof['url'],'retrieved':proof.get('retrieved')}
                if item not in claims:claims.append(item)
        data[key]=claims
        corrections=list(data.get('legal_name_structure_corrections',[]))
        if field=='legal_name':
            # Retain a previously established parse correction across later
            # company merges. Its exact dated corrected proof is still
            # required below; an uncorroborated flag cannot hide a conflict.
            for claim in claims:
                marker=claim.get('superseded_extraction_claim') or {}
                if marker.get('method')!='explicit standalone legal-provider label adjacent to legal name':continue
                for label in ('Anbieter','Diensteanbieter','Dienstanbieter'):
                    if claim_key(claim.get('value'),field)!=claim_key(label+' '+marker.get('corrected_value',''),field):continue
                    corrections.append({'label':label,'legal_name':marker.get('corrected_value'),
                        'url':marker.get('source_url'),'retrieved':marker.get('retrieved'),'method':marker['method'],
                        'source_structure':'separate_provider_label_and_legal_name'})
        active=[];superseded=[]
        for claim in claims:
            correction=None
            if field=='legal_name':
                correction=next((c for c in corrections if
                    c.get('source_structure')=='separate_provider_label_and_legal_name'
                    and c.get('label','').casefold() in ('anbieter','diensteanbieter','dienstanbieter')
                    and c.get('url')==claim.get('url') and c.get('retrieved') and c.get('retrieved')==claim.get('retrieved')
                    and claim_key(claim.get('value'),field)==claim_key(c['label']+' '+c.get('legal_name',''),field)
                    and any(proof.get('field')=='legal_name' and proof.get('value')==c.get('legal_name')
                            and proof.get('url')==c['url'] and proof.get('retrieved')==c['retrieved']
                            for proof in data.get('evidence',[]))),None)
            if correction:
                # Preserve the historical computed value and exact evidence.
                # Same-capture DOM structure proves this was a provider label,
                # not a different published legal name or an implicit rename.
                claim['superseded_extraction_claim']={'reason':'Provider section heading was included in a computed legal name.',
                    'corrected_value':correction['legal_name'],'source_url':correction['url'],
                    'retrieved':correction['retrieved'],'method':correction['method']}
                superseded.append(claim)
            else:active.append(claim)
        if len({claim_key(c['value'],field) for c in active})<2:
            if superseded:
                data.setdefault('conflicts',[])[:]=[c for c in data.get('conflicts',[]) if not(c.get('field')==field and c.get('method')=='published claim comparison')]
            continue
        names=list(dict.fromkeys(c['value'] for c in active))
        conflict={'field':field,'context':'Conflicting published '+field.replace('_',' ')+' claims: '+' / '.join(names)+'. Sources require review; no value was silently selected.', 'claims':active,'method':'published claim comparison'}
        conflicts=data.setdefault('conflicts',[])
        conflicts[:]=[c for c in conflicts if not (c.get('field')==field and c.get('method')=='published claim comparison')]
        conflicts.append(conflict)
        data[field]=None
        if field=='legal_name':
            if data.get('identity_match') and data.get('rank') is not None:data['rank']=max(0,data['rank']-500)
            data['identity_match']=False
            data['ranking_reasons']=[r for r in data.get('ranking_reasons',[]) if 'identity' not in r.lower()]
        if data.get('outcome') in ('qualified','needs_review'):
            data['outcome']='needs_review'
            data['reasons']=list(dict.fromkeys(data.get('reasons',[])+[conflict['context']]))
    return data
