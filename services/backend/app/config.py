from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
    database_url: str = 'postgresql+psycopg://companyscout:unset@db/companyscout'
    valkey_url: str = 'redis://valkey:6379/0'
    session_secret: str = ''
    cookie_secure: bool = False
    app_origin: str = 'http://localhost:3000'
    data_dir: Path = Path('/data')
    overture_release: str = ''
    crawler_user_agent: str = 'CompanyScout/1.0 (internal company research; respects robots.txt)'
    discovery_bytes: int = 256 * 1024 * 1024
    discovery_seconds: int = 300
    discovery_memory_mb: int = 1536
    run_seconds: int = 7200
    request_budget: int = 10000
    company_seconds: int = 160
    cache_days: int = 14
    export_days: int = 30
    outreach_admin_users: str = 'admin'
    outreach_secrets_dir: Path = Path('/run/companyscout-mail-secrets')
    outreach_enable_prospects: bool = False
    # Independent installation locks: never enabled by sender/API payloads.
    outreach_outbound_delivery_enabled: bool = False
    outreach_automatic_delivery_enabled: bool = False
    outreach_mailbox_access_enabled: bool = False


settings = Settings()
