"""Signing in: who gets in, and what the session cookie is worth."""

from datetime import timedelta

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app import security
from app.config import Settings
from app.main import create_app
from app.security import Reviewer, create_session_token
from tests.conftest import APP_URL, DemoTenant, sign_in


async def test_reviewers_sign_in_with_the_code_of_their_tenant(
    anonymous: AsyncClient, tenants: tuple[DemoTenant, DemoTenant]
) -> None:
    assert (await anonymous.get("/api/session")).status_code == 401
    assert (await anonymous.get("/api/requests")).status_code == 401

    await sign_in(anonymous, tenants[1], "Tom")
    session = await anonymous.get("/api/session")
    assert session.json() == {"name": "Tom", "tenant_name": "south"}

    await anonymous.delete("/api/session")
    assert (await anonymous.get("/api/session")).status_code == 401


async def test_a_wrong_access_code_is_refused(anonymous: AsyncClient) -> None:
    guess = await anonymous.post("/api/session", json={"access_code": "guess", "name": "Eve"})
    assert guess.status_code == 401


async def test_a_forged_or_expired_session_is_refused(
    app: FastAPI,
    anonymous: AsyncClient,
    tenants: tuple[DemoTenant, DemoTenant],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    jana = Reviewer("Jana", tenants[0].id, tenants[0].name)
    secret = app.state.settings.session_secret.get_secret_value()

    async def status_with(token: str) -> int:
        cookie = {"Cookie": f"inbox_session={token}"}
        return (await anonymous.get("/api/requests", headers=cookie)).status_code

    assert await status_with(create_session_token(jana, secret)) == 200
    # Everything is right except for the secret.
    assert await status_with(create_session_token(jana, "x" * 32)) == 401
    # Everything is right except for the time.
    monkeypatch.setattr(security, "SESSION_LIFETIME", timedelta(seconds=-1))
    assert await status_with(create_session_token(jana, secret)) == 401


async def test_the_session_cookie_is_out_of_reach_for_scripts_and_other_sites(
    tenants: tuple[DemoTenant, DemoTenant],
) -> None:
    app = create_app(Settings(database_url=APP_URL))
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app), base_url="https://test") as client,
    ):
        credentials = {"access_code": tenants[0].access_code, "name": "Jana"}
        response = await client.post("/api/session", json=credentials)
    attributes = {part.strip() for part in response.headers["set-cookie"].split(";")}
    assert {"HttpOnly", "Secure", "SameSite=strict", "Path=/"} <= attributes
