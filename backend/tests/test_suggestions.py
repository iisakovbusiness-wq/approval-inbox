"""Rules, model and the fallback between them. The model is always a stub, no call leaves here."""

import asyncio
import json
from collections.abc import Callable
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.models import Category, Team
from app.schemas import Draft
from app.suggestions import (
    Inquiry,
    ModelSuggester,
    RuleSuggester,
    Suggester,
    Suggestion,
    SuggestionService,
)
from tests.conftest import DemoTenant, deliver

INQUIRY = Inquiry("Clara Muster", "Frage zur Rechnung", "Bitte prüfen Sie die Rechnung.")
DRAFT = {"category": "invoice", "team": "accounting", "reply": "Wir prüfen das."}


def model_message(text: str, stop_reason: str = "end_turn") -> httpx.Response:
    content = [{"type": "thinking", "thinking": ""}, {"type": "text", "text": text}]
    return httpx.Response(200, json={"stop_reason": stop_reason, "content": content})


def model_with(answer: Callable[[httpx.Request], httpx.Response]) -> ModelSuggester:
    transport = httpx.MockTransport(answer)
    return ModelSuggester(
        httpx.AsyncClient(transport=transport, base_url="https://model.test"), "test-model"
    )


@pytest.mark.parametrize(
    ("subject", "category", "team"),
    [
        ("Bremse DEFEKT", Category.COMPLAINT, Team.SERVICE),
        ("Frage zur Schlussrechnung", Category.INVOICE, Team.ACCOUNTING),
        ("Termin verschieben", Category.APPOINTMENT, Team.OFFICE),
        ("Was kostet ein Ersatzteil?", Category.OFFER, Team.SALES),
        ("Öffnungszeiten", Category.OTHER, Team.OFFICE),
        ("Rechnung für das defekte Rad", Category.COMPLAINT, Team.SERVICE),
    ],
)
async def test_rules_pick_category_and_team(subject: str, category: Category, team: Team) -> None:
    draft = await RuleSuggester().suggest(Inquiry("Clara Muster", subject, "Guten Tag"))
    assert (draft.category, draft.team) == (category, team)
    assert draft.reply.startswith("Guten Tag Clara Muster,")


async def test_the_model_gets_the_inquiry_as_data_and_answers_in_the_schema() -> None:
    sent: list[dict[str, Any]] = []

    def answer(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return model_message(json.dumps(DRAFT))

    suggestion = await SuggestionService(model_with(answer), timeout_seconds=1).suggest(INQUIRY)

    assert suggestion == Suggestion(Draft.model_validate(DRAFT), "model")
    assert json.loads(sent[0]["messages"][0]["content"])["subject"] == "Frage zur Rechnung"
    assert sent[0]["output_config"]["format"]["type"] == "json_schema"


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        (httpx.Response(500), "http_error"),
        (httpx.Response(200, text="<html>"), "invalid_answer"),
        (model_message("Gern! Hier ist mein Vorschlag"), "invalid_answer"),
        (model_message(json.dumps(DRAFT | {"category": "gossip"})), "invalid_answer"),
        (model_message(json.dumps(DRAFT | {"reply": "  "})), "invalid_answer"),
        (model_message(json.dumps(DRAFT), stop_reason="max_tokens"), "invalid_answer"),
        (model_message("", stop_reason="refusal"), "invalid_answer"),
    ],
)
async def test_rules_step_in_when_the_answer_is_unusable(
    answer: httpx.Response, reason: str
) -> None:
    service = SuggestionService(model_with(lambda _: answer), timeout_seconds=1)
    suggestion = await service.suggest(INQUIRY)
    assert (suggestion.source, suggestion.fallback_reason) == ("rules", reason)
    assert suggestion.draft == await RuleSuggester().suggest(INQUIRY)


async def test_rules_step_in_when_the_model_is_unreachable() -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("no route", request=request)

    suggestion = await SuggestionService(model_with(refuse), timeout_seconds=1).suggest(INQUIRY)
    assert suggestion.fallback_reason == "http_error"


class SlowSuggester:
    async def suggest(self, inquiry: Inquiry) -> Draft:
        await asyncio.sleep(60)
        raise AssertionError("the deadline should have ended this")


async def test_rules_step_in_after_the_deadline() -> None:
    suggestion = await SuggestionService(SlowSuggester(), timeout_seconds=0.01).suggest(INQUIRY)
    assert (suggestion.source, suggestion.fallback_reason) == ("rules", "timeout")


async def test_the_audit_trail_names_source_and_fallback(
    app: FastAPI, reviewer: AsyncClient, tenants: tuple[DemoTenant, DemoTenant]
) -> None:
    app.state.suggestions = SuggestionService(SlowSuggester(), timeout_seconds=0.01)
    request_id = await deliver(reviewer, tenants[0])

    request = (await reviewer.get(f"/api/requests/{request_id}")).json()
    assert [event["action"] for event in request["events"]] == ["received", "suggested"]
    assert request["events"][1]["details"] == {"source": "rules", "fallback_reason": "timeout"}
    assert request["category"] == "invoice"


@pytest.mark.parametrize("reply", [None, ""])
async def test_the_database_refuses_an_approval_without_a_reply(
    anonymous: AsyncClient,
    admin: asyncpg.Connection,
    tenants: tuple[DemoTenant, DemoTenant],
    reply: str | None,
) -> None:
    await deliver(anonymous, tenants[0])
    await admin.execute("UPDATE requests SET reply = $1", reply)
    with pytest.raises(asyncpg.CheckViolationError):
        await admin.execute("UPDATE requests SET status = 'approved'")


class SuggesterThatIsTooLate:
    """A reviewer finishes the draft while the model is still thinking."""

    def __init__(self, reviewer: AsyncClient) -> None:
        self.reviewer = reviewer

    async def suggest(self, inquiry: Inquiry) -> Draft:
        request = (await self.reviewer.get("/api/requests")).json()[0]
        draft = DRAFT | {"reply": "Von Hand geschrieben."}
        saved = await self.reviewer.put(
            f"/api/requests/{request['id']}/draft", json={"version": 1, "draft": draft}
        )
        assert saved.status_code == 200
        return Draft.model_validate(DRAFT)


async def test_a_late_suggestion_does_not_overwrite_the_reviewer(
    app: FastAPI, reviewer: AsyncClient, tenants: tuple[DemoTenant, DemoTenant]
) -> None:
    late: Suggester = SuggesterThatIsTooLate(reviewer)
    app.state.suggestions = SuggestionService(late, timeout_seconds=5)
    request_id = await deliver(reviewer, tenants[0])

    request = (await reviewer.get(f"/api/requests/{request_id}")).json()
    assert request["reply"] == "Von Hand geschrieben."
    assert [event["action"] for event in request["events"]] == ["received", "edited"]
