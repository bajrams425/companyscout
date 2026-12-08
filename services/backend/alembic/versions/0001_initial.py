"""Frozen initial PostgreSQL schema. Revision 0001."""
from alembic import op
revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.execute('\nCREATE TABLE administrative_areas (\n\tid VARCHAR(32) NOT NULL, \n\tags VARCHAR(12) NOT NULL, \n\tars VARCHAR(12) NOT NULL, \n\tname VARCHAR(180) NOT NULL, \n\tkind VARCHAR(20) NOT NULL, \n\tstate VARCHAR(180) NOT NULL, \n\tdistrict VARCHAR(180) NOT NULL, \n\tgeometry JSON NOT NULL, \n\tsource JSON NOT NULL, \n\tPRIMARY KEY (id)\n)\n\n')
    op.execute('CREATE INDEX ix_administrative_areas_ags ON administrative_areas (ags)')
    op.execute('CREATE INDEX ix_administrative_areas_kind ON administrative_areas (kind)')
    op.execute('CREATE INDEX ix_administrative_areas_name ON administrative_areas (name)')
    op.execute('\nCREATE TABLE business_profiles (\n\tid VARCHAR(36) NOT NULL, \n\tname VARCHAR(140) NOT NULL, \n\tconfig JSON NOT NULL, \n\tPRIMARY KEY (id), \n\tUNIQUE (name)\n)\n\n')
    op.execute('\nCREATE TABLE companies (\n\tid VARCHAR(36) NOT NULL, \n\tidentity_key VARCHAR(64) NOT NULL, \n\tdata JSON NOT NULL, \n\tcollected TIMESTAMP WITH TIME ZONE NOT NULL, \n\tsuppressed BOOLEAN NOT NULL, \n\tPRIMARY KEY (id), \n\tUNIQUE (identity_key)\n)\n\n')
    op.execute('\nCREATE TABLE users (\n\tid VARCHAR(36) NOT NULL, \n\tusername VARCHAR(100) NOT NULL, \n\tpassword_hash TEXT NOT NULL, \n\tPRIMARY KEY (id), \n\tUNIQUE (username)\n)\n\n')
    op.execute('\nCREATE TABLE manual_registry_checks (\n\tid VARCHAR(36) NOT NULL, \n\tcompany_id VARCHAR(36) NOT NULL, \n\tactor_id VARCHAR(36) NOT NULL, \n\tcreated TIMESTAMP WITH TIME ZONE NOT NULL, \n\tdata JSON NOT NULL, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(company_id) REFERENCES companies (id), \n\tFOREIGN KEY(actor_id) REFERENCES users (id)\n)\n\n')
    op.execute('CREATE INDEX ix_manual_registry_checks_company_id ON manual_registry_checks (company_id)')
    op.execute('\nCREATE TABLE research_runs (\n\tid VARCHAR(36) NOT NULL, \n\tuser_id VARCHAR(36) NOT NULL, \n\ttitle VARCHAR(160) NOT NULL, \n\tstatus VARCHAR(40) NOT NULL, \n\tphase VARCHAR(40) NOT NULL, \n\tconfig JSON NOT NULL, \n\tdataset JSON NOT NULL, \n\tcounters JSON NOT NULL, \n\twarnings JSON NOT NULL, \n\terror TEXT, \n\tcreated TIMESTAMP WITH TIME ZONE NOT NULL, \n\tstarted TIMESTAMP WITH TIME ZONE, \n\tfinished TIMESTAMP WITH TIME ZONE, \n\theartbeat TIMESTAMP WITH TIME ZONE, \n\tcancel_requested BOOLEAN NOT NULL, \n\tgeneration INTEGER NOT NULL, \n\tjob_id VARCHAR(100), \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(user_id) REFERENCES users (id)\n)\n\n')
    op.execute('CREATE INDEX ix_research_runs_status ON research_runs (status)')
    op.execute('\nCREATE TABLE sessions (\n\tid VARCHAR(64) NOT NULL, \n\tuser_id VARCHAR(36) NOT NULL, \n\tcsrf VARCHAR(64) NOT NULL, \n\texpires TIMESTAMP WITH TIME ZONE NOT NULL, \n\tPRIMARY KEY (id), \n\tFOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE\n)\n\n')
    op.execute('\nCREATE TABLE suppression_records (\n\tid VARCHAR(36) NOT NULL, \n\tkind VARCHAR(30) NOT NULL, \n\tfingerprint VARCHAR(64) NOT NULL, \n\tactor_id VARCHAR(36) NOT NULL, \n\tcreated TIMESTAMP WITH TIME ZONE NOT NULL, \n\tPRIMARY KEY (id), \n\tUNIQUE (fingerprint), \n\tFOREIGN KEY(actor_id) REFERENCES users (id)\n)\n\n')
    op.execute('\nCREATE TABLE discovery_candidates (\n\tid VARCHAR(36) NOT NULL, \n\trun_id VARCHAR(36) NOT NULL, \n\tsource_id VARCHAR(180) NOT NULL, \n\tdata JSON NOT NULL, \n\tstatus VARCHAR(30) NOT NULL, \n\tPRIMARY KEY (id), \n\tUNIQUE (run_id, source_id), \n\tFOREIGN KEY(run_id) REFERENCES research_runs (id) ON DELETE CASCADE\n)\n\n')
    op.execute('CREATE INDEX ix_discovery_candidates_run_id ON discovery_candidates (run_id)')
    op.execute('\nCREATE TABLE export_records (\n\tid VARCHAR(36) NOT NULL, \n\trun_id VARCHAR(36) NOT NULL, \n\tversion INTEGER NOT NULL, \n\tcreated TIMESTAMP WITH TIME ZONE NOT NULL, \n\tvalid BOOLEAN NOT NULL, \n\tmanifest JSON NOT NULL, \n\tPRIMARY KEY (id), \n\tUNIQUE (run_id, version), \n\tFOREIGN KEY(run_id) REFERENCES research_runs (id)\n)\n\n')
    op.execute('CREATE INDEX ix_export_records_run_id ON export_records (run_id)')
    op.execute('\nCREATE TABLE run_result_snapshots (\n\tid VARCHAR(36) NOT NULL, \n\trun_id VARCHAR(36) NOT NULL, \n\tcompany_id VARCHAR(36) NOT NULL, \n\toutcome VARCHAR(30) NOT NULL, \n\trank INTEGER NOT NULL, \n\tdata JSON NOT NULL, \n\tPRIMARY KEY (id), \n\tUNIQUE (run_id, company_id), \n\tFOREIGN KEY(run_id) REFERENCES research_runs (id) ON DELETE CASCADE, \n\tFOREIGN KEY(company_id) REFERENCES companies (id)\n)\n\n')
    op.execute('CREATE INDEX ix_run_result_snapshots_company_id ON run_result_snapshots (company_id)')
    op.execute('CREATE INDEX ix_run_result_snapshots_outcome ON run_result_snapshots (outcome)')
    op.execute('CREATE INDEX ix_run_result_snapshots_run_id ON run_result_snapshots (run_id)')


def downgrade():
    op.drop_table('run_result_snapshots')
    op.drop_table('export_records')
    op.drop_table('discovery_candidates')
    op.drop_table('suppression_records')
    op.drop_table('sessions')
    op.drop_table('research_runs')
    op.drop_table('manual_registry_checks')
    op.drop_table('users')
    op.drop_table('companies')
    op.drop_table('business_profiles')
    op.drop_table('administrative_areas')
