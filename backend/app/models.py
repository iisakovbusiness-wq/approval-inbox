"""Tables as the ORM sees them. Check constraints, policies and grants live in the migrations."""

from datetime import datetime
from enum import StrEnum
from typing import Any, ClassVar
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Status(StrEnum):
    OPEN = "open"
    APPROVED = "approved"
    REJECTED = "rejected"


class Category(StrEnum):
    APPOINTMENT = "appointment"
    COMPLAINT = "complaint"
    INVOICE = "invoice"
    OFFER = "offer"
    OTHER = "other"


class Team(StrEnum):
    ACCOUNTING = "accounting"
    OFFICE = "office"
    SALES = "sales"
    SERVICE = "service"


class Action(StrEnum):
    RECEIVED = "received"
    SUGGESTED = "suggested"
    EDITED = "edited"
    APPROVED = "approved"
    REJECTED = "rejected"
    REOPENED = "reopened"


def _text_enum(members: type[StrEnum]) -> Enum:
    return Enum(
        members, native_enum=False, length=20, values_callable=lambda cls: [m.value for m in cls]
    )


class Base(DeclarativeBase):
    type_annotation_map: ClassVar[dict[Any, Any]] = {
        str: Text,
        datetime: DateTime(timezone=True),
        dict[str, Any]: JSONB,
        Status: _text_enum(Status),
        Category: _text_enum(Category),
        Team: _text_enum(Team),
        Action: _text_enum(Action),
    }


class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    name: Mapped[str]
    access_code_hash: Mapped[str] = mapped_column(unique=True)
    webhook_key_hash: Mapped[str] = mapped_column(unique=True)


class Request(Base):
    __tablename__ = "requests"
    __table_args__ = (
        UniqueConstraint("tenant_id", "external_id"),
        UniqueConstraint("tenant_id", "id"),
        Index("ix_requests_list", "tenant_id", "status", text("received_at DESC")),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("tenants.id"), server_default=text("current_tenant_id()")
    )
    external_id: Mapped[str]
    sender_name: Mapped[str]
    sender_email: Mapped[str]
    subject: Mapped[str]
    body: Mapped[str]
    received_at: Mapped[datetime] = mapped_column(server_default=func.now())
    status: Mapped[Status] = mapped_column(server_default=Status.OPEN)
    version: Mapped[int] = mapped_column(server_default=text("1"))
    category: Mapped[Category | None]
    team: Mapped[Team | None]
    reply: Mapped[str | None]

    events: Mapped[list["AuditEvent"]] = relationship(order_by="AuditEvent.id", lazy="raise")


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (
        # Foreign key checks bypass row-level security, so the tenant is part of the key.
        ForeignKeyConstraint(["tenant_id", "request_id"], ["requests.tenant_id", "requests.id"]),
        Index("ix_audit_events_request", "tenant_id", "request_id", "id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    tenant_id: Mapped[UUID] = mapped_column(server_default=text("current_tenant_id()"))
    request_id: Mapped[UUID]
    action: Mapped[Action]
    actor: Mapped[str]
    details: Mapped[dict[str, Any]] = mapped_column(server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
