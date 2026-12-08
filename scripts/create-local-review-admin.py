"""Create an ephemeral review account, reading its random password from stdin.

For automated validation only. Normal administrators should use app.cli create-admin.
No default credentials; existing users are never changed.
"""
import json
import sys
sys.path.insert(0,'/app')
from sqlalchemy import select
from app.db import DB,User
from app.auth import hasher
obj=json.loads(sys.stdin.read())
if len(obj['password'])<16:raise SystemExit('Validation password too short')
with DB() as db:
    if db.scalar(select(User).where(User.username==obj['username'])):raise SystemExit('User exists')
    db.add(User(username=obj['username'],password_hash=hasher.hash(obj['password'])));db.commit()
print('Created validation account.')
