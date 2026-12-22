"""Suggesters prepare a draft. They never decide: only a reviewer can approve or reject."""

from dataclasses import dataclass
from typing import Protocol

from app.models import Category, Team
from app.schemas import Draft


@dataclass(frozen=True)
class Inquiry:
    sender_name: str
    subject: str
    body: str


class Suggester(Protocol):
    async def suggest(self, inquiry: Inquiry) -> Draft: ...


@dataclass(frozen=True)
class Rule:
    category: Category
    team: Team
    keywords: tuple[str, ...]
    answer: str


RULES = (
    Rule(
        Category.COMPLAINT,
        Team.SERVICE,
        ("defekt", "kaputt", "beschädigt", "reklamation", "funktioniert nicht"),
        "Es tut uns leid, dass etwas nicht in Ordnung ist. Wir prüfen den Fall und melden uns "
        "mit einem Lösungsvorschlag.",
    ),
    Rule(
        Category.INVOICE,
        Team.ACCOUNTING,
        ("rechnung", "mahnung", "gutschrift", "zahlung"),
        "Wir prüfen die Angaben zu Ihrer Rechnung und melden uns mit dem Ergebnis.",
    ),
    Rule(
        Category.APPOINTMENT,
        Team.OFFICE,
        ("termin", "verschieben", "uhrzeit"),
        "Wir prüfen, ob der gewünschte Termin möglich ist, und geben Ihnen Bescheid.",
    ),
    Rule(
        Category.OFFER,
        Team.SALES,
        ("angebot", "preis", "kostet", "kosten"),
        "Wir stellen Ihnen gern ein Angebot zusammen und melden uns, falls noch Angaben fehlen.",
    ),
)
NO_MATCH = Rule(
    Category.OTHER, Team.OFFICE, (), "Wir kümmern uns um Ihr Anliegen und melden uns bei Ihnen."
)


class RuleSuggester:
    """The first matching rule wins, so the order of RULES is the priority."""

    async def suggest(self, inquiry: Inquiry) -> Draft:
        text = f"{inquiry.subject}\n{inquiry.body}".lower()
        rule = next((r for r in RULES if any(word in text for word in r.keywords)), NO_MATCH)
        reply = (
            f"Guten Tag {inquiry.sender_name},\n\n"
            f"vielen Dank für Ihre Nachricht. {rule.answer}\n\n"
            "Freundliche Grüße"
        )
        return Draft(category=rule.category, team=rule.team, reply=reply)
