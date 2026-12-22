"""Settings, read from the environment (prefix INBOX_)."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="INBOX_", env_ignore_empty=True)

    database_url: str
