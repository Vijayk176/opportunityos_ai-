"""Admin listing management: RBAC, validation, optimistic concurrency (Admin A / Admin B), status life cycle,
verification workflow, official sources and document review. Everything is rolled back after each test."""
import uuid
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, text

from app.ai.embeddings import HashingProvider
from app.api.admin import optional_provider
from app.api.recommendations import get_embedding_provider
from app.core.config import get_settings
from app.core.security import hash_password
from app.main import app
from tests.test_rag import guidelines_pdf

PROVIDER = HashingProvider()


@pytest.fixture(autouse=True)
def overrides(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Generator[None, None, None]:
    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path / "uploads")
    app.dependency_overrides[optional_provider] = lambda: PROVIDER
    app.dependency_overrides[get_embedding_provider] = lambda: PROVIDER
    yield
    app.dependency_overrides.pop(optional_provider, None)
    app.dependency_overrides.pop(get_embedding_provider, None)


def _admin(client: TestClient, db_conn: Connection, name: str = "Admin A") -> int:
    email = f"adm-{uuid.uuid4().hex[:8]}@example.com"
    uid = db_conn.execute(text("INSERT INTO users (email, password_hash, full_name, role) "
                               "VALUES (:e, :h, :n, 'admin') RETURNING id"),
                          {"e": email, "h": hash_password("Admin1234"), "n": name}).scalar_one()
    client.cookies.clear()
    assert client.post("/api/auth/login", json={"email": email, "password": "Admin1234"}).status_code == 200
    return uid


def _org(db_conn: Connection) -> int:
    return db_conn.execute(text("SELECT id FROM organizations ORDER BY id LIMIT 1")).scalar_one()


def _payload(db_conn: Connection, **extra) -> dict:
    return {
        "title": "Test Research Grant for Data Science", "summary": "A grant for testing.",
        "description": "This listing exists only inside a test transaction and is rolled back.",
        "category_slug": "postgraduate-scholarships", "organization_id": _org(db_conn),
        "country_code": "de", "funding_type": "fully_funded",
        "deadline_at": (datetime.now(UTC) + timedelta(days=30)).isoformat(), "deadline_timezone": "Europe/Berlin",
        "application_url": "https://example.org/apply", "degree_levels": ["master"],
        "field_slugs": ["computer-science"],
        "rules": [{"rule_type": "min_cgpa", "operator": "gte", "value_numeric": "3.0", "value_scale": "4.0",
                   "description": "Minimum CGPA of 3.0 on a 4.0 scale."},
                  {"rule_type": "nationality", "operator": "in", "countries": ["pk", "BD"],
                   "description": "Citizens of Pakistan or Bangladesh."}],
        **extra,
    }


def _create(client: TestClient, db_conn: Connection, **extra) -> dict:
    r = client.post("/api/admin/opportunities", json=_payload(db_conn, **extra))
    assert r.status_code == 201, r.text
    return r.json()


def _edit(client: TestClient, db_conn: Connection, listing: dict, version: int | None = None, **changes):
    body = {**_payload(db_conn), "title": listing["title"], "deadline_at": listing["deadline_at"],
            "version": version or listing["version"], **changes}
    return client.put(f"/api/admin/opportunities/{listing['id']}", json=body)


def test_students_cannot_use_admin_endpoints(client: TestClient, db_conn: Connection) -> None:
    client.post("/api/auth/register", json={"full_name": "Student", "email": f"s-{uuid.uuid4().hex[:8]}@example.com",
                                            "password": "Secret123"})
    assert client.get("/api/admin/opportunities").status_code == 403
    assert client.post("/api/admin/opportunities", json=_payload(db_conn)).status_code == 403
    client.cookies.clear()
    assert client.get("/api/admin/opportunities").status_code == 401


def test_create_starts_as_unverified_draft_with_unique_slug(client: TestClient, db_conn: Connection) -> None:
    _admin(client, db_conn)
    first, second = _create(client, db_conn), _create(client, db_conn)
    assert first["status"] == "draft" and first["verification_status"] == "unverified" and first["version"] == 1
    assert first["slug"] == "test-research-grant-for-data-science" and second["slug"].endswith("-2")
    assert first["country_code"] == "DE" and first["rules"][1]["countries"] == ["BD", "PK"]
    assert first["embedding_model"] == PROVIDER.name  # embedded right after creation
    # Drafts are invisible to the public
    assert client.get(f"/api/opportunities/{first['slug']}").status_code == 404


@pytest.mark.parametrize("change, message", [
    ({"category_slug": "nope"}, "Unknown category"),
    ({"is_rolling": True}, "rolling"),
    ({"rules": [{"rule_type": "nationality", "operator": "in", "description": "Citizens only."}]}, "country"),
    ({"rules": [{"rule_type": "min_cgpa", "operator": "gte", "value_numeric": "5", "value_scale": "4",
                 "description": "Impossible."}]}, "higher than the scale"),
    ({"country_code": "XX"}, "Unknown country"),
    ({"application_url": "javascript:alert(1)"}, "string"),
    ({"deadline_timezone": "Mars/Base"}, "time zone"),
])
def test_validation_messages(client: TestClient, db_conn: Connection, change: dict, message: str) -> None:
    _admin(client, db_conn)
    r = client.post("/api/admin/opportunities", json=_payload(db_conn, **change))
    assert r.status_code == 422 and message.lower() in r.text.lower(), r.text


def test_edit_bumps_version_replaces_rules_and_reembeds(client: TestClient, db_conn: Connection) -> None:
    _admin(client, db_conn)
    listing = _create(client, db_conn)
    db_conn.execute(text("UPDATE opportunities SET embedding_model = 'old-model' WHERE id = :i"), {"i": listing["id"]})
    r = _edit(client, db_conn, listing, description="A completely new description about robotics research.",
              rules=[{"rule_type": "language", "operator": "text", "value_text": "IELTS 6.5",
                      "description": "IELTS 6.5 overall."}])
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["version"] == 2 and [x["rule_type"] for x in body["rules"]] == ["language"]
    assert body["embedding_model"] == PROVIDER.name  # text changed -> vector rebuilt
    changed = db_conn.execute(text("SELECT new_data FROM audit_logs WHERE entity_id = :i AND action = "
                                   "'opportunity_updated'"), {"i": listing["id"]}).scalar_one()["changed_fields"]
    assert set(changed) == {"description", "rules"}


def test_admin_a_and_admin_b_conflict(client: TestClient, db_conn: Connection) -> None:
    """Both admins open version 1. A saves first. B's save must be refused, not silently overwrite A."""
    _admin(client, db_conn, "Admin A")
    listing = _create(client, db_conn)
    assert _edit(client, db_conn, listing, version=1, summary="Admin A's summary").status_code == 200
    _admin(client, db_conn, "Admin B")
    r = _edit(client, db_conn, listing, version=1, summary="Admin B's summary")
    assert r.status_code == 409
    detail = r.json()["detail"]
    assert detail["current_version"] == 2 and detail["updated_by"] == "Admin A"
    saved = db_conn.execute(text("SELECT summary, version FROM opportunities WHERE id = :i"),
                            {"i": listing["id"]}).one()
    assert tuple(saved) == ("Admin A's summary", 2)  # B's change was NOT applied, A's was not lost
    # B reloads (version 2) and tries again: accepted
    assert _edit(client, db_conn, listing, version=2, summary="Admin B's summary").json()["version"] == 3


def test_status_life_cycle(client: TestClient, db_conn: Connection) -> None:
    _admin(client, db_conn)
    listing = _create(client, db_conn)
    r = client.post(f"/api/admin/opportunities/{listing['id']}/status", json={"to_status": "published", "version": 1})
    assert r.status_code == 200 and r.json()["status"] == "published" and r.json()["published_at"]
    assert client.get(f"/api/opportunities/{listing['slug']}").status_code == 200  # now public
    r = client.post(f"/api/admin/opportunities/{listing['id']}/status", json={"to_status": "draft", "version": 2})
    assert r.status_code == 422  # published -> draft is not allowed; archive instead
    r = client.post(f"/api/admin/opportunities/{listing['id']}/status", json={"to_status": "archived", "version": 1})
    assert r.status_code == 409  # stale version
    r = client.post(f"/api/admin/opportunities/{listing['id']}/status", json={"to_status": "archived", "version": 2})
    assert r.json()["status"] == "archived"
    assert client.get(f"/api/opportunities/{listing['slug']}").status_code == 404


def test_cannot_publish_after_the_deadline(client: TestClient, db_conn: Connection) -> None:
    _admin(client, db_conn)
    listing = _create(client, db_conn)
    db_conn.execute(text("UPDATE opportunities SET deadline_at = now() - interval '1 day' WHERE id = :i"),
                    {"i": listing["id"]})
    r = client.post(f"/api/admin/opportunities/{listing['id']}/status", json={"to_status": "published", "version": 1})
    assert r.status_code == 422 and "deadline" in r.text


def test_verification_workflow(client: TestClient, db_conn: Connection) -> None:
    _admin(client, db_conn)
    listing = _create(client, db_conn)
    url = f"/api/admin/opportunities/{listing['id']}"
    r = client.post(f"{url}/verification", json={"action": "verified", "note": "Checked it.", "version": 1})
    assert r.status_code == 422 and "source" in r.text  # verified only against a source
    body = client.post(f"{url}/sources", json={"url": "https://example.org/official", "source_type":
                                               "official_webpage", "is_primary": True}).json()
    source_id = body["sources"][0]["id"]
    r = client.post(f"{url}/verification", json={"action": "verified", "note": "Matches the official page.",
                                                 "source_id": source_id, "version": 1})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["verification_status"] == "verified" and body["last_verified_at"]
    assert body["sources"][0]["last_checked_at"] and body["verification_events"][0]["action"] == "verified"
    # A wording change keeps "verified"...
    body = _edit(client, db_conn, body, summary="Clearer wording.").json()
    assert body["verification_status"] == "verified"
    # ...but changing a key fact (deadline) sends it back to review, with a history entry
    later = (datetime.now(UTC) + timedelta(days=60)).isoformat()
    body = _edit(client, db_conn, body, summary="Clearer wording.", deadline_at=later).json()
    assert body["verification_status"] == "needs_review"
    assert body["verification_events"][0]["action"] == "marked_needs_review"
    assert "deadline_at" in body["verification_events"][0]["note"]


def test_sample_listings_can_never_be_verified(client: TestClient, db_conn: Connection) -> None:
    _admin(client, db_conn)
    sample = db_conn.execute(text("SELECT id, version FROM opportunities WHERE is_sample_data LIMIT 1")).one()
    source = db_conn.execute(text("SELECT id FROM official_sources WHERE opportunity_id = :i LIMIT 1"),
                             {"i": sample.id}).scalar()
    r = client.post(f"/api/admin/opportunities/{sample.id}/verification",
                    json={"action": "verified", "note": "Trying anyway.", "source_id": source,
                          "version": sample.version})
    assert r.status_code == 422 and "fictional" in r.text


def test_only_one_primary_source(client: TestClient, db_conn: Connection) -> None:
    _admin(client, db_conn)
    listing = _create(client, db_conn)
    url = f"/api/admin/opportunities/{listing['id']}/sources"
    client.post(url, json={"url": "https://example.org/a", "source_type": "official_webpage", "is_primary": True})
    body = client.post(url, json={"url": "https://example.org/b", "source_type": "official_pdf",
                                  "is_primary": True}).json()
    assert [(s["url"], s["is_primary"]) for s in body["sources"]] == [
        ("https://example.org/b", True), ("https://example.org/a", False)]
    dup = client.post(url, json={"url": "https://example.org/a", "source_type": "other"})
    assert dup.status_code == 422 and "already" in dup.text
    removed = client.delete(f"{url}/{body['sources'][1]['id']}").json()
    assert len(removed["sources"]) == 1


def test_document_review_and_delete(client: TestClient, db_conn: Connection) -> None:
    _admin(client, db_conn)
    listing = _create(client, db_conn)
    client.post(f"/api/admin/opportunities/{listing['id']}/status", json={"to_status": "published", "version": 1})
    up = client.post("/api/admin/documents", files={"file": ("g.pdf", guidelines_pdf(), "application/pdf")},
                     data={"opportunity_id": str(listing["id"])}).json()
    row = next(d for d in client.get("/api/admin/documents").json() if d["id"] == up["id"])
    assert row["chunk_count"] == 2 and row["review_status"] == "approved" and row["opportunity_title"]
    public = f"/api/opportunities/{listing['slug']}/documents"
    assert len(client.get(public).json()) == 1
    assert client.patch(f"/api/admin/documents/{up['id']}", json={"review_status": "rejected"}).status_code == 204
    assert client.get(public).json() == []
    stored = db_conn.execute(text("SELECT storage_path FROM knowledge_documents WHERE id = :i"),
                             {"i": up["id"]}).scalar_one()
    assert client.delete(f"/api/admin/documents/{up['id']}").status_code == 204
    assert db_conn.execute(text("SELECT count(*) FROM document_chunks WHERE document_id = :i"),
                           {"i": up["id"]}).scalar_one() == 0  # ON DELETE CASCADE
    assert not (get_settings().upload_dir / stored).exists()
    assert client.delete(f"/api/admin/documents/{up['id']}").status_code == 404


def test_overview_counts_come_from_the_database(client: TestClient, db_conn: Connection) -> None:
    _admin(client, db_conn)
    before = client.get("/api/admin/overview").json()
    _create(client, db_conn)
    after = client.get("/api/admin/overview").json()
    assert after["listings_by_status"].get("draft", 0) == before["listings_by_status"].get("draft", 0) + 1
    assert after["users_by_role"]["admin"] >= 1
    ref = client.get("/api/admin/reference").json()
    assert any(" › " in c["label"] for c in ref["categories"]) and ref["organizations"]
