"""Everything that can happen to a request. Each step leaves an audit event in the same transaction.

The caller provides a session that is already bound to a tenant.
"""

from collections.abc import Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Action, AuditEvent, Request, Status
from app.schemas import Draft, RequestIn
from app.suggestions import Suggestion

LIST_LIMIT = 200


class RequestNotFound(Exception):
    pass


async def receive(session: AsyncSession, payload: RequestIn) -> tuple[UUID, bool]:
    """Store a request once, however often the sender repeats the delivery."""
    request_id = await session.scalar(
        insert(Request)
        .values(payload.model_dump())
        .on_conflict_do_nothing(index_elements=["tenant_id", "external_id"])
        .returning(Request.id)
    )
    if request_id is None:
        known = select(Request.id).where(Request.external_id == payload.external_id)
        return (await session.scalars(known)).one(), False
    _record(session, request_id, Action.RECEIVED, "Webhook")
    return request_id, True


async def list_requests(session: AsyncSession, status: Status) -> Sequence[Request]:
    query = select(Request).where(Request.status == status)
    newest_first = query.order_by(Request.received_at.desc(), Request.id).limit(LIST_LIMIT)
    return (await session.scalars(newest_first)).all()


async def get_request(session: AsyncSession, request_id: UUID) -> Request:
    query = select(Request).where(Request.id == request_id).options(selectinload(Request.events))
    request = await session.scalar(query)
    if request is None:
        raise RequestNotFound
    return request


async def add_suggestion(session: AsyncSession, request_id: UUID, suggestion: Suggestion) -> None:
    request = await _lock(session, request_id)
    if request.version > 1:
        return  # A reviewer was faster, and their work wins.
    _apply(request, suggestion.draft)
    details: dict[str, str] = {"source": suggestion.source}
    if suggestion.fallback_reason:
        details["fallback_reason"] = suggestion.fallback_reason
    _record(session, request_id, Action.SUGGESTED, "Vorschlagsdienst", details)


async def _lock(session: AsyncSession, request_id: UUID) -> Request:
    request = await session.get(Request, request_id, with_for_update=True)
    if request is None:
        raise RequestNotFound
    return request


def _apply(request: Request, draft: Draft) -> None:
    request.category = draft.category
    request.team = draft.team
    request.reply = draft.reply
    request.version += 1


def _record(
    session: AsyncSession,
    request_id: UUID,
    action: Action,
    actor: str,
    details: dict[str, Any] | None = None,
) -> None:
    session.add(
        AuditEvent(request_id=request_id, action=action, actor=actor, details=details or {})
    )
