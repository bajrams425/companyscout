"""Development helper for the initial revision; never run to update deployed revisions.

Freeze the initial SQL instead of importing mutable runtime models from Alembic.
Requires the backend import path and PostgreSQL SQLAlchemy dialect.
"""
from pathlib import Path
import sys
from sqlalchemy.schema import CreateTable,CreateIndex
from sqlalchemy.dialects import postgresql
from app.db import Base
dialect=postgresql.dialect()
statements=[]
for table in Base.metadata.sorted_tables:
    statements.append(str(CreateTable(table).compile(dialect=dialect)))
    statements.extend(str(CreateIndex(index).compile(dialect=dialect)) for index in sorted(table.indexes,key=lambda i:i.name))
tables=[table.name for table in reversed(Base.metadata.sorted_tables)]
script='''"""Frozen initial PostgreSQL schema. Revision 0001."""
from alembic import op
revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
'''
for sql in statements:script+='    op.execute('+repr(sql)+')\n'
script+='\n\ndef downgrade():\n'
for name in tables:script+='    op.drop_table('+repr(name)+')\n'
Path(sys.argv[1]).write_text(script,encoding='utf-8')
