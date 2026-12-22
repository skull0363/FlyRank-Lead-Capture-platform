from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Every setting the app reads, validated once at startup.

    Values come from environment variables first, then from `.env`.
    Field names are case-insensitive: DATABASE_URL fills `database_url`.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: Literal["dev", "test", "prod"] = "dev"

    # Required: the app refuses to start without them (no silent fallbacks).
    database_url: str
    jwt_secret: str = Field(min_length=32)
    ip_hash_secret: str = Field(min_length=32)

    token_ttl_hours: int = 12
    public_base_url: str = "http://localhost:8000"
    max_body_bytes: int = 16_384

    # Geo enrichment (Part 3.6). Order matters: the first provider is tried first.
    geo_providers: str = "ipapi_co,ip_api_com"
    geo_ipapi_co_url: str = "https://ipapi.co"
    geo_ip_api_com_url: str = "http://ip-api.com"

    # Confirmation emails (Part 3.5).
    notifier: Literal["log", "smtp"] = "log"
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    mail_from: str = "no-reply@leadcapture.local"
    force_email_failure: bool = False

    # Rate limits (Parts 3.2, 5.5 and 6.2), in slowapi's "N/period" format.
    rate_limit_storage: str = "memory://"
    submit_limit_per_ip: str = "5/minute"
    submit_limit_per_widget: str = "60/minute"
    login_limit: str = "10/minute"
    register_limit: str = "5/hour"

    # Part 5.4: refuse submissions that carry no Origin header at all.
    require_origin_on_submit: bool = False

    @property
    def geo_provider_list(self) -> list[str]:
        return [p.strip() for p in self.geo_providers.split(",") if p.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
