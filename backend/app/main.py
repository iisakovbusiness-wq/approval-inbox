"""Builds the application. Run it with `uvicorn --factory app.main:create_app`."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from app.config import Settings
from app.db import Database
from app.dependencies import DatabaseDep


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        database = Database(settings.database_url)
        app.state.database = database
        yield
        await database.dispose()

    app = FastAPI(title="Approval inbox", lifespan=lifespan)

    @app.get("/api/health", tags=["health"])
    async def health(database: DatabaseDep) -> dict[str, str]:
        async with database.transaction() as connection:
            await connection.execute(text("SELECT 1"))
        return {"status": "ok"}

    return app
