"""Demo sign-in: one shared access code per tenant and a name for the audit trail."""

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select

from app.dependencies import SESSION_COOKIE, DatabaseDep, ReviewerDep, SettingsDep
from app.models import Tenant
from app.schemas import Session, SignIn
from app.security import SESSION_LIFETIME, Reviewer, create_session_token, hash_key

router = APIRouter(prefix="/api/session", tags=["session"])


@router.post("")
async def sign_in(
    credentials: SignIn, response: Response, database: DatabaseDep, settings: SettingsDep
) -> Session:
    code_hash = hash_key(credentials.access_code)
    async with database.transaction() as session:
        tenant = await session.scalar(select(Tenant).where(Tenant.access_code_hash == code_hash))
    if tenant is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "unknown_access_code")
    reviewer = Reviewer(credentials.name, tenant.id, tenant.name)
    response.set_cookie(
        SESSION_COOKIE,
        create_session_token(reviewer, settings.session_secret.get_secret_value()),
        max_age=int(SESSION_LIFETIME.total_seconds()),
        httponly=True,
        samesite="strict",
        secure=settings.secure_cookies,
    )
    return Session(name=reviewer.name, tenant_name=reviewer.tenant_name)


@router.get("")
async def current_session(reviewer: ReviewerDep) -> Session:
    return Session(name=reviewer.name, tenant_name=reviewer.tenant_name)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def sign_out(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE)
