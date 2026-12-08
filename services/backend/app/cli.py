import argparse
import getpass
import json
from datetime import timedelta
from sqlalchemy import select, delete
from .db import DB, User, Profile, Export, Session, now
from .auth import hasher
from .config import settings

DEFAULTS=[
    ('Business & management consulting',['Unternehmensberatung','Managementberatung','business consulting','management consulting','Strategieberatung'],['Personalvermittlung'],['business_consulting']),
    ('IT consulting',['IT-Beratung','IT Beratung','IT consulting','IT-Consulting','Softwareberatung','Digitalisierungsberatung'],[],['it_consultant']),
    ('Marketing consulting',['Marketingberatung','Marketing consulting','Marketing-Beratung'],[],['b2b_marketing_consultant']),
    ('Marketing agencies & services',['Marketingagentur','Marketing-Agentur','Werbeagentur','marketing agency','advertising agency','Marketingberatung','marketing consulting','Online-Marketing','online marketing','digital marketing','Suchmaschinenoptimierung','SEO','CorporateDesign'],[],['marketing_agency','advertising_agency','internet_marketing_service','b2b_marketing_consultant']),
    ('Process automation & IT consulting',['Prozessautomatisierung','process automation','workflow automation','Automatisierungsberatung','Digitalisierungsberatung','IT-Beratung','IT Beratung','IT consulting','IT-Consulting','Softwareberatung'],[],['automation_service','it_consultant']),
    ('Industrial & engineering consulting',['Industrieberatung','Ingenieurberatung','engineering consulting','industrial consulting','technische Beratung'],[],['manufacturing_and_industrial_consultant']),
]


def seed_profiles():
    from .sources import taxonomy,validate_taxonomy
    ref=taxonomy()
    with DB() as db:
        for name,keywords,exclusions,keys in DEFAULTS:
            validate_taxonomy(keys,ref)
            if not db.scalar(select(Profile).where(Profile.name==name)):
                db.add(Profile(name=name,config={'keywords':keywords,'exclusions':exclusions,'taxonomy':keys,'taxonomy_reference':{'url':ref['url'],'sha256':ref['sha256']}}))
        db.commit()


def cleanup():
    import tempfile,shutil,time
    parent=__import__('pathlib').Path(tempfile.gettempdir()).resolve()
    for p in parent.glob('scout-*'):
        resolved=p.resolve()
        if resolved.parent==parent and p.is_dir() and not p.is_symlink() and time.time()-p.stat().st_mtime>settings.run_seconds+600:
            shutil.rmtree(resolved)
    for folder,days in [('extracts',settings.cache_days),('exports',settings.export_days)]:
        path=settings.data_dir/folder
        if path.exists():
            for p in path.iterdir():
                if p.is_file() and p.stat().st_mtime<(now()-timedelta(days=days)).timestamp(): p.unlink()
    with DB() as db:
        db.execute(delete(Session).where(Session.expires<now()))
        for e in db.scalars(select(Export).where(Export.created<now()-timedelta(days=settings.export_days))): e.valid=False
        db.commit()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('command',choices=['create-admin','bootstrap-geography','seed-profiles','recover','cleanup'])
    parser.add_argument('--username',default='admin')
    args=parser.parse_args()
    if args.command=='create-admin':
        password=getpass.getpass('New password (minimum 12 characters): ')
        if len(password)<12: raise SystemExit('Use at least 12 characters.')
        if password!=getpass.getpass('Repeat password: '): raise SystemExit('Passwords differ.')
        with DB() as db:
            if db.scalar(select(User).where(User.username==args.username)): raise SystemExit('User exists; no password changed.')
            db.add(User(username=args.username,password_hash=hasher.hash(password)));db.commit()
        print('Admin created.')
    elif args.command=='bootstrap-geography':
        from .geography import import_bkg
        print(json.dumps(import_bkg(),ensure_ascii=False))
    elif args.command=='seed-profiles': seed_profiles();print('Profiles validated and saved.')
    elif args.command=='recover':
        from .jobs import recover
        recover();print('Stale runs marked interrupted; queued transport reconciled.')
    elif args.command=='cleanup': cleanup();print('Expired caches, exports and sessions removed.')


if __name__=='__main__': main()
