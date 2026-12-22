"""What the API accepts and returns."""

import re
from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, StringConstraints

from app.models import Action, Category, Status, Team

_NOT_ALLOWED_IN_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def _printable(value: str) -> str:
    """PostgreSQL refuses NUL and Word files refuse the rest, so stop both at the door."""
    if _NOT_ALLOWED_IN_XML.search(value):
        raise ValueError("control characters are not allowed")
    # One kind of line ending, because a Word file would show "\r\n" as two line breaks.
    return value.replace("\r\n", "\n").replace("\r", "\n")


def _one_line(value: str) -> str:
    """A name with line breaks could add paragraphs of its own wherever it is quoted."""
    if len(value.splitlines()) > 1:
        raise ValueError("line breaks are not allowed")
    return value


Line = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    AfterValidator(_printable),
    AfterValidator(_one_line),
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


class Draft(BaseModel):
    """What a suggester prepares, a reviewer edits and an approval releases."""

    category: Category
    team: Team
    reply: LongText


class DraftUpdate(BaseModel):
    version: int
    draft: Draft


class StatusChange(BaseModel):
    status: Status
    version: int


class RequestSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    subject: str
    sender_name: str
    received_at: datetime
    status: Status
    category: Category | None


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
    team: Team | None
    reply: str | None
    version: int
    events: list[Event]
