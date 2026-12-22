"""What the routes need. The tenant always comes from a key or a signed cookie, never from input."""

from typing import Annotated
from uuid import UUID

from fastapi import Cookie, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select

from app.config import Settings
from app.db import Database
from app.models import Tenant
from app.security import Reviewer, hash_key, read_session_token
from app.suggestions import SuggestionService

SESSION_COOKIE = "inbox_session"


def _settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def _database(request: Request) -> Database:
    database: Database = request.app.state.database
    return database


def _suggestions(request: Request) -> SuggestionService:
    suggestions: SuggestionService = request.app.state.suggestions
    return suggestions


SettingsDep = Annotated[Settings, Depends(_settings)]
DatabaseDep = Annotated[Database, Depends(_database)]
SuggestionsDep = Annotated[SuggestionService, Depends(_suggestions)]


async def _reviewer(
    settings: SettingsDep, token: Annotated[str, Cookie(alias=SESSION_COOKIE)] = ""
) -> Reviewer:
    reviewer = read_session_token(token, settings.session_secret.get_secret_value())
    if reviewer is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "not_signed_in")
    return reviewer


async def _webhook_tenant(
    database: DatabaseDep,
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(HTTPBearer())],
) -> UUID:
    key_hash = hash_key(credentials.credentials)
    async with database.transaction() as session:
        tenant_id = await session.scalar(
            select(Tenant.id).where(Tenant.webhook_key_hash == key_hash)
        )
    if tenant_id is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "unknown_webhook_key")
    return tenant_id


ReviewerDep = Annotated[Reviewer, Depends(_reviewer)]
WebhookTenantDep = Annotated[UUID, Depends(_webhook_tenant)]
