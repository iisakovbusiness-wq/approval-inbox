from datetime import UTC, datetime, timedelta
from io import BytesIO

from docx import Document
from httpx import AsyncClient

from tests.conftest import DemoTenant, deliver


async def test_the_word_file_holds_the_released_text_and_the_trail(
    reviewer: AsyncClient, tenants: tuple[DemoTenant, DemoTenant]
) -> None:
    request_id = await deliver(reviewer, tenants[0], subject="Rechnung für Öl & <Kette>")
    url = f"/api/requests/{request_id}"

    too_early = await reviewer.get(f"{url}/document")
    assert (too_early.status_code, too_early.json()) == (409, {"detail": "not_approved"})

    await reviewer.post(f"{url}/status", json={"version": 2, "status": "approved"})
    response = await reviewer.get(f"{url}/document")
    assert response.headers["content-disposition"].endswith(
        f'filename="freigabe-{request_id}.docx"'
    )

    document = Document(BytesIO(response.content))
    paragraphs = [paragraph.text for paragraph in document.paragraphs]
    reply = (await reviewer.get(url)).json()["reply"]
    assert paragraphs[0] == "Rechnung für Öl & <Kette>"
    assert paragraphs[paragraphs.index("Freigegebene Antwort") + 1] == reply

    facts, trail = document.tables
    assert facts.cell(2, 1).text == "Rechnung"
    assert [row.cells[1].text for row in trail.rows] == [
        "Eingegangen: Webhook",
        "Vorschlag erstellt: Vorschlagsdienst",
        "Freigegeben: Jana",
    ]

    # The template that python-docx starts from was made in 2013.
    for date in (document.core_properties.created, document.core_properties.modified):
        assert date is not None
        assert abs(datetime.now(UTC) - date) < timedelta(minutes=1)
