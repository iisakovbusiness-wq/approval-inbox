from httpx import AsyncClient


async def test_health_reaches_the_database(anonymous: AsyncClient) -> None:
    response = await anonymous.get("/api/health")
    assert (response.status_code, response.json()) == (200, {"status": "ok"})
