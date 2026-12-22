"""Webhook and sign-in: who gets in, and what is accepted."""

import asyncpg
import pytest
from httpx import AsyncClient

from tests.conftest import DemoTenant, deliver, send, sign_in


async def test_a_repeated_delivery_is_stored_once(
    anonymous: AsyncClient, admin: asyncpg.Connection, tenants: tuple[DemoTenant, DemoTenant]
) -> None:
    request_id = await deliver(anonymous, tenants[0])
    repeated = await send(anonymous, tenants[0], body="Noch einmal gesendet.")
    assert (repeated.status_code, repeated.json()) == (200, {"id": request_id})
    assert await admin.fetchval("SELECT count(*) FROM requests") == 1
    assert await admin.fetchval("SELECT count(*) FROM audit_events WHERE action = 'received'") == 1


async def test_two_tenants_may_use_the_same_external_id(
    anonymous: AsyncClient, tenants: tuple[DemoTenant, DemoTenant]
) -> None:
    first, second = [await deliver(anonymous, tenant, external_id="A-1") for tenant in tenants]
    assert first != second


async def test_an_unknown_webhook_key_is_refused(anonymous: AsyncClient) -> None:
    response = await anonymous.post(
        "/api/webhook/requests", json={}, headers={"Authorization": "Bearer guessed"}
    )
    assert response.status_code == 401


@pytest.mark.parametrize("character", ["\x00", "\x0b", "\uffff"])
async def test_text_that_postgres_or_word_cannot_hold_is_refused(
    anonymous: AsyncClient, tenants: tuple[DemoTenant, DemoTenant], character: str
) -> None:
    response = await send(anonymous, tenants[0], body=f"vorher{character}nachher")
    assert response.status_code == 422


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


async def test_a_wrong_code_and_a_forged_cookie_are_refused(anonymous: AsyncClient) -> None:
    guess = await anonymous.post("/api/session", json={"access_code": "guess", "name": "Eve"})
    assert guess.status_code == 401

    # Header and claims are fine, but the signature belongs to another secret.
    forged = (
        "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
        "eyJzdWIiOiJFdmUiLCJ0ZW5hbnRfaWQiOiIwIiwiZXhwIjo0MTAyNDQ0ODAwfQ."
        "c2lnbmF0dXJl"
    )
    anonymous.cookies.set("inbox_session", forged)
    assert (await anonymous.get("/api/requests")).status_code == 401
