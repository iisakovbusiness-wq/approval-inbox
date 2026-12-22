"""What the API accepts and returns."""

import re
from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, StringConstraints

from app.models import Action, Status

_NOT_ALLOWED_IN_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def _printable(value: str) -> str:
    """PostgreSQL refuses NUL and Word files refuse the rest, so stop both at the door."""
    if _NOT_ALLOWED_IN_XML.search(value):
        raise ValueError("control characters are not allowed")
    return value


Line = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    AfterValidator(_printable),
]
LongText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=10_000),
    AfterValidator(_printable),
]


class RequestIn(BaseModel):
    external_id: Line
    sender_name: Line
    sender_email: EmailStr
    subject: Line
    body: LongText


class Received(BaseModel):
    id: UUID


class SignIn(BaseModel):
    access_code: Line
    name: Line


class Session(BaseModel):
    name: str
    tenant_name: str


class RequestSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    subject: str
    sender_name: str
    received_at: datetime
    status: Status


class Event(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    action: Action
    actor: str
    details: dict[str, Any]
    created_at: datetime


class RequestDetail(RequestSummary):
    sender_email: str
    body: str
    version: int
    events: list[Event]
