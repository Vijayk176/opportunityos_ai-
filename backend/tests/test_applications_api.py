"""Application command center tests: ownership, state machine, transactions, optimistic concurrency.

Uses the seeded SAMPLE opportunities. Everything a test writes is rolled back afterwards.
"""
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, text

from app.main import app
from app.services import application_service

OPEN_SLUG = "sample-masters-scholarship-ai-germany"
EXPIRED_SLUG = "sample-programming-contest-expired"


def _login_new_student(client: TestClient) -> int:
    email = f"applicant-{uuid.uuid4().hex[:10]}@example.com"
    response = client.post(
        "/api/auth/register", json={"full_name": "Applicant", "email": email, "password": "Secret123"}
    )
    assert response.status_code == 201
    return response.json()["user"]["id"]


def _opp_id(db_conn: Connection, slug: str) -> int:
    return db_conn.execute(text("SELECT id FROM opportunities WHERE slug = :s"), {"s": slug}).scalar_one()


def _start(client: TestClient, db_conn: Connection, slug: str = OPEN_SLUG) -> dict:
    response = client.post("/api/applications", json={"opportunity_id": _opp_id(db_conn, slug)})
    assert response.status_code == 201, response.text
    return response.json()


def _count(db_conn: Connection, sql: str, **params) -> int:
    return db_conn.execute(text(sql), params).scalar_one()


def test_requires_login(client: TestClient) -> None:
    assert client.get("/api/applications").status_code == 401
    assert client.post("/api/applications", json={"opportunity_id": 1}).status_code == 401


def test_create_writes_application_event_and_audit(client: TestClient, db_conn: Connection) -> None:
    _login_new_student(client)
    body = _start(client, db_conn)
    assert body["status"] == "interested" and body["version"] == 1
    assert [e["event_type"] for e in body["events"]] == ["created"]
    assert "planning" in body["allowed_next_statuses"]
    assert _count(db_conn, "SELECT count(*) FROM audit_logs WHERE entity_type = 'application' "
                           "AND entity_id = :i AND action = 'application_created'", i=body["id"]) == 1


def test_cannot_track_same_opportunity_twice(client: TestClient, db_conn: Connection) -> None:
    _login_new_student(client)
    first = _start(client, db_conn)
    again = client.post("/api/applications", json={"opportunity_id": first["opportunity"]["id"]})
    assert again.status_code == 409
    assert again.json()["detail"]["application_id"] == first["id"]


def test_cannot_start_application_for_closed_or_missing(client: TestClient, db_conn: Connection) -> None:
    _login_new_student(client)
    closed = client.post("/api/applications", json={"opportunity_id": _opp_id(db_conn, EXPIRED_SLUG)})
    assert closed.status_code == 422
    assert client.post("/api/applications", json={"opportunity_id": 999999999}).status_code == 422


def test_status_change_is_recorded_atomically(client: TestClient, db_conn: Connection) -> None:
    _login_new_student(client)
    app_id = _start(client, db_conn)["id"]

    body = client.post(f"/api/applications/{app_id}/status",
                       json={"to_status": "submitted", "version": 1, "message": "Sent today"}).json()
    assert body["status"] == "submitted" and body["version"] == 2
    assert body["submitted_at"] is not None
    latest = body["events"][0]
    assert (latest["from_status"], latest["to_status"], latest["message"]) == ("interested", "submitted", "Sent today")
    assert _count(db_conn, "SELECT count(*) FROM audit_logs WHERE entity_id = :i "
                           "AND action = 'application_status_changed'", i=app_id) == 1


def test_invalid_transition_is_rejected(client: TestClient, db_conn: Connection) -> None:
    _login_new_student(client)
    app_id = _start(client, db_conn)["id"]
    response = client.post(f"/api/applications/{app_id}/status", json={"to_status": "accepted", "version": 1})
    assert response.status_code == 422
    assert _count(db_conn, "SELECT version FROM applications WHERE id = :i", i=app_id) == 1


def test_stale_version_returns_409_and_changes_nothing(client: TestClient, db_conn: Connection) -> None:
    """Optimistic concurrency: two tabs both read version 1; the second write must be refused."""
    _login_new_student(client)
    app_id = _start(client, db_conn)["id"]
    tab_a = client.post(f"/api/applications/{app_id}/status", json={"to_status": "planning", "version": 1})
    tab_b = client.post(f"/api/applications/{app_id}/status", json={"to_status": "in_progress", "version": 1})
    assert tab_a.status_code == 200
    assert tab_b.status_code == 409
    row = db_conn.execute(text("SELECT status, version FROM applications WHERE id = :i"), {"i": app_id}).one()
    assert tuple(row) == ("planning", 2)
    assert _count(db_conn, "SELECT count(*) FROM application_events WHERE application_id = :i "
                           "AND event_type = 'status_changed'", i=app_id) == 1


def test_failure_mid_transaction_rolls_everything_back(
    client: TestClient, db_conn: Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ACID demo: the UPDATE and the event INSERT succeed, then writing the audit row fails.

    The whole transaction must roll back: the status stays 'interested' and no event is left behind.
    """
    _login_new_student(client)
    app_id = _start(client, db_conn)["id"]

    def broken_audit(*args, **kwargs) -> None:
        raise RuntimeError("simulated crash while writing the audit log")

    monkeypatch.setattr(application_service.audit, "record", broken_audit)
    with TestClient(app, raise_server_exceptions=False) as failing_client:
        failing_client.cookies = client.cookies
        response = failing_client.post(f"/api/applications/{app_id}/status",
                                       json={"to_status": "planning", "version": 1})
    assert response.status_code == 500

    row = db_conn.execute(text("SELECT status, version FROM applications WHERE id = :i"), {"i": app_id}).one()
    assert tuple(row) == ("interested", 1)
    assert _count(db_conn, "SELECT count(*) FROM application_events WHERE application_id = :i "
                           "AND event_type = 'status_changed'", i=app_id) == 0


def test_other_students_cannot_see_or_change_it(client: TestClient, db_conn: Connection) -> None:
    _login_new_student(client)
    app_id = _start(client, db_conn)["id"]
    _login_new_student(client)  # now logged in as a different student
    assert client.get(f"/api/applications/{app_id}").status_code == 404
    assert client.post(f"/api/applications/{app_id}/status",
                       json={"to_status": "planning", "version": 1}).status_code == 404
    assert client.delete(f"/api/applications/{app_id}").status_code == 404
    assert client.get("/api/applications").json() == []


def test_notes_and_personal_deadline_update(client: TestClient, db_conn: Connection) -> None:
    _login_new_student(client)
    app_id = _start(client, db_conn)["id"]
    body = client.patch(f"/api/applications/{app_id}",
                        json={"version": 1, "notes": "  Ask Dr. Ali for a reference  ",
                              "personal_deadline": "2030-01-15"}).json()
    assert body["notes"] == "Ask Dr. Ali for a reference"
    assert body["personal_deadline"] == "2030-01-15" and body["version"] == 2
    assert {"note_updated", "deadline_changed"} <= {e["event_type"] for e in body["events"]}
    stale = client.patch(f"/api/applications/{app_id}", json={"version": 1, "notes": "old tab"})
    assert stale.status_code == 409


def test_tasks_checklist(client: TestClient, db_conn: Connection) -> None:
    _login_new_student(client)
    app_id = _start(client, db_conn)["id"]
    body = client.post(f"/api/applications/{app_id}/tasks",
                       json={"title": "Upload transcript", "task_type": "document"}).json()
    task = body["tasks"][0]
    assert body["tasks_total"] == 1 and body["tasks_done"] == 0

    body = client.patch(f"/api/applications/{app_id}/tasks/{task['id']}", json={"is_done": True}).json()
    assert body["tasks"][0]["is_done"] is True and body["tasks"][0]["completed_at"] is not None
    assert body["tasks_done"] == 1
    assert body["events"][0]["event_type"] == "task_completed"

    body = client.patch(f"/api/applications/{app_id}/tasks/{task['id']}", json={"is_done": False}).json()
    assert body["tasks"][0]["completed_at"] is None

    body = client.delete(f"/api/applications/{app_id}/tasks/{task['id']}").json()
    assert body["tasks"] == []
    assert client.post(f"/api/applications/{app_id}/tasks", json={"title": "   "}).status_code == 422


def test_delete_cascades_and_is_audited(client: TestClient, db_conn: Connection) -> None:
    _login_new_student(client)
    app_id = _start(client, db_conn)["id"]
    client.post(f"/api/applications/{app_id}/tasks", json={"title": "Write essay"})
    assert client.delete(f"/api/applications/{app_id}").status_code == 204
    assert _count(db_conn, "SELECT count(*) FROM application_tasks WHERE application_id = :i", i=app_id) == 0
    assert _count(db_conn, "SELECT count(*) FROM application_events WHERE application_id = :i", i=app_id) == 0
    assert _count(db_conn, "SELECT count(*) FROM audit_logs WHERE entity_id = :i "
                           "AND action = 'application_deleted'", i=app_id) == 1


def test_stats_and_detail_link(client: TestClient, db_conn: Connection) -> None:
    _login_new_student(client)
    soon = "sample-software-engineering-internship-singapore"  # seeded deadline: 10 days from seed time
    app_id = _start(client, db_conn, soon)["id"]
    client.post(f"/api/applications/{app_id}/tasks", json={"title": "Get passport copy"})
    stats = client.get("/api/applications/stats").json()
    assert stats["total"] == 1 and stats["active"] == 1 and stats["open_tasks"] == 1
    assert [s["status"] for s in stats["by_status"]][:3] == ["interested", "planning", "in_progress"]
    assert next(s["count"] for s in stats["by_status"] if s["status"] == "interested") == 1
    assert any(u["kind"] == "official" and u["application_id"] == app_id for u in stats["upcoming"])
    detail = client.get(f"/api/opportunities/{soon}").json()
    assert detail["application_id"] == app_id
