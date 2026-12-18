"""Authentication and authorization API tests (all data rolled back after each test)."""
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import Connection, text

from app.core.config import get_settings
from app.core.security import hash_password

COOKIE = get_settings().auth_cookie_name


def _new_email() -> str:
    return f"user-{uuid.uuid4().hex[:10]}@example.com"


def _register(client: TestClient, email: str, password: str = "Secret123") -> dict:
    response = client.post(
        "/api/auth/register", json={"full_name": "Test Student", "email": email, "password": password}
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_register_creates_student_with_profile_and_audit(client: TestClient, db_conn: Connection) -> None:
    email = _new_email()
    body = _register(client, email)

    assert body["user"]["role"] == "student"
    assert "password" not in str(body["user"]).lower()
    user_id = body["user"]["id"]
    row = db_conn.execute(
        text(
            "SELECT u.password_hash, "
            "(SELECT count(*) FROM student_profiles WHERE user_id = u.id), "
            "(SELECT count(*) FROM audit_logs WHERE entity_type = 'user' AND entity_id = u.id AND action = 'register') "
            "FROM users u WHERE u.id = :i"
        ),
        {"i": user_id},
    ).one()
    assert row[0].startswith("$argon2") and row[0] != "Secret123"
    assert row[1] == 1 and row[2] == 1


def test_register_sets_httponly_cookie(client: TestClient) -> None:
    response = client.post(
        "/api/auth/register", json={"full_name": "Cookie Test", "email": _new_email(), "password": "Secret123"}
    )
    set_cookie = response.headers["set-cookie"].lower()
    assert f"{COOKIE}=" in set_cookie and "httponly" in set_cookie and "samesite=lax" in set_cookie


def test_duplicate_email_rejected_case_insensitively(client: TestClient) -> None:
    email = _new_email()
    _register(client, email)
    response = client.post(
        "/api/auth/register", json={"full_name": "Twin", "email": email.upper(), "password": "Secret123"}
    )
    assert response.status_code == 409


def test_weak_password_and_bad_email_rejected(client: TestClient) -> None:
    weak = client.post("/api/auth/register", json={"full_name": "A B", "email": _new_email(), "password": "short"})
    letters_only = client.post(
        "/api/auth/register", json={"full_name": "A B", "email": _new_email(), "password": "onlyletters"}
    )
    bad_email = client.post("/api/auth/register", json={"full_name": "A B", "email": "not-an-email", "password": "Secret123"})
    assert weak.status_code == letters_only.status_code == bad_email.status_code == 422


def test_login_success_and_me(client: TestClient) -> None:
    email = _new_email()
    _register(client, email)
    client.cookies.clear()

    login = client.post("/api/auth/login", json={"email": email, "password": "Secret123"})
    assert login.status_code == 200
    me = client.get("/api/auth/me")  # TestClient keeps the cookie like a browser
    assert me.status_code == 200 and me.json()["email"] == email


def test_login_failure_is_generic(client: TestClient) -> None:
    email = _new_email()
    _register(client, email)
    wrong_password = client.post("/api/auth/login", json={"email": email, "password": "Wrong1234"})
    unknown_email = client.post("/api/auth/login", json={"email": _new_email(), "password": "Wrong1234"})
    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json()["detail"] == unknown_email.json()["detail"]


def test_me_requires_authentication(client: TestClient) -> None:
    client.cookies.clear()
    assert client.get("/api/auth/me").status_code == 401


def test_tampered_token_rejected(client: TestClient) -> None:
    client.cookies.clear()
    response = client.get("/api/auth/me", headers={"Authorization": "Bearer abc.def.ghi"})
    assert response.status_code == 401


def test_logout_clears_cookie(client: TestClient) -> None:
    _register(client, _new_email())
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401


def test_student_cannot_access_admin_endpoint(client: TestClient) -> None:
    _register(client, _new_email())
    assert client.get("/api/admin/overview").status_code == 403


def test_admin_can_access_admin_endpoint(client: TestClient, db_conn: Connection) -> None:
    email = _new_email()
    db_conn.execute(
        text("INSERT INTO users (email, password_hash, full_name, role) VALUES (:e, :h, 'Admin', 'admin')"),
        {"e": email, "h": hash_password("Admin1234")},
    )
    client.cookies.clear()
    assert client.post("/api/auth/login", json={"email": email, "password": "Admin1234"}).status_code == 200
    response = client.get("/api/admin/overview")
    assert response.status_code == 200
    assert response.json()["users_by_role"]["admin"] >= 1


def test_inactive_user_cannot_log_in(client: TestClient, db_conn: Connection) -> None:
    email = _new_email()
    _register(client, email)
    db_conn.execute(text("UPDATE users SET is_active = false WHERE email = :e"), {"e": email})
    client.cookies.clear()
    assert client.post("/api/auth/login", json={"email": email, "password": "Secret123"}).status_code == 401
