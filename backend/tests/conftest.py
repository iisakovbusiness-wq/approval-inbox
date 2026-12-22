"""The tests run against a real PostgreSQL that has the roles from db/roles.sql.

Every run creates and migrates its own database. The app connects as inbox_app, as in production.
"""

import asyncio
import os
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

import asyncpg
import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Response

from app.config import Settings
from app.db import Database
from app.main import create_app
from app.security import hash_key

HOST = os.environ.get("DATABASE_HOST", "localhost")
ADMIN_URL = f"postgresql://postgres:{os.environ['POSTGRES_PASSWORD']}@{HOST}"
OWNER_URL = (
    f"postgresql+asyncpg://inbox_owner:{os.environ['INBOX_OWNER_PASSWORD']}@{HOST}/inbox_test"
)
APP_URL = f"postgresql+asyncpg://inbox_app:{os.environ['INBOX_APP_PASSWORD']}@{HOST}/inbox_test"


@dataclass(frozen=True)
class DemoTenant:
    id: UUID
    name: str
    access_code: str
    webhook_key: str


async def _recreate_database() -> None:
    connection = await asyncpg.connect(f"{ADMIN_URL}/postgres")
    await connection.execute("DROP DATABASE IF EXISTS inbox_test WITH (FORCE)")
    await connection.execute("CREATE DATABASE inbox_test OWNER inbox_owner")
    await connection.close()


@pytest.fixture(scope="session")
def alembic_config() -> Iterator[Config]:
    """A migrated database. Migrations run as the owner, like in production."""
    asyncio.run(_recreate_database())
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("INBOX_DATABASE_URL", OWNER_URL)
        config = Config(Path(__file__).parents[1] / "alembic.ini")
        command.upgrade(config, "head")
        yield config


@pytest.fixture
async def admin(alembic_config: Config) -> AsyncIterator[asyncpg.Connection]:
    """A superuser, who is never subject to row-level security. For setup and negative controls."""
    connection = await asyncpg.connect(f"{ADMIN_URL}/inbox_test")
    yield connection
    await connection.close()


@pytest.fixture
async def tenants(admin: asyncpg.Connection) -> tuple[DemoTenant, DemoTenant]:
    await admin.execute("TRUNCATE tenants CASCADE")

    async def create(name: str) -> DemoTenant:
        access_code, webhook_key = f"{name}-access", f"{name}-webhook"
        tenant_id = await admin.fetchval(
            "INSERT INTO tenants (name, access_code_hash, webhook_key_hash)"
            " VALUES ($1, $2, $3) RETURNING id",
            name,
            hash_key(access_code),
            hash_key(webhook_key),
        )
        return DemoTenant(tenant_id, name, access_code, webhook_key)

    return await create("north"), await create("south")


@pytest.fixture
async def database(alembic_config: Config) -> AsyncIterator[Database]:
    database = Database(APP_URL)
    yield database
    await database.dispose()


@pytest.fixture
async def app(tenants: tuple[DemoTenant, DemoTenant]) -> AsyncIterator[FastAPI]:
    app = create_app(Settings(database_url=APP_URL, secure_cookies=False, llm_api_key=None))
    async with app.router.lifespan_context(app):
        yield app


@pytest.fixture
async def anonymous(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app), base_url="http://test") as client:
        yield client


@pytest.fixture
async def reviewer(
    app: FastAPI, tenants: tuple[DemoTenant, DemoTenant]
) -> AsyncIterator[AsyncClient]:
    """Signed in for the first tenant."""
    async with AsyncClient(transport=ASGITransport(app), base_url="http://test") as client:
        await sign_in(client, tenants[0], "Jana")
        yield client


async def sign_in(client: AsyncClient, tenant: DemoTenant, name: str) -> None:
    credentials = {"access_code": tenant.access_code, "name": name}
    response = await client.post("/api/session", json=credentials)
    assert response.status_code == 200


async def send(client: AsyncClient, tenant: DemoTenant, **changes: str) -> Response:
    payload = {
        "external_id": "A-1",
        "sender_name": "Clara Muster",
        "sender_email": "clara@example.com",
        "subject": "Frage zur Rechnung",
        "body": "Bitte prüfen Sie die Rechnung.",
    }
    return await client.post(
        "/api/webhook/requests",
        json=payload | changes,
        headers={"Authorization": f"Bearer {tenant.webhook_key}"},
    )


async def deliver(client: AsyncClient, tenant: DemoTenant, **changes: str) -> str:
    """Send a new request through the webhook and return its id."""
    response = await send(client, tenant, **changes)
    assert response.status_code == 202
    request_id: str = response.json()["id"]
    return request_id
