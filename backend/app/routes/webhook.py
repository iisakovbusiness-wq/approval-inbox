"""Requests come in here, with the webhook key of a tenant as bearer token."""

from fastapi import APIRouter, Response, status

from app import inbox
from app.dependencies import DatabaseDep, WebhookTenantDep
from app.schemas import Received, RequestIn

router = APIRouter(prefix="/api/webhook", tags=["webhook"])


@router.post("/requests", status_code=status.HTTP_202_ACCEPTED)
async def receive_request(
    payload: RequestIn, tenant_id: WebhookTenantDep, database: DatabaseDep, response: Response
) -> Received:
    async with database.tenant_transaction(tenant_id) as session:
        request_id, is_new = await inbox.receive(session, payload)
    if not is_new:
        response.status_code = status.HTTP_200_OK
    return Received(id=request_id)
