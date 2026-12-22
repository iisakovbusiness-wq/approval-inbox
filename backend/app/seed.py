"""Demo data: two invented tenants with a few requests. Run with `python -m app.seed`.

Needs the owner role, because the app role cannot create tenants. It runs on every start, so it only
adds what is missing and leaves the rest as it is.
"""

import asyncio

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app import inbox
from app.config import Settings
from app.db import Database
from app.models import Status, Tenant
from app.schemas import RequestIn
from app.security import hash_key
from app.suggestions import Inquiry, SuggestionService

REVIEWER = "Jana Beispiel"

# Tenant name, access code, webhook key.
TENANTS = (
    ("Fahrradhaus Beispiel", "fahrrad-demo", "fahrrad-webhook-demo"),
    ("Buchhandlung Muster", "buch-demo", "buch-webhook-demo"),
)

# Tenant, sender, subject, body and the status a reviewer has already set.
REQUESTS = (
    (
        "Fahrradhaus Beispiel",
        "Web Turbo Beispiel",
        "Mehr Besucher für Ihre Website",
        "Hallo,\n\nwir bringen Sie in vier Wochen auf Platz eins der Suchergebnisse. "
        "Antworten Sie noch heute und sichern Sie sich den Sonderpreis.",
        Status.REJECTED,
    ),
    (
        "Fahrradhaus Beispiel",
        "Oskar Muster",
        "Termin am Donnerstag verschieben",
        "Guten Tag,\n\nleider schaffe ich es am Donnerstag um 9 Uhr nicht zur Inspektion. "
        "Geht auch Freitag nach 15 Uhr?\n\nViele Grüße\nOskar Muster",
        Status.APPROVED,
    ),
    (
        "Fahrradhaus Beispiel",
        "Nora Probe",
        "Ladezeiten vor dem Geschäft",
        "Hallo,\n\nwir liefern am Mittwoch zwei Paletten Zubehör. "
        "Bis wann darf der Lkw vor Ihrem Geschäft halten?\n\nBeste Grüße\nNora Probe",
        Status.OPEN,
    ),
    (
        "Fahrradhaus Beispiel",
        "Verein Testweg",
        "Angebot für acht Lastenräder",
        "Guten Tag,\n\nunser Verein möchte acht Lastenräder leihen, von Mai bis September. "
        "Bitte schicken Sie uns ein Angebot mit Wartung.\n\nViele Grüße\nVerein Testweg",
        Status.OPEN,
    ),
    (
        "Fahrradhaus Beispiel",
        "Emil Testmann",
        "Frage zur Rechnung 2026-118",
        "Guten Tag,\n\nauf der Rechnung 2026-118 steht eine neue Kette für 38 Euro. Vereinbart "
        "war nur das Einstellen der Schaltung, und die alte Kette ist noch am Rad. "
        "Können Sie das bitte prüfen?\n\nFreundliche Grüße\nEmil Testmann",
        Status.OPEN,
    ),
    (
        "Fahrradhaus Beispiel",
        "Clara Muster",
        "Hintere Bremse nach der Inspektion defekt",
        "Guten Tag,\n\nseit der Inspektion am Montag schleift die hintere Bremse, und bei starkem "
        "Bremsen lässt sich der Hebel bis zum Lenker ziehen. Ich fahre mit dem Rad jeden Tag zur "
        "Arbeit. Wie bekomme ich das schnell in Ordnung?\n\nViele Grüße\nClara Muster",
        Status.OPEN,
    ),
    (
        "Buchhandlung Muster",
        "Lesekreis Beispielstadt",
        "Termin für eine Lesung im März",
        "Guten Tag,\n\nwir suchen für März einen Abend für eine Lesung mit etwa 30 Gästen. "
        "Welche Tage sind bei Ihnen noch frei?\n\nHerzliche Grüße\nLesekreis Beispielstadt",
        Status.OPEN,
    ),
    (
        "Buchhandlung Muster",
        "Ida Probe",
        "Bildband mit beschädigtem Einband",
        "Hallo,\n\nder Bildband ist heute angekommen, aber der Einband ist an einer Ecke "
        "eingerissen. Er war als Geschenk gedacht. Kann ich ihn umtauschen?\n\nGruß\nIda Probe",
        Status.OPEN,
    ),
)


async def seed(database: Database) -> None:
    suggestions = SuggestionService(model=None, timeout_seconds=1)
    async with database.transaction() as session:
        for name, access_code, webhook_key in TENANTS:
            await session.execute(
                insert(Tenant)
                .values(
                    name=name,
                    access_code_hash=hash_key(access_code),
                    webhook_key_hash=hash_key(webhook_key),
                )
                .on_conflict_do_nothing()
            )
        tenant_ids = {tenant.name: tenant.id for tenant in await session.scalars(select(Tenant))}

    for number, (tenant, sender, subject, body, status) in enumerate(REQUESTS, start=1001):
        payload = RequestIn(
            external_id=f"DEMO-{number}",
            sender_name=sender,
            sender_email=f"{sender.lower().replace(' ', '.')}@example.com",
            subject=subject,
            body=body,
        )
        suggestion = await suggestions.suggest(Inquiry(sender, subject, body))
        async with database.tenant_transaction(tenant_ids[tenant]) as session:
            request_id, is_new = await inbox.receive(session, payload)
            if not is_new:
                continue
            await inbox.add_suggestion(session, request_id, suggestion)
            if status is not Status.OPEN:
                await inbox.change_status(session, request_id, 2, status, REVIEWER)


async def main() -> None:
    database = Database(Settings().database_url)
    await seed(database)
    await database.dispose()


if __name__ == "__main__":
    asyncio.run(main())
