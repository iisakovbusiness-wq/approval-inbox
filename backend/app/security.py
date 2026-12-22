"""Keys for tenants and signed sessions for reviewers."""

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt

SESSION_LIFETIME = timedelta(hours=8)
_ALGORITHM = "HS256"


@dataclass(frozen=True)
class Reviewer:
    name: str
    tenant_id: UUID
    tenant_name: str


def hash_key(key: str) -> str:
    """Keys are meant to be long random tokens; passwords would need a slow, salted hash."""
    return hashlib.sha256(key.encode()).hexdigest()


def create_session_token(reviewer: Reviewer, secret: str) -> str:
    claims = {
        "sub": reviewer.name,
        "tenant_id": str(reviewer.tenant_id),
        "tenant_name": reviewer.tenant_name,
        "exp": datetime.now(UTC) + SESSION_LIFETIME,
    }
    return jwt.encode(claims, secret, algorithm=_ALGORITHM)


def read_session_token(token: str, secret: str) -> Reviewer | None:
    try:
        claims = jwt.decode(
            token, secret, algorithms=[_ALGORITHM], options={"require": ["exp", "sub"]}
        )
    except jwt.InvalidTokenError:
        return None
    return Reviewer(
        name=claims["sub"],
        tenant_id=UUID(claims["tenant_id"]),
        tenant_name=claims["tenant_name"],
    )
