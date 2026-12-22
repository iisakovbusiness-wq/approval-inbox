"""The reviewer's side: list, read, edit and decide."""

from uuid import UUID

from fastapi import APIRouter
from sqlalchemy.ext.asyncio import AsyncSession

from app import inbox
from app.dependencies import DatabaseDep, ReviewerDep
from app.models import Status
from app.schemas import DraftUpdate, RequestDetail, RequestSummary, StatusChange

router = APIRouter(prefix="/api/requests", tags=["requests"])


@router.get("")
async def list_requests(
    reviewer: ReviewerDep, database: DatabaseDep, status: Status = Status.OPEN
) -> list[RequestSummary]:
    async with database.tenant_transaction(reviewer.tenant_id) as session:
        requests = await inbox.list_requests(session, status)
    return [RequestSummary.model_validate(request) for request in requests]


@router.get("/{request_id}")
async def read_request(
    request_id: UUID, reviewer: ReviewerDep, database: DatabaseDep
) -> RequestDetail:
    async with database.tenant_transaction(reviewer.tenant_id) as session:
        return await _detail(session, request_id)


@router.put("/{request_id}/draft")
async def save_draft(
    request_id: UUID, update: DraftUpdate, reviewer: ReviewerDep, database: DatabaseDep
) -> RequestDetail:
    async with database.tenant_transaction(reviewer.tenant_id) as session:
        await inbox.save_draft(session, request_id, update.version, update.draft, reviewer.name)
        return await _detail(session, request_id)


@router.post("/{request_id}/status")
async def change_status(
    request_id: UUID, change: StatusChange, reviewer: ReviewerDep, database: DatabaseDep
) -> RequestDetail:
    async with database.tenant_transaction(reviewer.tenant_id) as session:
        await inbox.change_status(session, request_id, change.version, change.status, reviewer.name)
        return await _detail(session, request_id)


async def _detail(session: AsyncSession, request_id: UUID) -> RequestDetail:
    return RequestDetail.model_validate(await inbox.get_request(session, request_id))
