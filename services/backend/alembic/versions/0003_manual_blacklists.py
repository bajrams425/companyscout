"""Separate reversible manual blocks from durable opt-outs and history."""
from alembic import op
import sqlalchemy as sa

revision='0003'
down_revision='0002'
branch_labels=None
depends_on=None


def upgrade():
    op.create_table('outreach_blacklists',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('scope',sa.String(20),nullable=False),
        sa.Column('target_key',sa.String(100),nullable=False),
        sa.Column('company_id',sa.String(36),sa.ForeignKey('companies.id')),
        sa.Column('contact_id',sa.String(36),sa.ForeignKey('outreach_contacts.id')),
        sa.Column('address_id',sa.String(36),sa.ForeignKey('outreach_addresses.id')),
        sa.Column('active',sa.Boolean(),nullable=False),
        sa.Column('reason',sa.Text(),nullable=False),
        sa.Column('created',sa.DateTime(timezone=True),nullable=False),
        sa.Column('updated',sa.DateTime(timezone=True),nullable=False),
        sa.Column('created_by',sa.String(36),sa.ForeignKey('users.id')),
        sa.Column('removed_at',sa.DateTime(timezone=True)),
        sa.Column('removed_by',sa.String(36),sa.ForeignKey('users.id')),
        sa.Column('removal_reason',sa.Text()),
        sa.UniqueConstraint('scope','target_key'))
    for column in ('scope','target_key','company_id','contact_id'):
        op.create_index('ix_outreach_blacklists_'+column,'outreach_blacklists',[column])


def downgrade():
    raise RuntimeError('Manual blocks contain durable safety decisions; removal requires a reviewed migration.')
