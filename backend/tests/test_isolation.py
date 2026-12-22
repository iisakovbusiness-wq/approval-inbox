"""Row-level security, checked in the database and through the API."""

import asyncpg
import pytest
from httpx import AsyncClient
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

from app.db import Database
from app.models import AuditEvent, Request
from tests.conftest import OWNER_URL, DemoTenant, deliver, sign_in

COUNT = "SELECT count(*) FROM requests"


@pytest.fixture
async def request_ids(anonymous: AsyncClient, tenants: tuple[DemoTenant, DemoTenant]) -> list[str]:
    """One request for each of the two tenants."""
    return [await deliver(anonymous, tenant) for tenant in tenants]


@pytest.mark.parametrize("table", [Request, AuditEvent])
async def test_a_tenant_only_sees_its_own_rows(
    database: Database,
    tenants: tuple[DemoTenant, DemoTenant],
    request_ids: list[str],
    table: type[Request] | type[AuditEvent],
) -> None:
    for tenant in tenants:
        async with database.tenant_transaction(tenant.id) as session:
            owners = (await session.scalars(select(table.tenant_id).distinct())).all()
        assert owners == [tenant.id]


async def test_without_row_level_security_the_same_query_returns_both_tenants(
    admin: asyncpg.Connection, tenants: tuple[DemoTenant, DemoTenant], request_ids: list[str]
) -> None:
    """Negative control: row-level security hides the rows, not a grant or an empty table."""
    transaction = admin.transaction()
    await transaction.start()
    try:
        await admin.execute("SELECT set_config('app.tenant_id', $1, true)", str(tenants[0].id))
        await admin.execute("SET LOCAL ROLE inbox_app")
        assert await admin.fetchval(COUNT) == 1

        await admin.execute("RESET ROLE")
        await admin.execute("ALTER TABLE requests DISABLE ROW LEVEL SECURITY")
        await admin.execute("SET LOCAL ROLE inbox_app")
        assert await admin.fetchval(COUNT) == 2
    finally:
        await transaction.rollback()


async def test_without_a_tenant_no_row_is_visible(
    database: Database, request_ids: list[str]
) -> None:
    async with database.transaction() as session:
        assert await session.scalar(text(COUNT)) == 0


async def test_the_tenant_does_not_stick_to_a_pooled_connection(
    database: Database, tenants: tuple[DemoTenant, DemoTenant], request_ids: list[str]
) -> None:
    connection_id = text("SELECT pg_backend_pid()")
    async with database.tenant_transaction(tenants[0].id) as session:
        first = await session.scalar(connection_id)
        assert await session.scalar(text(COUNT)) == 1
    async with database.transaction() as session:
        assert await session.scalar(connection_id) == first
        assert await session.scalar(text(COUNT)) == 0


async def test_the_table_owner_is_bound_by_the_policy_too(request_ids: list[str]) -> None:
    engine = create_async_engine(OWNER_URL)
    async with engine.connect() as connection:
        assert await connection.scalar(text("SELECT current_user")) == "inbox_owner"
        assert await connection.scalar(text(COUNT)) == 0
    await engine.dispose()


async def test_rows_cannot_be_written_for_another_tenant(
    database: Database, tenants: tuple[DemoTenant, DemoTenant]
) -> None:
    # Plain SQL, because the ORM adds RETURNING and would already fail on reading the row back.
    foreign = text(
        "INSERT INTO requests (tenant_id, external_id, sender_name, sender_email, subject, body)"
        " VALUES (:tenant_id, 'A-1', 'x', 'x@example.com', 'x', 'x')"
    )
    with pytest.raises(DBAPIError, match="violates row-level security policy"):
        async with database.tenant_transaction(tenants[0].id) as session:
            await session.execute(foreign, {"tenant_id": tenants[1].id})


async def test_an_event_cannot_point_to_a_request_of_another_tenant(
    database: Database, tenants: tuple[DemoTenant, DemoTenant], request_ids: list[str]
) -> None:
    event = text("INSERT INTO audit_events (request_id, action, actor) VALUES (:id, 'edited', 'x')")
    with pytest.raises(DBAPIError, match="violates foreign key constraint"):
        async with database.tenant_transaction(tenants[0].id) as session:
            await session.execute(event, {"id": request_ids[1]})


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE audit_events SET actor = 'x'",
        "DELETE FROM audit_events",
        "UPDATE requests SET body = 'x'",
        "DELETE FROM requests",
        "INSERT INTO tenants (name, access_code_hash, webhook_key_hash) VALUES ('x', 'x', 'x')",
        "UPDATE tenants SET name = 'x'",
        "DELETE FROM tenants",
    ],
)
async def test_the_app_role_cannot_rewrite_the_trail_the_inquiry_or_the_tenants(
    database: Database, tenants: tuple[DemoTenant, DemoTenant], statement: str
) -> None:
    with pytest.raises(DBAPIError, match="permission denied"):
        async with database.tenant_transaction(tenants[0].id) as session:
            await session.execute(text(statement))


async def test_every_tenant_table_forces_row_level_security(admin: asyncpg.Connection) -> None:
    """Fails as soon as somebody adds a table with a tenant_id and does not force it."""
    tables = await admin.fetch(
        "SELECT c.relname, c.relrowsecurity AND c.relforcerowsecurity AS forced FROM pg_class c"
        " JOIN pg_attribute a ON a.attrelid = c.oid AND a.attname = 'tenant_id'"
        " WHERE c.relkind = 'r'"
    )
    assert {"requests", "audit_events"} <= {row["relname"] for row in tables}
    assert [row["relname"] for row in tables if not row["forced"]] == []


async def test_the_app_role_cannot_skip_row_level_security(admin: asyncpg.Connection) -> None:
    roles = await admin.fetch(
        "SELECT rolname FROM pg_roles WHERE rolname LIKE 'inbox_%'"
        " AND NOT rolsuper AND NOT rolbypassrls ORDER BY rolname"
    )
    assert [row["rolname"] for row in roles] == ["inbox_app", "inbox_owner"]


async def test_the_api_does_not_even_admit_that_foreign_requests_exist(
    anonymous: AsyncClient, tenants: tuple[DemoTenant, DemoTenant], request_ids: list[str]
) -> None:
    await sign_in(anonymous, tenants[0], "Jana")
    own, foreign = request_ids

    listed = (await anonymous.get("/api/requests")).json()
    assert [request["id"] for request in listed] == [own]

    draft = {"category": "other", "team": "office", "reply": "x"}
    answers = [
        await anonymous.get(f"/api/requests/{foreign}"),
        await anonymous.put(f"/api/requests/{foreign}/draft", json={"version": 2, "draft": draft}),
        await anonymous.post(
            f"/api/requests/{foreign}/status", json={"version": 2, "status": "approved"}
        ),
        await anonymous.get(f"/api/requests/{foreign}/document"),
    ]
    assert [answer.status_code for answer in answers] == [404, 404, 404, 404]
