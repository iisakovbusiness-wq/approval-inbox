"""Editing and deciding: allowed steps, versions, and two reviewers at the same time."""

import asyncio
from typing import Any

import asyncpg
import pytest
from httpx import AsyncClient, Response

from tests.conftest import DemoTenant, deliver

DRAFT = {"category": "invoice", "team": "accounting", "reply": "Die Rechnung ist korrigiert."}


@pytest.fixture
async def request_id(reviewer: AsyncClient, tenants: tuple[DemoTenant, DemoTenant]) -> str:
    """An open request with a suggestion, so its version is 2."""
    return await deliver(reviewer, tenants[0])


async def read(client: AsyncClient, request_id: str) -> dict[str, Any]:
    request: dict[str, Any] = (await client.get(f"/api/requests/{request_id}")).json()
    return request


async def set_status(client: AsyncClient, request_id: str, version: int, status: str) -> Response:
    change = {"version": version, "status": status}
    return await client.post(f"/api/requests/{request_id}/status", json=change)


async def save(client: AsyncClient, request_id: str, version: int, draft: Any) -> Response:
    update = {"version": version, "draft": draft}
    return await client.put(f"/api/requests/{request_id}/draft", json=update)


async def test_every_step_leaves_a_trace(reviewer: AsyncClient, request_id: str) -> None:
    assert (await save(reviewer, request_id, 2, DRAFT)).status_code == 200
    assert (await set_status(reviewer, request_id, 3, "rejected")).status_code == 200
    assert (await set_status(reviewer, request_id, 4, "open")).status_code == 200
    approved = (await set_status(reviewer, request_id, 5, "approved")).json()

    assert (approved["status"], approved["version"]) == ("approved", 6)
    assert [(event["action"], event["actor"]) for event in approved["events"]] == [
        ("received", "Webhook"),
        ("suggested", "Vorschlagsdienst"),
        ("edited", "Jana"),
        ("rejected", "Jana"),
        ("reopened", "Jana"),
        ("approved", "Jana"),
    ]
    edited = approved["events"][2]["details"]
    assert list(edited) == ["reply"]
    assert edited["reply"]["to"] == "Die Rechnung ist korrigiert."


async def test_lists_show_one_status_and_the_newest_first(
    reviewer: AsyncClient, tenants: tuple[DemoTenant, DemoTenant]
) -> None:
    first, second, third = [
        await deliver(reviewer, tenants[0], external_id=number) for number in ("A-1", "A-2", "A-3")
    ]
    await set_status(reviewer, second, 2, "rejected")

    async def listed(status: str) -> list[str]:
        answer = await reviewer.get("/api/requests", params={"status": status})
        return [request["id"] for request in answer.json()]

    assert await listed("open") == [third, first]
    assert await listed("rejected") == [second]


async def test_saving_without_a_change_leaves_no_trace(
    reviewer: AsyncClient, request_id: str
) -> None:
    before = await read(reviewer, request_id)
    same = {field: before[field] for field in ("category", "team", "reply")}
    assert (await save(reviewer, request_id, 2, same)).json() == before


@pytest.mark.parametrize(
    ("path", "target"),
    [
        (["approved"], "approved"),
        (["approved"], "rejected"),
        (["approved"], "open"),
        (["rejected"], "rejected"),
        (["rejected"], "approved"),
        ([], "open"),
    ],
)
async def test_other_steps_are_refused(
    reviewer: AsyncClient, request_id: str, path: list[str], target: str
) -> None:
    for status in path:
        await set_status(reviewer, request_id, 2, status)
    before = await read(reviewer, request_id)

    refused = await set_status(reviewer, request_id, before["version"], target)

    assert (refused.status_code, refused.json()) == (409, {"detail": "transition_not_allowed"})
    assert await read(reviewer, request_id) == before


async def test_a_decided_request_cannot_be_edited(reviewer: AsyncClient, request_id: str) -> None:
    await set_status(reviewer, request_id, 2, "approved")
    refused = await save(reviewer, request_id, 3, DRAFT)
    assert (refused.status_code, refused.json()) == (409, {"detail": "not_open"})


async def test_nobody_approves_a_text_they_have_not_seen(
    reviewer: AsyncClient, request_id: str
) -> None:
    await save(reviewer, request_id, 2, DRAFT)
    refused = await set_status(reviewer, request_id, 2, "approved")
    assert (refused.status_code, refused.json()) == (409, {"detail": "version_outdated"})


async def test_without_a_draft_there_is_nothing_to_approve(
    reviewer: AsyncClient, admin: asyncpg.Connection, request_id: str
) -> None:
    await admin.execute("UPDATE requests SET reply = NULL")
    refused = await set_status(reviewer, request_id, 2, "approved")
    assert (refused.status_code, refused.json()) == (409, {"detail": "draft_incomplete"})

    with pytest.raises(asyncpg.CheckViolationError):
        await admin.execute("UPDATE requests SET status = 'approved'")


async def test_only_one_of_two_simultaneous_approvals_goes_through(
    reviewer: AsyncClient, admin: asyncpg.Connection, request_id: str
) -> None:
    async def both_are_waiting() -> None:
        waiting = "SELECT count(*) FROM pg_locks WHERE NOT granted"
        while await admin.fetchval(waiting) < 2:  # noqa: ASYNC110 (the locks are in PostgreSQL)
            await asyncio.sleep(0.01)

    # Hold the row until both approvals have arrived at it, then let them go together.
    async with admin.transaction():
        await admin.execute("SELECT FROM requests FOR UPDATE")
        approvals = [
            asyncio.create_task(set_status(reviewer, request_id, 2, "approved")) for _ in range(2)
        ]
        await asyncio.wait_for(both_are_waiting(), timeout=5)
    responses = await asyncio.gather(*approvals)

    assert sorted(response.status_code for response in responses) == [200, 409]
    events = (await read(reviewer, request_id))["events"]
    assert [event["action"] for event in events].count("approved") == 1
