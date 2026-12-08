"""Add separate outreach ledger; existing research tables are unchanged."""
from alembic import op
revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None

def upgrade():
    op.execute('\nCREATE TABLE outreach_contacts (\n\tid VARCHAR(36) NOT NULL, \n\tidentity_key VARCHAR(64) NOT NULL, \n\tcompany_id VARCHAR(36), \n\tperson_id VARCHAR(100), \n\tdata JSON NOT NULL, \n\tdo_not_contact BOOLEAN NOT NULL, \n\treason_code VARCHAR(80), \n\treason TEXT, \n\tstopped_at TIMESTAMP WITH TIME ZONE, \n\tprior_sent_count INTEGER NOT NULL, \n\tcreated TIMESTAMP WITH TIME ZONE NOT NULL, \n\tPRIMARY KEY (id), \n\tUNIQUE (identity_key), \n\tFOREIGN KEY(company_id) REFERENCES companies (id)\n)\n\n')
    op.execute('CREATE INDEX ix_outreach_contacts_company_id ON outreach_contacts (company_id)')
    op.execute('CREATE INDEX ix_outreach_contacts_person_id ON outreach_contacts (person_id)')
    op.execute('\nCREATE TABLE outreach_addresses (\n\tid VARCHAR(36) NOT NULL, \n\tcontact_id VARCHAR(36) NOT NULL, \n\temail VARCHAR(254) NOT NULL, \n\temail_key VARCHAR(64) NOT NULL, \n\torigin VARCHAR(30) NOT NULL, \n\tkind VARCHAR(30) NOT NULL, \n\tstatus VARCHAR(60) NOT NULL, \n\tdata JSON NOT NULL, \n\treviewed BOOLEAN NOT NULL, \n\tcreated TIMESTAMP WITH TIME ZONE NOT NULL, \n\tPRIMARY KEY (id), \n\tUNIQUE (contact_id, email_key), \n\tFOREIGN KEY(contact_id) REFERENCES outreach_contacts (id)\n)\n\n')
    op.execute('CREATE INDEX ix_outreach_addresses_contact_id ON outreach_addresses (contact_id)')
    op.execute('CREATE INDEX ix_outreach_addresses_email_key ON outreach_addresses (email_key)')
    op.execute('\nCREATE TABLE outreach_senders (\n\tid VARCHAR(36) NOT NULL, \n\tconfig JSON NOT NULL, \n\tpaused BOOLEAN NOT NULL, \n\temergency_stop BOOLEAN NOT NULL, \n\tdata JSON NOT NULL, \n\tPRIMARY KEY (id)\n)\n\n')
    op.execute('\nCREATE TABLE outreach_campaigns (\n\tid VARCHAR(36) NOT NULL, \n\tname VARCHAR(160) NOT NULL, \n\ttemplates JSON NOT NULL, \n\tcontact_ids JSON NOT NULL, \n\ttest_only BOOLEAN NOT NULL, \n\tstate VARCHAR(30) NOT NULL, \n\tdata JSON NOT NULL, \n\tcreated TIMESTAMP WITH TIME ZONE NOT NULL, \n\tPRIMARY KEY (id)\n)\n\n')
    op.execute('\nCREATE TABLE outreach_messages (\n\tid VARCHAR(36) NOT NULL, \n\tcampaign_id VARCHAR(36) NOT NULL, \n\tcontact_id VARCHAR(36) NOT NULL, \n\taddress_id VARCHAR(36) NOT NULL, \n\tstep INTEGER NOT NULL, \n\tmessage_id VARCHAR(180) NOT NULL, \n\tstate VARCHAR(30) NOT NULL, \n\tfrozen JSON NOT NULL, \n\treserved BOOLEAN NOT NULL, \n\taccepted_at TIMESTAMP WITH TIME ZONE, \n\tnext_attempt TIMESTAMP WITH TIME ZONE, \n\tlease_until TIMESTAMP WITH TIME ZONE, \n\tattempts INTEGER NOT NULL, \n\tdelivery_status VARCHAR(40) NOT NULL, \n\tlast_error JSON NOT NULL, \n\tcreated TIMESTAMP WITH TIME ZONE NOT NULL, \n\tPRIMARY KEY (id), \n\tUNIQUE (campaign_id, contact_id, step), \n\tFOREIGN KEY(campaign_id) REFERENCES outreach_campaigns (id), \n\tFOREIGN KEY(contact_id) REFERENCES outreach_contacts (id), \n\tFOREIGN KEY(address_id) REFERENCES outreach_addresses (id), \n\tUNIQUE (message_id)\n)\n\n')
    op.execute('CREATE INDEX ix_outreach_messages_campaign_id ON outreach_messages (campaign_id)')
    op.execute('CREATE INDEX ix_outreach_messages_contact_id ON outreach_messages (contact_id)')
    op.execute('CREATE INDEX ix_outreach_messages_state ON outreach_messages (state)')
    op.execute('\nCREATE TABLE outreach_events (\n\tid VARCHAR(36) NOT NULL, \n\tevent_key VARCHAR(160) NOT NULL, \n\tcontact_id VARCHAR(36), \n\tmessage_id VARCHAR(36), \n\tkind VARCHAR(60) NOT NULL, \n\tdata JSON NOT NULL, \n\tcreated TIMESTAMP WITH TIME ZONE NOT NULL, \n\tPRIMARY KEY (id), \n\tUNIQUE (event_key), \n\tFOREIGN KEY(contact_id) REFERENCES outreach_contacts (id), \n\tFOREIGN KEY(message_id) REFERENCES outreach_messages (id)\n)\n\n')
    op.execute('CREATE INDEX ix_outreach_events_contact_id ON outreach_events (contact_id)')
    op.execute('CREATE INDEX ix_outreach_events_message_id ON outreach_events (message_id)')

def downgrade():
    raise RuntimeError("Outreach contains durable opt-outs and history; use a reviewed backup/migration, never silently delete it.")
