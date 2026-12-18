"""Security regression tests (Phase 11). Each test names the attack it guards against."""
import base64
import json
import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import Connection, text

from app.core.config import Settings, get_settings
from app.core.rate_limit import MAX_FAILURES, LoginThrottle
from app.main import app, create_app


def _register(client: TestClient, **extra) -> tuple[str, dict]:
    email = f"sec-{uuid.uuid4().hex[:8]}@example.com"
    client.cookies.clear()
    r = client.post("/api/auth/register", json={"full_name": "Sec Test", "email": email, "password": "Secret123",
                                                **extra})
    assert r.status_code == 201, r.text
    return email, r.json()


# ---------- Passwords and accounts ----------

def test_passwords_are_stored_as_argon2id_hashes_never_plaintext(client: TestClient, db_conn: Connection) -> None:
    email, body = _register(client)
    stored = db_conn.execute(text("SELECT password_hash FROM users WHERE email = :e"), {"e": email}).scalar_one()
    assert stored.startswith("$argon2id$") and "Secret123" not in stored
    assert "password" not in json.dumps(body).lower().replace("password_", "")  # nothing password-like returned
    assert "password_hash" not in json.dumps(body)


def test_mass_assignment_cannot_create_an_admin(client: TestClient) -> None:
    """Attack: send "role": "admin" in the registration body."""
    _, body = _register(client, role="admin", is_active=True)
    assert body["user"]["role"] == "student"
    assert client.get("/api/admin/overview").status_code == 403


def test_login_error_does_not_reveal_whether_an_email_exists(client: TestClient) -> None:
    email, _ = _register(client)
    client.cookies.clear()
    wrong_pw = client.post("/api/auth/login", json={"email": email, "password": "Wrong-pass1"})
    no_user = client.post("/api/auth/login", json={"email": "nobody-" + email, "password": "Wrong-pass1"})
    assert wrong_pw.status_code == no_user.status_code == 401
    assert wrong_pw.json() == no_user.json() == {"detail": "Invalid email or password."}


def test_session_cookie_is_httponly_and_samesite(client: TestClient) -> None:
    client.cookies.clear()
    email = f"sec-{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/auth/register", json={"full_name": "Sec Test", "email": email, "password": "Secret123"})
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "path=/" in cookie


# ---------- Brute force ----------

def test_login_is_throttled_after_repeated_failures(client: TestClient) -> None:
    """Attack: guess passwords in a loop. After 5 failures even the RIGHT password is refused for a while."""
    email, _ = _register(client)
    client.cookies.clear()
    for _ in range(MAX_FAILURES):
        assert client.post("/api/auth/login", json={"email": email, "password": "Guess-1234"}).status_code == 401
    blocked = client.post("/api/auth/login", json={"email": email, "password": "Secret123"})
    assert blocked.status_code == 429 and int(blocked.headers["retry-after"]) > 0
    other, _ = _register(client)  # a different account is not affected
    client.cookies.clear()
    assert client.post("/api/auth/login", json={"email": other, "password": "Secret123"}).status_code == 200


def test_successful_login_resets_the_failure_counter(client: TestClient) -> None:
    email, _ = _register(client)
    client.cookies.clear()
    for _ in range(MAX_FAILURES - 1):
        client.post("/api/auth/login", json={"email": email, "password": "Guess-1234"})
    assert client.post("/api/auth/login", json={"email": email, "password": "Secret123"}).status_code == 200
    for _ in range(MAX_FAILURES - 1):
        client.post("/api/auth/login", json={"email": email, "password": "Guess-1234"})
    assert client.post("/api/auth/login", json={"email": email, "password": "Secret123"}).status_code == 200


def test_throttle_window_expires(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = [1000.0]
    monkeypatch.setattr("app.core.rate_limit.time.monotonic", lambda: clock[0])
    throttle = LoginThrottle(max_failures=2, window_seconds=60)
    throttle.record_failure("A@x.com", "1.2.3.4")
    throttle.record_failure("a@x.com ", "1.2.3.4")  # same account: case and spaces do not matter
    assert throttle.retry_after("a@x.com", "1.2.3.4") == 61
    assert throttle.retry_after("a@x.com", "5.6.7.8") == 0  # another IP address is counted separately
    clock[0] += 61
    assert throttle.retry_after("a@x.com", "1.2.3.4") == 0


# ---------- Tokens ----------

def _forge(payload: dict, key: str = "an-attacker-guessed-key-of-32-chars!", alg: str = "HS256") -> str:
    return jwt.encode(payload, key, algorithm=alg)


def test_forged_expired_and_unsigned_tokens_are_rejected(client: TestClient) -> None:
    _, body = _register(client)
    uid, now = str(body["user"]["id"]), datetime.now(UTC)
    secret = get_settings().jwt_secret_key.get_secret_value()
    header = base64.urlsafe_b64encode(b'{"alg":"none","typ":"JWT"}').rstrip(b"=").decode()
    claims = base64.urlsafe_b64encode(json.dumps(
        {"sub": uid, "role": "admin", "iat": int(now.timestamp()), "exp": int((now + timedelta(hours=1)).timestamp())}
    ).encode()).rstrip(b"=").decode()
    bad_tokens = {
        "wrong signing key": _forge({"sub": uid, "role": "admin", "iat": now, "exp": now + timedelta(hours=1)}),
        "alg=none (unsigned)": f"{header}.{claims}.",
        "expired": _forge({"sub": uid, "iat": now - timedelta(hours=2), "exp": now - timedelta(hours=1)}, secret),
        "missing exp": _forge({"sub": uid, "iat": now}, secret),
        "garbage": "not-a-jwt",
    }
    client.cookies.clear()
    for name, token in bad_tokens.items():
        r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 401, name


def test_role_comes_from_the_database_not_the_token(client: TestClient) -> None:
    """A validly signed token that CLAIMS admin still gets 403: the role is read from the users table."""
    _, body = _register(client)
    now = datetime.now(UTC)
    token = _forge({"sub": str(body["user"]["id"]), "role": "admin", "iat": now, "exp": now + timedelta(hours=1)},
                   get_settings().jwt_secret_key.get_secret_value())
    client.cookies.clear()
    assert client.get("/api/admin/overview", headers={"Authorization": f"Bearer {token}"}).status_code == 403


def test_deactivated_user_is_locked_out_immediately(client: TestClient, db_conn: Connection) -> None:
    email, _ = _register(client)
    assert client.get("/api/auth/me").status_code == 200
    db_conn.execute(text("UPDATE users SET is_active = false WHERE email = :e"), {"e": email})
    assert client.get("/api/auth/me").status_code == 401


# ---------- Access control on EVERY admin endpoint ----------

def _admin_routes() -> list[tuple[str, str]]:
    """Every admin operation, read from the OpenAPI schema so a NEW endpoint is checked automatically."""
    routes = []
    for path, operations in app.openapi()["paths"].items():
        if path.startswith("/api/admin"):
            concrete = (path.replace("{opportunity_id}", "1").replace("{document_id}", "1")
                        .replace("{source_id}", "1"))
            routes += [(method.upper(), concrete) for method in operations]
    return routes


def test_every_admin_endpoint_rejects_anonymous_and_students(client: TestClient) -> None:
    routes = _admin_routes()
    assert len(routes) >= 15  # guards against the list silently becoming empty
    client.cookies.clear()
    for method, path in routes:
        assert client.request(method, path).status_code == 401, (method, path)
    _register(client)
    for method, path in routes:
        assert client.request(method, path).status_code == 403, (method, path)


# ---------- Injection ----------

@pytest.mark.parametrize("payload", ["'; DROP TABLE users; --", "x' OR '1'='1", "%' OR 1=1 --", "\\", "_%_"])
def test_search_is_safe_against_sql_injection(client: TestClient, db_conn: Connection, payload: str) -> None:
    users_before = db_conn.execute(text("SELECT count(*) FROM users")).scalar_one()
    r = client.get("/api/opportunities", params={"q": payload})
    assert r.status_code == 200
    assert r.json()["total"] == 0  # the text is searched for literally, it never becomes SQL
    assert db_conn.execute(text("SELECT count(*) FROM users")).scalar_one() == users_before


def test_unknown_sort_value_is_rejected_not_concatenated(client: TestClient) -> None:
    assert client.get("/api/opportunities", params={"sort": "title; DROP TABLE users"}).status_code == 422


# ---------- Headers and configuration ----------

def test_security_headers_on_every_response(client: TestClient) -> None:
    for path in ("/api/health", "/api/opportunities", "/api/does-not-exist"):
        r = client.get(path)
        assert r.headers["x-content-type-options"] == "nosniff", path
        assert r.headers["x-frame-options"] == "DENY", path
        assert r.headers["referrer-policy"] == "no-referrer", path
    assert client.get("/api/opportunities").headers["cache-control"] == "no-store"


def test_cors_only_allows_the_configured_frontend(client: TestClient) -> None:
    ok = client.options("/api/auth/me", headers={"Origin": "http://localhost:3000",
                                                 "Access-Control-Request-Method": "GET"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:3000"
    evil = client.options("/api/auth/me", headers={"Origin": "https://evil.example",
                                                   "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in evil.headers


def _settings(**overrides) -> Settings:
    base = {"postgres_db": "x", "postgres_user": "x", "postgres_password": "a-real-password-123",
            "jwt_secret_key": "k" * 48, "_env_file": None}
    return Settings(**(base | overrides))


def test_production_refuses_placeholder_secrets_and_insecure_cookies() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY"):
        _settings(app_env="production", auth_cookie_secure=True, jwt_secret_key="replace_with_a_long_random_secret")
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY"):
        _settings(app_env="production", auth_cookie_secure=True, jwt_secret_key="short")
    with pytest.raises(ValidationError, match="AUTH_COOKIE_SECURE"):
        _settings(app_env="production", auth_cookie_secure=False)
    assert _settings(app_env="production", auth_cookie_secure=True).is_production


def test_development_only_warns_about_placeholder_secrets() -> None:
    with pytest.warns(UserWarning, match="JWT_SECRET_KEY"):
        _settings(jwt_secret_key="replace_with_a_long_random_secret")


def test_api_docs_are_hidden_in_production() -> None:
    prod = TestClient(create_app(_settings(app_env="production", auth_cookie_secure=True)))
    assert prod.get("/docs").status_code == 404 and prod.get("/openapi.json").status_code == 404
    dev = TestClient(create_app(_settings()))
    assert dev.get("/docs").status_code == 200
