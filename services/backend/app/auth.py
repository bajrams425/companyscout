import hashlib
import hmac
import secrets
from datetime import timedelta
from argon2 import PasswordHasher
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session as OrmSession
from .db import Session, User, get_db, now

hasher = PasswordHasher()


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def authenticate(request: Request, db: OrmSession = Depends(get_db)):
    token = request.cookies.get('scout_session', '')
    session = db.get(Session, digest(token)) if token else None
    if not session or session.expires < now():
        raise HTTPException(401, 'Please sign in.')
    if request.method not in ('GET', 'HEAD', 'OPTIONS'):
        if not hmac.compare_digest(request.headers.get('x-csrf-token', ''), session.csrf):
            raise HTTPException(403, 'Invalid CSRF token. Reload and try again.')
    return db.get(User, session.user_id), session


def new_session(db, user):
    token = secrets.token_urlsafe(40)
    session = Session(id=digest(token), user_id=user.id, csrf=secrets.token_urlsafe(32), expires=now() + timedelta(hours=12))
    db.add(session)
    db.commit()
    return token, session
