"""Everything that can happen to a request. Each step leaves an audit event in the same transaction.

The caller provides a session that is already bound to a tenant.
"""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Action, AuditEvent, Request, Status
from app.schemas import RequestIn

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


def _record(session: AsyncSession, request_id: UUID, action: Action, actor: str) -> None:
    session.add(AuditEvent(request_id=request_id, action=action, actor=actor))
