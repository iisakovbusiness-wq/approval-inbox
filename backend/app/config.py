"""Settings, read from the environment (prefix INBOX_)."""

import secrets

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # If one setting is missing, the error must not print the others: they may be secrets.
    model_config = SettingsConfigDict(
        env_prefix="INBOX_", env_ignore_empty=True, hide_input_in_errors=True
    )

    database_url: str

    # Random unless set: no secret ships with the code, and sessions then end with the process.
    session_secret: SecretStr = Field(
        default_factory=lambda: SecretStr(secrets.token_urlsafe(32)), min_length=32
    )
    secure_cookies: bool = True

    llm_api_key: SecretStr | None = None
    llm_model: str = "claude-opus-5-6"
    llm_timeout_seconds: float = Field(default=30, gt=0)
