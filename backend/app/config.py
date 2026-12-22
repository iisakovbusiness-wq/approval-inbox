"""Settings, read from the environment (prefix INBOX_)."""

import secrets

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="INBOX_", env_ignore_empty=True)

    database_url: str

    # Random unless set: no secret ships with the code, and sessions then end with the process.
    session_secret: SecretStr = Field(
        default_factory=lambda: SecretStr(secrets.token_urlsafe(32)), min_length=32
    )
    secure_cookies: bool = True
