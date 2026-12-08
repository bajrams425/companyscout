import hashlib
import hmac
import json
from sqlalchemy import select, text
from .config import settings
from .db import Suppression, Snapshot, Company, Export, Candidate, Run, ManualCheck
from .quality import phone_key


def fingerprint(value):
    if len(settings.session_secret)<32:
        raise RuntimeError('SESSION_SECRET must contain at least 32 random characters.')
    return hmac.new(settings.session_secret.encode(), value.strip().lower().encode(), hashlib.sha256).hexdigest()


def privacy_lock(db):
    db.execute(text('SELECT pg_advisory_xact_lock(74219)'))


def suppressed(db):
    return {s.fingerprint for s in db.scalars(select(Suppression)).all()}


def scrub(data, fingerprints):
    data=json.loads(json.dumps(data))
    values=[]
    # Earlier URI contacts may have been suppressed using their literal
    # encoded notation. Preserve that protection after decoding/format changes.
    from urllib.parse import unquote,quote
    contact_aliases={}
    canonical=lambda value,kind:phone_key(value) if kind=='phone' else unquote(value).strip().casefold()
    for entry in data.get('evidence',[]):
        value=entry.get('value')
        if isinstance(value,dict) and value.get('kind') in ('phone','email') and value.get('published_uri_value'):
            contact_aliases.setdefault((value['kind'],canonical(value['value'],value['kind'])),[]).append(value['published_uri_value'])
    def removed(value,kind='email'):
        if not isinstance(value,str):return False
        return fingerprint(value) in fingerprints or (kind=='phone' and fingerprint(phone_key(value)) in fingerprints) or any(fingerprint(v) in fingerprints for v in contact_aliases.get((kind,canonical(value,kind)),[]))
    # New named-contact records carry candidates and supporting snippets in
    # addition to the legacy scalar fields. Find suppressed literal values in
    # all representations before stripping their proofs and rebuilding the DTO.
    import re
    from .decision_makers import EMAIL
    def find_values(obj):
        if isinstance(obj,str):
            text_value=unquote(obj)
            # Use the extraction token boundaries so Unicode mailbox names are
            # handled as a whole, rather than matching an ASCII-only suffix.
            for match in EMAIL.finditer(text_value):
                if removed(match.group()):values.append(match.group())
            for match in re.finditer(r'(?:\+|00)?\d[\d ()/.\-‐‑‒–—]{5,40}\d',text_value):
                if removed(match.group(),'phone'):values.append(match.group())
        elif isinstance(obj,list):
            for item in obj:find_values(item)
        elif isinstance(obj,dict):
            # Ambiguous candidates need not have a scalar contact or an
            # accepted email token. Retain the suppressed literal before the
            # candidate list is stripped, so its context/proofs are removed too.
            for key,kind in [('email_candidates','email'),('phone_candidates','phone')]:
                candidates=obj.get(key,[])
                if isinstance(candidates,list):
                    values.extend(v for v in candidates if removed(v,kind))
            for item in obj.values():find_values(item)
    find_values(data)
    for c in data.get('contacts',[]):
        if removed(c['value'],c['kind']): values.append(c['value'])
    data['contacts']=[c for c in data.get('contacts',[]) if not removed(c['value'],c['kind'])]
    for r in data.get('roles',[]):
        for key in ('email','phone'):
            if r.get(key) and removed(r[key],key):
                values.append(r[key]); r[key]=None
    def contains_removed(e):
        text_value=json.dumps(e,ensure_ascii=False).lower()
        value=e.get('value')
        if isinstance(value,dict) and value.get('kind')=='phone' and removed(value['value'],'phone'):return True
        if e.get('field')=='roles.phone' and isinstance(value,str) and removed(value,'phone'):return True
        import re
        from urllib.parse import unquote
        text_value=unquote(text_value)
        if any(fingerprint(phone_key(m.group())) in fingerprints for m in re.finditer(r'(?:\+|00)?\d[\d ()/.\-‐‑‒–—]{5,40}\d',text_value)):
            return True
        return any(v.lower() in text_value for v in values)
    data['evidence']=[e for e in data.get('evidence',[]) if not contains_removed(e)]
    data['conflicts']=[e for e in data.get('conflicts',[]) if not contains_removed(e)]
    for role in data.get('roles',[]):
        for key,kind in [('email_candidates','email'),('phone_candidates','phone')]:
            if key in role:role[key]=[v for v in role[key] if not removed(v,kind)]
        for key in ('contact_evidence','attribution_conflicts'):
            if key in role:role[key]=[e for e in role[key] if not contains_removed(e)]
    def redact(obj):
        if isinstance(obj,str):
            for value in set(values):
                pattern=r'(?<![\w.+-])'+re.escape(value)+r'(?![\w.-])'
                obj=re.sub(pattern,'[suppressed contact]',obj,flags=re.I)
                obj=re.sub(re.escape(quote(value,safe='')),'[suppressed contact]',obj,flags=re.I)
            return obj
        if isinstance(obj,list):return [redact(v) for v in obj]
        if isinstance(obj,dict):return {k:redact(v) for k,v in obj.items()}
        return obj
    previous_id=next((p.get('company_id') for p in data.get('decision_makers',[]) if isinstance(p,dict) and p.get('company_id')),None)
    data=redact(data)
    from .decision_makers import annotate_decision_makers
    annotate_decision_makers(data,previous_id)
    return data


def suppress_company(db, company, actor):
    privacy_lock(db)
    from .outreach import suppress_operational
    suppress_operational(db,company.id)
    for v in [company.identity_key]+company.data.get('candidate_ids',[]):
        fp=fingerprint(v)
        if not db.scalar(select(Suppression).where(Suppression.fingerprint==fp)):
            db.add(Suppression(kind='company',fingerprint=fp,actor_id=actor))
    company.suppressed=True
    ids=company.data.get('candidate_ids',[])
    company.data={'suppressed':True}
    for snap in db.scalars(select(Snapshot).where(Snapshot.company_id==company.id)):
        snap.data={'suppressed':True}; snap.outcome='suppressed'; snap.rank=0
    from .candidates import source_ids
    for c in db.scalars(select(Candidate)):
        if c.status!='suppressed' and set(ids).intersection(source_ids(c.data)):
            c.data={'suppressed':True}; c.status='suppressed'
    for check in db.scalars(select(ManualCheck).where(ManualCheck.company_id==company.id)):
        check.data={'claim':check.data.get('claim'),'state':check.data.get('state'),'redacted_after_suppression':True}
    invalidate_exports(db)


def suppress_contact(db, company, value, actor):
    privacy_lock(db)
    versions=[company.data]+[s.data for s in db.scalars(select(Snapshot).where(Snapshot.company_id==company.id,Snapshot.outcome!='suppressed'))]
    known={c['value'] for d in versions for c in d.get('contacts',[])} | {r[k] for d in versions for r in d.get('roles',[]) for k in ('email','phone') if r.get(k)}
    known|={v for d in versions for r in d.get('roles',[]) for key in ('email_candidates','phone_candidates') for v in r.get(key,[])}
    if value not in known: raise ValueError('Select a published contact value belonging to this company.')
    if '@' in value:
        from .outreach import suppress_operational
        suppress_operational(db,company.id,value)
    is_phone=any(c['kind']=='phone' and c['value']==value for d in versions for c in d.get('contacts',[])) or any(r.get('phone')==value for d in versions for r in d.get('roles',[]))
    for variant in set([value,phone_key(value)] if is_phone else [value]):
        fp=fingerprint(variant)
        if not db.scalar(select(Suppression).where(Suppression.fingerprint==fp)):
            db.add(Suppression(kind='contact',fingerprint=fp,actor_id=actor))
    db.flush()
    fps=suppressed(db)
    for c in db.scalars(select(Company).where(Company.suppressed==False)):
        c.data=scrub(c.data,fps)
    for snap in db.scalars(select(Snapshot).where(Snapshot.outcome!='suppressed')):
        snap.data=scrub(snap.data,fps)
    import re
    def redact_annotation(obj):
        if isinstance(obj,str):
            text=re.sub(re.escape(value),'[suppressed contact]',obj,flags=re.I)
            if is_phone:
                for pattern in (r'(?:\+|00|%2[Bb])(?:\d|%[0-9A-Fa-f]{2}|[ ()/.\-‐‑‒–—]){5,80}\d',r'(?:\+|00)?\d[\d ()/.\-‐‑‒–—]{5,40}\d'):
                    text=re.sub(pattern,lambda m:'[suppressed contact]' if fingerprint(phone_key(m.group())) in fps else m.group(),text)
            return text
        if isinstance(obj,list):return [redact_annotation(x) for x in obj]
        if isinstance(obj,dict):return {k:redact_annotation(v) for k,v in obj.items()}
        return obj
    for check in db.scalars(select(ManualCheck)):
        check.data=redact_annotation(check.data)
    # Overture raw emails/phones are not displayed, but must also be removed.
    for c in db.scalars(select(Candidate)):
        raw=json.loads(json.dumps(c.data))
        def redact_raw(record):
            for k in ('emails','phones'):
                record[k]=[v for v in record.get(k,[]) or [] if fingerprint(v) not in fps and not (k=='phones' and fingerprint(phone_key(v)) in fps)]
            for child in record.get('discovery_records',[]):redact_raw(child)
        redact_raw(raw)
        c.data=redact_annotation(raw)
    invalidate_exports(db)


def invalidate_exports(db):
    # Candidate extract caches may contain removed provider contacts. Recreate them
    # through the normal suppression policy instead of retaining stale payloads.
    extract_dir=settings.data_dir/'extracts'
    if extract_dir.exists():
        for p in extract_dir.glob('*.json'): p.unlink(missing_ok=True)
    # A normal continuation may invalidate a workbook while retaining its bytes
    # for audit. Explicit privacy removal must also erase those historical files.
    # Only delete owned workbooks inside the configured data directory; malformed
    # IDs or links must never turn a privacy action into an unrelated file delete.
    export_dir=settings.data_dir/'exports'
    owned_dir=export_dir.resolve().parent==settings.data_dir.resolve()
    for export in db.scalars(select(Export)):
        export.valid=False
        path=export_dir/f'{export.id}.xlsx'
        if owned_dir and path.resolve().parent==export_dir.resolve():
            path.unlink(missing_ok=True)
