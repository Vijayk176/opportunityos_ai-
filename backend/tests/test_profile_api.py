"""Profile API + personal eligibility API (rolled back after each test)."""
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import Connection, text

PHD_SLUG = "sample-south-asia-phd-fellowship"  # PhD; nationality PK/BD/NP/LK; CGPA >= 3.20/4.00

FULL_PROFILE = {
    "degree_level_code": "master", "academic_field_slug": "computer-science",
    "institution_name": "  Sample   University ", "cgpa": "3.50", "cgpa_scale": "4.00", "graduation_year": 2027,
    "nationality_code": "pk", "residence_country_code": "PK",
    "interests_text": "Machine learning and databases",
    "preferred_countries": ["de", "GB", "DE"], "preferred_categories": ["scholarships"],
    "funding_preference": "fully_funded",
}


def _login(client: TestClient) -> int:
    r = client.post("/api/auth/register", json={
        "full_name": "Profile Tester", "email": f"p-{uuid.uuid4().hex[:10]}@example.com", "password": "Secret123"})
    assert r.status_code == 201
    return r.json()["user"]["id"]


def test_new_student_profile_is_empty(client: TestClient) -> None:
    _login(client)
    body = client.get("/api/me/profile").json()
    assert body["completeness"] == 0 and "CGPA" in body["missing_fields"]
    assert body["cgpa_scale"] == "4.00" and body["preferred_countries"] == []


def test_update_profile_normalizes_and_audits(client: TestClient, db_conn: Connection) -> None:
    uid = _login(client)
    body = client.put("/api/me/profile", json=FULL_PROFILE).json()
    assert body["completeness"] == 100
    assert body["institution_name"] == "Sample University"
    assert body["nationality_code"] == "PK"
    assert body["preferred_countries"] == ["DE", "GB"]  # upper-cased, de-duplicated, sorted
    audit = db_conn.execute(text("SELECT new_data FROM audit_logs WHERE entity_id = :u AND action = 'profile_updated'"),
                            {"u": uid}).scalar_one()
    assert "cgpa" in audit["changed_fields"] and "3.50" not in str(audit)  # which fields, never the values


def test_profile_validation(client: TestClient) -> None:
    _login(client)
    assert client.put("/api/me/profile", json={**FULL_PROFILE, "cgpa": "4.50"}).status_code == 422
    assert client.put("/api/me/profile", json={**FULL_PROFILE, "nationality_code": "XX"}).status_code == 422
    assert client.put("/api/me/profile", json={**FULL_PROFILE, "academic_field_slug": "astrology"}).status_code == 422
    assert client.put("/api/me/profile", json={**FULL_PROFILE, "preferred_categories": ["nope"]}).status_code == 422
    ok = client.put("/api/me/profile", json={**FULL_PROFILE, "cgpa": "8.10", "cgpa_scale": "10.00"})
    assert ok.status_code == 200


def test_profile_requires_login(client: TestClient) -> None:
    assert client.get("/api/me/profile").status_code == 401
    assert client.get(f"/api/opportunities/{PHD_SLUG}/eligibility").status_code == 401


def test_eligibility_unknown_until_profile_filled(client: TestClient) -> None:
    _login(client)
    body = client.get(f"/api/opportunities/{PHD_SLUG}/eligibility").json()
    assert body["verdict"] == "possibly_eligible"
    assert body["counts"]["failed"] == 0 and body["counts"]["unknown"] >= 3


def test_eligibility_eligible_with_matching_profile(client: TestClient) -> None:
    _login(client)
    client.put("/api/me/profile", json=FULL_PROFILE)
    body = client.get(f"/api/opportunities/{PHD_SLUG}/eligibility").json()
    assert body["verdict"] == "eligible", body
    assert all(c["status"] == "satisfied" for c in body["checks"] if c["is_mandatory"])
    nationality = next(c for c in body["checks"] if c["label"] == "Nationality")
    assert nationality["source_url"] and "Pakistan" in nationality["explanation"]


def test_eligibility_fails_on_nationality_and_cgpa(client: TestClient) -> None:
    _login(client)
    client.put("/api/me/profile", json={**FULL_PROFILE, "nationality_code": "IN", "cgpa": "3.00"})
    body = client.get(f"/api/opportunities/{PHD_SLUG}/eligibility").json()
    assert body["verdict"] == "not_eligible"
    failed = {c["label"] for c in body["checks"] if c["status"] == "failed"}
    assert {"Nationality", "Minimum CGPA"} <= failed


def test_eligibility_404_for_unknown_listing(client: TestClient) -> None:
    _login(client)
    assert client.get("/api/opportunities/no-such-listing/eligibility").status_code == 404
