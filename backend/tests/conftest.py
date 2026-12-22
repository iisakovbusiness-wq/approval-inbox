"""The tests run against a real PostgreSQL that has the roles from db/roles.sql.

Every run creates and migrates its own database. The app connects as inbox_app, as in production.
"""

import asyncio
import os
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import asyncpg
import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.config import Settings
from app.main import create_app

HOST = os.environ.get("DATABASE_HOST", "localhost")
ADMIN_URL = f"postgresql://postgres:{os.environ['POSTGRES_PASSWORD']}@{HOST}"
OWNER_URL = (
    f"postgresql+asyncpg://inbox_owner:{os.environ['INBOX_OWNER_PASSWORD']}@{HOST}/inbox_test"
)
APP_URL = f"postgresql+asyncpg://inbox_app:{os.environ['INBOX_APP_PASSWORD']}@{HOST}/inbox_test"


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
async def app(alembic_config: Config) -> AsyncIterator[FastAPI]:
    app = create_app(Settings(database_url=APP_URL))
    async with app.router.lifespan_context(app):
        yield app


@pytest.fixture
async def anonymous(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app), base_url="http://test") as client:
        yield client
