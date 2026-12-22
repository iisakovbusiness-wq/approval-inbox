"""Builds the application. Run it with `uvicorn --factory app.main:create_app`."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app import inbox
from app.config import Settings
from app.db import Database
from app.dependencies import DatabaseDep
from app.routes import requests, session, webhook
from app.suggestions import open_suggestions


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        database = Database(settings.database_url)
        async with open_suggestions(settings) as suggestions:
            app.state.settings = settings
            app.state.database = database
            app.state.suggestions = suggestions
            yield
        await database.dispose()

    app = FastAPI(title="Approval inbox", lifespan=lifespan)
    app.include_router(session.router)
    app.include_router(webhook.router)
    app.include_router(requests.router)

    @app.get("/api/health", tags=["health"])
    async def health(database: DatabaseDep) -> dict[str, str]:
        async with database.transaction() as connection:
            await connection.execute(text("SELECT 1"))
        return {"status": "ok"}

    @app.exception_handler(inbox.RequestNotFound)
    async def not_found(_: Request, __: inbox.RequestNotFound) -> JSONResponse:
        return JSONResponse({"detail": "request_not_found"}, status.HTTP_404_NOT_FOUND)

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, error: RequestValidationError) -> JSONResponse:
        # Without the input: it may hold what a JSON answer cannot carry (half an emoji, NaN).
        details = [{key: e[key] for key in ("type", "loc", "msg")} for e in error.errors()]
        return JSONResponse({"detail": details}, status.HTTP_422_UNPROCESSABLE_CONTENT)

    @app.exception_handler(inbox.Conflict)
    async def conflict(_: Request, error: inbox.Conflict) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status.HTTP_409_CONFLICT)

    return app
