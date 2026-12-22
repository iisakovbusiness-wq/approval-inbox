"""The reviewer's side: list and read."""

from uuid import UUID

from fastapi import APIRouter
from sqlalchemy.ext.asyncio import AsyncSession

from app import inbox
from app.dependencies import DatabaseDep, ReviewerDep
from app.models import Status
from app.schemas import RequestDetail, RequestSummary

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


async def _detail(session: AsyncSession, request_id: UUID) -> RequestDetail:
    return RequestDetail.model_validate(await inbox.get_request(session, request_id))
