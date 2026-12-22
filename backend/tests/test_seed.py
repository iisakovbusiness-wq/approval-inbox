import asyncpg

from app.db import Database
from app.seed import seed
from tests.conftest import OWNER_URL

ROWS = """
    SELECT (SELECT count(*) FROM tenants),
           (SELECT count(*) FROM requests),
           (SELECT count(*) FROM audit_events WHERE action = 'received')
"""


async def test_demo_data_is_complete_after_every_start(admin: asyncpg.Connection) -> None:
    await admin.execute("TRUNCATE tenants CASCADE")
    database = Database(OWNER_URL)

    await seed(database)
    await seed(database)
    assert tuple(await admin.fetchrow(ROWS)) == (2, 8, 8)

    # The first start broke off after the tenants.
    await admin.execute("TRUNCATE requests CASCADE")
    await seed(database)
    assert tuple(await admin.fetchrow(ROWS)) == (2, 8, 8)

    await database.dispose()
