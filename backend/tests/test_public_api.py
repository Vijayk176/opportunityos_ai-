"""API tests for public endpoints."""
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db.session import engine
from app.main import app

client = TestClient(app)


def test_public_stats_match_database() -> None:
    response = client.get("/api/public/stats")
    assert response.status_code == 200
    body = response.json()

    with engine.connect() as conn:
        expected_open = conn.execute(
            text("SELECT count(*) FROM v_opportunities_public WHERE NOT is_expired")
        ).scalar_one()
    assert body["open_opportunities"] == expected_open  # computed, not hardcoded
    assert set(body) == {
        "open_opportunities", "expired_opportunities", "categories", "countries",
        "fully_funded_open", "sample_data_only",
    }


def test_cors_allows_frontend_origin() -> None:
    response = client.options(
        "/api/public/stats",
        headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"},
    )
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"
