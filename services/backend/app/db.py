import os
import uuid
from datetime import datetime, timezone
from sqlalchemy import create_engine, String, DateTime, JSON, ForeignKey, UniqueConstraint, Boolean, Text, Integer
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from .config import settings


def now():
    return datetime.now(timezone.utc)


def uid():
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = 'users'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    username: Mapped[str] = mapped_column(String(100), unique=True)
    password_hash: Mapped[str] = mapped_column(Text)


class Session(Base):
    __tablename__ = 'sessions'
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'))
    csrf: Mapped[str] = mapped_column(String(64))
    expires: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Area(Base):
    __tablename__ = 'administrative_areas'
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    ags: Mapped[str] = mapped_column(String(12), index=True)
    ars: Mapped[str] = mapped_column(String(12))
    name: Mapped[str] = mapped_column(String(180), index=True)
    kind: Mapped[str] = mapped_column(String(20), index=True)
    state: Mapped[str] = mapped_column(String(180))
    district: Mapped[str] = mapped_column(String(180))
    geometry: Mapped[dict] = mapped_column(JSON)
    source: Mapped[dict] = mapped_column(JSON)


class Profile(Base):
    __tablename__ = 'business_profiles'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(140), unique=True)
    config: Mapped[dict] = mapped_column(JSON)


class Run(Base):
    __tablename__ = 'research_runs'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    title: Mapped[str] = mapped_column(String(160))
    status: Mapped[str] = mapped_column(String(40), default='queued', index=True)
    phase: Mapped[str] = mapped_column(String(40), default='queued')
    config: Mapped[dict] = mapped_column(JSON)
    dataset: Mapped[dict] = mapped_column(JSON, default=dict)
    counters: Mapped[dict] = mapped_column(JSON, default=dict)
    warnings: Mapped[list] = mapped_column(JSON, default=list)
    error: Mapped[str | None] = mapped_column(Text)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    started: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    heartbeat: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    generation: Mapped[int] = mapped_column(Integer, default=1)
    job_id: Mapped[str | None] = mapped_column(String(100))


class Candidate(Base):
    __tablename__ = 'discovery_candidates'
    __table_args__ = (UniqueConstraint('run_id', 'source_id'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    run_id: Mapped[str] = mapped_column(ForeignKey('research_runs.id', ondelete='CASCADE'), index=True)
    source_id: Mapped[str] = mapped_column(String(180))
    data: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(30), default='pending')


class Company(Base):
    __tablename__ = 'companies'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    identity_key: Mapped[str] = mapped_column(String(64), unique=True)
    data: Mapped[dict] = mapped_column(JSON)
    collected: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    suppressed: Mapped[bool] = mapped_column(Boolean, default=False)


class Snapshot(Base):
    __tablename__ = 'run_result_snapshots'
    __table_args__ = (UniqueConstraint('run_id', 'company_id'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    run_id: Mapped[str] = mapped_column(ForeignKey('research_runs.id', ondelete='CASCADE'), index=True)
    company_id: Mapped[str] = mapped_column(ForeignKey('companies.id'), index=True)
    outcome: Mapped[str] = mapped_column(String(30), index=True)
    rank: Mapped[int] = mapped_column(Integer)
    data: Mapped[dict] = mapped_column(JSON)


class ManualCheck(Base):
    __tablename__ = 'manual_registry_checks'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    company_id: Mapped[str] = mapped_column(ForeignKey('companies.id'), index=True)
    actor_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    data: Mapped[dict] = mapped_column(JSON)


class Suppression(Base):
    __tablename__ = 'suppression_records'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    kind: Mapped[str] = mapped_column(String(30))
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True)
    actor_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Export(Base):
    __tablename__ = 'export_records'
    __table_args__ = (UniqueConstraint('run_id', 'version'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    run_id: Mapped[str] = mapped_column(ForeignKey('research_runs.id'), index=True)
    version: Mapped[int] = mapped_column(Integer)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    valid: Mapped[bool] = mapped_column(Boolean, default=True)
    manifest: Mapped[dict] = mapped_column(JSON)


# Operational outreach data is additive. Frozen research snapshots are never
# rewritten to add guesses, permission claims or mutable sending counters.
class OutreachContact(Base):
    __tablename__ = 'outreach_contacts'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    identity_key: Mapped[str] = mapped_column(String(64), unique=True)
    company_id: Mapped[str | None] = mapped_column(ForeignKey('companies.id'), index=True)
    person_id: Mapped[str | None] = mapped_column(String(100), index=True)
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    do_not_contact: Mapped[bool] = mapped_column(Boolean, default=False)
    reason_code: Mapped[str | None] = mapped_column(String(80))
    reason: Mapped[str | None] = mapped_column(Text)
    stopped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    prior_sent_count: Mapped[int] = mapped_column(Integer, default=0)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class OutreachAddress(Base):
    __tablename__ = 'outreach_addresses'
    __table_args__ = (UniqueConstraint('contact_id', 'email_key'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    contact_id: Mapped[str] = mapped_column(ForeignKey('outreach_contacts.id'), index=True)
    email: Mapped[str] = mapped_column(String(254))
    email_key: Mapped[str] = mapped_column(String(64), index=True)
    origin: Mapped[str] = mapped_column(String(30), default='unknown')
    kind: Mapped[str] = mapped_column(String(30), default='individual_business')
    status: Mapped[str] = mapped_column(String(60), default='needs_review')
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    reviewed: Mapped[bool] = mapped_column(Boolean, default=False)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class OutreachSender(Base):
    __tablename__ = 'outreach_senders'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    config: Mapped[dict] = mapped_column(JSON, default=dict)
    paused: Mapped[bool] = mapped_column(Boolean, default=True)
    emergency_stop: Mapped[bool] = mapped_column(Boolean, default=False)
    data: Mapped[dict] = mapped_column(JSON, default=dict)


class OutreachCampaign(Base):
    __tablename__ = 'outreach_campaigns'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(160))
    templates: Mapped[list] = mapped_column(JSON)
    contact_ids: Mapped[list] = mapped_column(JSON)
    test_only: Mapped[bool] = mapped_column(Boolean, default=True)
    state: Mapped[str] = mapped_column(String(30), default='draft')
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class OutreachMessage(Base):
    __tablename__ = 'outreach_messages'
    __table_args__ = (UniqueConstraint('campaign_id', 'contact_id', 'step'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    campaign_id: Mapped[str] = mapped_column(ForeignKey('outreach_campaigns.id'), index=True)
    contact_id: Mapped[str] = mapped_column(ForeignKey('outreach_contacts.id'), index=True)
    address_id: Mapped[str] = mapped_column(ForeignKey('outreach_addresses.id'))
    step: Mapped[int] = mapped_column(Integer)
    message_id: Mapped[str] = mapped_column(String(180), unique=True)
    state: Mapped[str] = mapped_column(String(30), default='draft', index=True)
    frozen: Mapped[dict] = mapped_column(JSON)
    reserved: Mapped[bool] = mapped_column(Boolean, default=False)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_attempt: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    delivery_status: Mapped[str] = mapped_column(String(40), default='unknown')
    last_error: Mapped[dict] = mapped_column(JSON, default=dict)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class OutreachEvent(Base):
    __tablename__ = 'outreach_events'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    event_key: Mapped[str] = mapped_column(String(160), unique=True)
    contact_id: Mapped[str | None] = mapped_column(ForeignKey('outreach_contacts.id'), index=True)
    message_id: Mapped[str | None] = mapped_column(ForeignKey('outreach_messages.id'), index=True)
    kind: Mapped[str] = mapped_column(String(60))
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class OutreachBlacklist(Base):
    """Reversible manual operational blocks, separate from durable opt-outs."""
    __tablename__ = 'outreach_blacklists'
    __table_args__ = (UniqueConstraint('scope','target_key'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    scope: Mapped[str] = mapped_column(String(20), index=True)
    target_key: Mapped[str] = mapped_column(String(100), index=True)
    company_id: Mapped[str | None] = mapped_column(ForeignKey('companies.id'), index=True)
    contact_id: Mapped[str | None] = mapped_column(ForeignKey('outreach_contacts.id'), index=True)
    address_id: Mapped[str | None] = mapped_column(ForeignKey('outreach_addresses.id'))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    reason: Mapped[str] = mapped_column(Text)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    created_by: Mapped[str | None] = mapped_column(ForeignKey('users.id'))
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    removed_by: Mapped[str | None] = mapped_column(ForeignKey('users.id'))
    removal_reason: Mapped[str | None] = mapped_column(Text)


engine = create_engine(settings.database_url, pool_pre_ping=True)
DB = sessionmaker(engine, expire_on_commit=False)


def reset_connection_pool_after_fork():
    # RQ forks after startup recovery has already used the database. A copied
    # psycopg connection shares its server session but not its prepared-statement
    # bookkeeping. Every child therefore needs a new pool. Do not close inherited
    # sockets here: the parent still owns and uses those connections.
    engine.dispose(close=False)


if hasattr(os, 'register_at_fork'):
    os.register_at_fork(after_in_child=reset_connection_pool_after_fork)


def get_db():
    with DB() as db:
        yield db
