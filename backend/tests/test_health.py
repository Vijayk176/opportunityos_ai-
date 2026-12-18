"""Integration test: needs the Docker database running (docker compose up -d)."""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_reports_database_connected() -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert body["postgres_version"].startswith("17")
