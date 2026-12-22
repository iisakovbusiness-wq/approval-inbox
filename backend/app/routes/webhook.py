"""Requests come in here, with the webhook key of a tenant as bearer token."""

from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Response, status

from app import inbox
from app.db import Database
from app.dependencies import DatabaseDep, SuggestionsDep, WebhookTenantDep
from app.schemas import Received, RequestIn
from app.suggestions import Inquiry, SuggestionService

router = APIRouter(prefix="/api/webhook", tags=["webhook"])


@router.post("/requests", status_code=status.HTTP_202_ACCEPTED)
async def receive_request(
    payload: RequestIn,
    tenant_id: WebhookTenantDep,
    database: DatabaseDep,
    suggestions: SuggestionsDep,
    background: BackgroundTasks,
    response: Response,
) -> Received:
    async with database.tenant_transaction(tenant_id) as session:
        request_id, is_new = await inbox.receive(session, payload)
    if is_new:
        inquiry = Inquiry(payload.sender_name, payload.subject, payload.body)
        background.add_task(_suggest, database, suggestions, tenant_id, request_id, inquiry)
    else:
        response.status_code = status.HTTP_200_OK
    return Received(id=request_id)


async def _suggest(
    database: Database,
    suggestions: SuggestionService,
    tenant_id: UUID,
    request_id: UUID,
    inquiry: Inquiry,
) -> None:
    """Ask first, then open the transaction: a slow model must not hold a connection."""
    suggestion = await suggestions.suggest(inquiry)
    async with database.tenant_transaction(tenant_id) as session:
        await inbox.add_suggestion(session, request_id, suggestion)
