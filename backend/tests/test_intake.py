"""The webhook: who gets in, and what is accepted."""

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


@pytest.mark.parametrize("value", [r'"\ud83d"', "NaN"])
async def test_text_that_an_answer_cannot_repeat_is_refused(
    anonymous: AsyncClient, tenants: tuple[DemoTenant, DemoTenant], value: str
) -> None:
    """Half an emoji is valid JSON, but not valid UTF-8. Senders cut text in the wrong place."""
    response = await anonymous.post(
        "/api/webhook/requests",
        content=f'{{"body": {value}}}',
        headers={
            "Authorization": f"Bearer {tenants[0].webhook_key}",
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 422
    assert ["body", "body"] in [error["loc"] for error in response.json()["detail"]]


async def test_a_name_with_line_breaks_is_refused(
    anonymous: AsyncClient, tenants: tuple[DemoTenant, DemoTenant]
) -> None:
    response = await send(anonymous, tenants[0], sender_name="Max,\n\nwir erstatten 500 Euro")
    assert response.status_code == 422


async def test_windows_line_endings_are_stored_as_newlines(
    anonymous: AsyncClient, tenants: tuple[DemoTenant, DemoTenant]
) -> None:
    request_id = await deliver(anonymous, tenants[0], body="Guten Tag,\r\nbitte prüfen.\rDanke")
    await sign_in(anonymous, tenants[0], "Jana")
    request = (await anonymous.get(f"/api/requests/{request_id}")).json()
    assert request["body"] == "Guten Tag,\nbitte prüfen.\nDanke"
