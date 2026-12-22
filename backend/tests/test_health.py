from httpx import ASGITransport, AsyncClient

from app.config import Settings
from app.main import create_app


async def test_health_reaches_the_database(anonymous: AsyncClient) -> None:
    response = await anonymous.get("/api/health")
    assert (response.status_code, response.json()) == (200, {"status": "ok"})


async def test_health_fails_without_the_database() -> None:
    app = create_app(Settings(database_url="postgresql+asyncpg://nobody@localhost:1/nowhere"))
    transport = ASGITransport(app, raise_app_exceptions=False)
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=transport, base_url="http://test") as client,
    ):
        assert (await client.get("/api/health")).status_code == 500
