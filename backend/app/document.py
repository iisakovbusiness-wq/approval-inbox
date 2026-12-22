"""The approved request as a Word file: inquiry, released reply and audit trail."""

from datetime import UTC, datetime
from io import BytesIO
from zoneinfo import ZoneInfo

from docx import Document
from docx.document import Document as WordDocument
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from app.models import Action, Category, Team
from app.schemas import RequestDetail

MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

LOCAL_TIME = ZoneInfo("Europe/Berlin")

CATEGORY_LABELS = {
    Category.APPOINTMENT: "Termin",
    Category.COMPLAINT: "Reklamation",
    Category.INVOICE: "Rechnung",
    Category.OFFER: "Angebot",
    Category.OTHER: "Sonstiges",
}
TEAM_LABELS = {
    Team.ACCOUNTING: "Buchhaltung",
    Team.OFFICE: "Büro",
    Team.SALES: "Vertrieb",
    Team.SERVICE: "Kundendienst",
}
ACTION_LABELS = {
    Action.RECEIVED: "Eingegangen",
    Action.SUGGESTED: "Vorschlag erstellt",
    Action.EDITED: "Bearbeitet",
    Action.APPROVED: "Freigegeben",
    Action.REJECTED: "Abgelehnt",
    Action.REOPENED: "Wieder geöffnet",
}


def build_document(request: RequestDetail) -> bytes:
    document = Document()
    _set_defaults(document, title=request.subject)

    document.add_heading(request.subject, level=1)
    _add_table(
        document,
        [
            ("Absender", f"{request.sender_name} <{request.sender_email}>"),
            ("Eingegangen", _local(request.received_at)),
            ("Kategorie", CATEGORY_LABELS[request.category] if request.category else ""),
            ("Zuständig", TEAM_LABELS[request.team] if request.team else ""),
        ],
    )
    document.add_heading("Freigegebene Antwort", level=2)
    document.add_paragraph(request.reply or "")
    document.add_heading("Anfrage", level=2)
    document.add_paragraph(request.body)
    document.add_heading("Protokoll", level=2)
    _add_table(
        document,
        [
            (_local(event.created_at), f"{ACTION_LABELS[event.action]}: {event.actor}")
            for event in request.events
        ],
    )

    file = BytesIO()
    document.save(file)
    return file.getvalue()


def _set_defaults(document: WordDocument, title: str) -> None:
    document.core_properties.title = title
    document.core_properties.author = "Freigabe-Eingang"
    document.core_properties.comments = ""
    document.core_properties.created = document.core_properties.modified = datetime.now(UTC)

    page = document.sections[0]
    page.page_width, page.page_height = Cm(21), Cm(29.7)

    normal = document.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(6)
    language = OxmlElement("w:lang")
    language.set(qn("w:val"), "de-DE")
    normal.element.get_or_add_rPr().append(language)

    for level, size in ((1, 18), (2, 13)):
        heading = document.styles[f"Heading {level}"]
        heading.font.size = Pt(size)
        heading.font.color.rgb = RGBColor(0x1A, 0x3D, 0x2A)


def _add_table(document: WordDocument, rows: list[tuple[str, str]]) -> None:
    table = document.add_table(rows=0, cols=2)
    for label, value in rows:
        cells = table.add_row().cells
        cells[0].width, cells[1].width = Cm(4.6), Cm(10)
        cells[0].text, cells[1].text = label, value


def _local(moment: datetime) -> str:
    return moment.astimezone(LOCAL_TIME).strftime("%d.%m.%Y, %H:%M Uhr")
