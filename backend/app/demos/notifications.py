"""Demo 6 - Notifications without duplicates (UNIQUE constraint + INSERT ... ON CONFLICT DO NOTHING).

Two reminder generators run at the SAME moment for the same student (think: two browser tabs, or a scheduled
job and a page load). Without a database rule both could insert "Deadline coming up" and the student would see
it twice. Here the unique index on notifications (user_id, dedupe_key) makes the second transaction WAIT for
the first one, then skip the row.

The demo creates a temporary student and two temporary sample listings, and deletes all of them at the end
(the student's notifications and saved rows are removed with the student by ON DELETE CASCADE).
"""
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.demos._common import result, session, step, table, title
from app.repositories.notification_repository import generate_deadline_reminders


def _setup(conn) -> tuple[int, list[int]] | None:
    cat = conn.execute(text("SELECT min(id) FROM opportunity_categories")).scalar()
    org = conn.execute(text("SELECT min(id) FROM organizations")).scalar()
    if cat is None or org is None:
        return None
    user_id = conn.execute(text("""
        INSERT INTO users (email, password_hash, full_name, role)
        VALUES (:e, 'not-a-real-hash-demo-user-cannot-log-in', 'Notification Demo Student', 'student')
        RETURNING id
    """), {"e": f"notify-demo-{uuid.uuid4().hex[:8]}@example.invalid"}).scalar_one()
    listing_ids = []
    for label, hours in (("closes in 3 days", 72), ("closes in 10 hours", 10)):
        oid = conn.execute(text("""
            INSERT INTO opportunities (title, slug, summary, description, category_id, organization_id,
                                       application_url, status, published_at, deadline_at, deadline_timezone,
                                       is_sample_data)
            VALUES (:t, :s, 'Temporary listing for the notification demo.',
                    'Temporary row created by python -m app.demos notifications.', :c, :o,
                    'https://example.org/demo', 'published', now(), now() + make_interval(hours => :h), 'UTC', true)
            RETURNING id
        """), {"t": f"Sample notification demo listing ({label})", "s": f"sample-notify-demo-{uuid.uuid4().hex[:10]}",
               "c": cat, "o": org, "h": hours}).scalar_one()
        conn.execute(text("INSERT INTO saved_opportunities (user_id, opportunity_id) VALUES (:u, :o)"),
                     {"u": user_id, "o": oid})
        listing_ids.append(oid)
    return user_id, listing_ids


def run() -> dict[str, bool]:
    title("DEMO 6: Deadline reminders - no duplicates even when two generators run at once")
    checks: dict[str, bool] = {}
    with session() as setup_conn:
        created = _setup(setup_conn)
        setup_conn.commit()
    if created is None:
        print("  Needs seeded categories and organizations. Run: python -m app.seed")
        return {"seed_data_present": False}
    user_id, listing_ids = created
    step("demo", f"temporary student #{user_id} saved 2 temporary listings #{listing_ids[0]}, #{listing_ids[1]}")

    try:
        with session() as a, session() as b:
            n_a = generate_deadline_reminders(a, user_id)  # transaction A is still OPEN (not committed)
            step("A", f"generator inserts {n_a} reminders ... but has NOT committed yet")

            outcome: dict[str, int] = {}
            def generator_b() -> None:
                outcome["b"] = generate_deadline_reminders(b, user_id)
                b.commit()

            thread = threading.Thread(target=generator_b)
            started = time.perf_counter()
            thread.start()
            thread.join(timeout=1.5)
            checks["second_generator_waits_for_first"] = thread.is_alive()
            step("B", "runs the same INSERT ... ON CONFLICT DO NOTHING at the same moment")
            result(checks["second_generator_waits_for_first"],
                   "B is BLOCKED: the unique index makes it wait to see whether A commits or rolls back")

            a.commit()
            thread.join(timeout=10)
            step("A", "COMMIT")
            step("B", f"wakes up after {time.perf_counter() - started:.1f}s, sees the conflict, "
                      f"inserts {outcome.get('b')} rows")
            checks["first_generator_created_two"] = n_a == 2
            checks["second_generator_created_none"] = outcome.get("b") == 0
            result(checks["first_generator_created_two"] and checks["second_generator_created_none"],
                   "A created 2 reminders (3-day window + final 24 hours), B created 0")

        def one_generator(_: int) -> int:
            with session() as conn:
                n = generate_deadline_reminders(conn, user_id)
                conn.commit()
                return n

        with ThreadPoolExecutor(max_workers=8) as pool:
            counts = list(pool.map(one_generator, range(8)))
        checks["eight_parallel_reruns_create_nothing"] = sum(counts) == 0
        step("demo", f"8 more generators in parallel created {counts} -> total {sum(counts)}")
        result(checks["eight_parallel_reruns_create_nothing"], "running it again (even in parallel) is harmless")

        with session() as conn:
            rows = [dict(r) for r in conn.execute(text("""
                SELECT dedupe_key, title FROM notifications WHERE user_id = :u ORDER BY id
            """), {"u": user_id}).mappings()]
            table(rows)
            checks["exactly_two_rows_stored"] = len(rows) == 2

            dupe = rows[0]["dedupe_key"]
            try:
                conn.execute(text("""
                    INSERT INTO notifications (user_id, type, title, dedupe_key)
                    VALUES (:u, 'deadline_upcoming', 'Plain INSERT without ON CONFLICT', :k)
                """), {"u": user_id, "k": dupe})
                conn.commit()
                checks["plain_duplicate_insert_rejected"] = False
            except IntegrityError as exc:
                conn.rollback()
                checks["plain_duplicate_insert_rejected"] = "uq_notifications_user_id_dedupe_key" in str(exc.orig)
            result(checks["plain_duplicate_insert_rejected"],
                   "a plain INSERT of the same key fails with UniqueViolation (uq_notifications_user_id_dedupe_key)")
    finally:
        with session() as conn:
            conn.execute(text("DELETE FROM users WHERE id = :u"), {"u": user_id})  # cascades saved + notifications
            conn.execute(text("DELETE FROM opportunities WHERE id = ANY(:ids)"), {"ids": listing_ids})
            conn.commit()
        step("demo", f"deleted temporary student #{user_id} and listings {listing_ids}")
    return checks
