"""Notifications (deadline reminders without duplicates, read state, preferences, admin-triggered notices) and
admin analytics. Every test runs inside a transaction that is rolled back."""
import uuid
from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import Connection, text

# overrides: the autouse fixture that swaps in the fast hashing embedder (pytest applies it here because it is imported)
from tests.test_admin_opportunities import _admin, _create, _edit, overrides  # noqa: F401


def _student(client: TestClient) -> int:
    client.cookies.clear()
    r = client.post("/api/auth/register", json={"full_name": "Notify Student",
                                                "email": f"n-{uuid.uuid4().hex[:8]}@example.com",
                                                "password": "Secret123"})
    assert r.status_code == 201, r.text
    return client.get("/api/auth/me").json()["id"]


def _listing(db_conn: Connection, *, hours: float | None, status: str = "published", rolling: bool = False) -> int:
    return db_conn.execute(text("""
        INSERT INTO opportunities (title, slug, description, category_id, organization_id, application_url, status,
                                   published_at, deadline_at, deadline_timezone, is_rolling, is_sample_data)
        VALUES (:t, :s, 'Test listing for notifications.', (SELECT min(id) FROM opportunity_categories),
                (SELECT min(id) FROM organizations), 'https://example.org/apply', :st,
                CASE WHEN :st = 'published' THEN now() END,
                CASE WHEN CAST(:h AS float8) IS NULL THEN NULL ELSE now() + make_interval(secs => :h * 3600) END,
                'Asia/Karachi', :r, true)
        RETURNING id
    """), {"t": f"Notify test {uuid.uuid4().hex[:6]}", "s": f"notify-test-{uuid.uuid4().hex[:10]}", "st": status,
           "h": hours, "r": rolling}).scalar_one()


def _save(db_conn: Connection, user_id: int, opportunity_id: int) -> None:
    db_conn.execute(text("INSERT INTO saved_opportunities (user_id, opportunity_id) VALUES (:u, :o)"),
                    {"u": user_id, "o": opportunity_id})


def _feed(client: TestClient) -> dict:
    r = client.get("/api/notifications")
    assert r.status_code == 200, r.text
    return r.json()


def test_notifications_require_login(client: TestClient) -> None:
    client.cookies.clear()
    assert client.get("/api/notifications").status_code == 401
    assert client.get("/api/notifications/unread-count").status_code == 401


def test_deadline_reminder_is_created_once(client: TestClient, db_conn: Connection) -> None:
    uid = _student(client)
    _save(db_conn, uid, _listing(db_conn, hours=72))
    first = _feed(client)
    assert first["unread_count"] == 1
    item = first["items"][0]
    assert item["type"] == "deadline_upcoming" and item["title"].startswith("Deadline coming up:")
    assert "(Asia/Karachi)" in item["body"] and item["link_path"].startswith("/opportunities/notify-test-")
    for _ in range(3):  # opening the page again must never duplicate the reminder
        assert len(_feed(client)["items"]) == 1
    assert client.get("/api/notifications/unread-count").json() == {"unread_count": 1}


def test_only_due_published_watched_deadlines_are_reminded(client: TestClient, db_conn: Connection) -> None:
    uid = _student(client)
    final = _listing(db_conn, hours=10)
    for oid in (final, _listing(db_conn, hours=20 * 24), _listing(db_conn, hours=None, rolling=True),
                _listing(db_conn, hours=48, status="draft"), _listing(db_conn, hours=-5)):
        _save(db_conn, uid, oid)
    _listing(db_conn, hours=24)  # due, but this student does not watch it
    items = _feed(client)["items"]
    assert len(items) == 1 and items[0]["title"].startswith("Closes within 24 hours:")


def test_stages_and_tracked_applications(client: TestClient, db_conn: Connection) -> None:
    uid = _student(client)
    oid = _listing(db_conn, hours=72)
    _save(db_conn, uid, oid)
    db_conn.execute(text("INSERT INTO applications (user_id, opportunity_id, status) VALUES (:u, :o, 'planning')"),
                    {"u": uid, "o": oid})  # saved AND tracked: still one reminder (UNION removes the duplicate)
    assert len(_feed(client)["items"]) == 1
    # The deadline moves into the final 24 hours: a second, different stage is allowed exactly once.
    db_conn.execute(text("UPDATE opportunities SET deadline_at = now() + interval '5 hours' WHERE id = :o"),
                    {"o": oid})
    titles = [i["title"] for i in _feed(client)["items"]]
    assert len(titles) == 2 and titles[0].startswith("Closes within 24 hours:")
    assert len(_feed(client)["items"]) == 2


def test_submitted_application_without_save_gets_no_deadline_reminder(client: TestClient,
                                                                      db_conn: Connection) -> None:
    uid = _student(client)
    db_conn.execute(text("""
        INSERT INTO applications (user_id, opportunity_id, status, submitted_at)
        VALUES (:u, :o, 'submitted', now())
    """), {"u": uid, "o": _listing(db_conn, hours=48)})
    assert _feed(client)["items"] == []


def test_personal_target_date_reminder(client: TestClient, db_conn: Connection) -> None:
    uid = _student(client)
    app_id = db_conn.execute(text("""
        INSERT INTO applications (user_id, opportunity_id, status, personal_deadline)
        VALUES (:u, :o, 'in_progress', :d) RETURNING id
    """), {"u": uid, "o": _listing(db_conn, hours=None, rolling=True),
           "d": date.today() + timedelta(days=2)}).scalar_one()
    items = _feed(client)["items"]
    assert len(items) == 1 and items[0]["type"] == "reminder" and items[0]["link_path"] == f"/applications/{app_id}"


def test_preferences_change_the_window_and_can_switch_off(client: TestClient, db_conn: Connection) -> None:
    uid = _student(client)
    _save(db_conn, uid, _listing(db_conn, hours=20 * 24))
    assert client.get("/api/notifications/preferences").json() == {"reminder_days_before": 7,
                                                                   "in_app_notifications": True}
    assert client.put("/api/notifications/preferences",
                      json={"reminder_days_before": 91, "in_app_notifications": True}).status_code == 422
    off = client.put("/api/notifications/preferences", json={"reminder_days_before": 30, "in_app_notifications": False})
    assert off.status_code == 200 and off.json()["reminder_days_before"] == 30
    assert _feed(client)["items"] == []
    client.put("/api/notifications/preferences", json={"reminder_days_before": 30, "in_app_notifications": True})
    assert len(_feed(client)["items"]) == 1


def test_mark_read_only_for_the_owner(client: TestClient, db_conn: Connection) -> None:
    uid = _student(client)
    for hours in (30, 60):
        _save(db_conn, uid, _listing(db_conn, hours=hours))
    ids = [i["id"] for i in _feed(client)["items"]]
    assert client.post(f"/api/notifications/{ids[0]}/read").status_code == 204
    feed = _feed(client)
    assert feed["unread_count"] == 1 and [i["is_read"] for i in feed["items"]] == [True, False]
    assert len(client.get("/api/notifications?unread_only=true").json()["items"]) == 1

    _student(client)  # someone else cannot mark (or detect) the first student's notification
    assert client.post(f"/api/notifications/{ids[1]}/read").status_code == 404
    client.cookies.clear()
    email = db_conn.execute(text("SELECT email FROM users WHERE id = :u"), {"u": uid}).scalar_one()
    client.post("/api/auth/login", json={"email": email, "password": "Secret123"})
    assert client.post("/api/notifications/read-all").json() == {"marked": 1}
    assert client.get("/api/notifications/unread-count").json() == {"unread_count": 0}


def test_admin_deadline_change_notifies_watchers_in_the_same_transaction(client: TestClient,
                                                                         db_conn: Connection) -> None:
    _admin(client, db_conn)
    listing = _create(client, db_conn)
    r = client.post(f"/api/admin/opportunities/{listing['id']}/status", json={"to_status": "published", "version": 1})
    listing = r.json()
    student = db_conn.execute(text("INSERT INTO users (email, password_hash, full_name) VALUES (:e, 'x', 'W') "
                                   "RETURNING id"), {"e": f"w-{uuid.uuid4().hex[:8]}@example.com"}).scalar_one()
    _save(db_conn, student, listing["id"])

    def notices() -> list[tuple[str, str]]:
        return [tuple(r) for r in db_conn.execute(text(
            "SELECT type, title FROM notifications WHERE user_id = :u ORDER BY id"), {"u": student})]

    new_deadline = (datetime.now(UTC) + timedelta(days=45)).isoformat()
    stale = _edit(client, db_conn, listing, version=1, deadline_at=new_deadline)
    assert stale.status_code == 409 and notices() == []  # the failed save told nobody anything

    ok = _edit(client, db_conn, listing, deadline_at=new_deadline)
    assert ok.status_code == 200, ok.text
    assert notices() == [("system", f"Deadline changed: {listing['title']}")]

    edited = ok.json()
    archived = client.post(f"/api/admin/opportunities/{listing['id']}/status",
                           json={"to_status": "archived", "version": edited["version"]})
    assert archived.status_code == 200
    assert notices()[-1] == ("status_changed", f"No longer listed: {listing['title']}")


def test_admin_run_is_idempotent_and_admin_only(client: TestClient, db_conn: Connection) -> None:
    uid = _student(client)
    _save(db_conn, uid, _listing(db_conn, hours=50))
    assert client.post("/api/admin/notifications/run").status_code == 403
    _admin(client, db_conn)
    first = client.post("/api/admin/notifications/run").json()["created"]
    assert first >= 1
    assert client.post("/api/admin/notifications/run").json() == {"created": 0}


def test_admin_analytics_come_from_real_rows(client: TestClient, db_conn: Connection) -> None:
    _student(client)
    assert client.get("/api/admin/analytics").status_code == 403
    _admin(client, db_conn)
    before = client.get("/api/admin/analytics").json()
    assert len(before["weekly"]) == before["weeks"] == 12 and len(before["deadlines_by_week"]) == 8
    assert [s["status"] for s in before["application_funnel"]][:3] == ["interested", "planning", "in_progress"]

    uid = _student(client)
    oid = _listing(db_conn, hours=24 * 3)
    db_conn.execute(text("INSERT INTO applications (user_id, opportunity_id, status) VALUES (:u, :o, 'planning')"),
                    {"u": uid, "o": oid})
    _admin(client, db_conn)
    after = client.get("/api/admin/analytics").json()

    def planning(data: dict) -> int:
        return next(s["count"] for s in data["application_funnel"] if s["status"] == "planning")

    assert planning(after) == planning(before) + 1
    assert after["weekly"][-1]["new_students"] == before["weekly"][-1]["new_students"] + 1
    assert after["weekly"][-1]["applications_started"] == before["weekly"][-1]["applications_started"] + 1
    assert sum(w["closing"] for w in after["deadlines_by_week"]) == sum(
        w["closing"] for w in before["deadlines_by_week"]) + 1
    assert any(r["id"] == oid for r in after["most_interest"]) or len(after["most_interest"]) >= 5
