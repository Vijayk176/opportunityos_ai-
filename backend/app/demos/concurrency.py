"""Demo 2 - Concurrency control.

Part 1  Optimistic locking (version column): Admin A and Admin B edit the same opportunity.
Part 2  The lost-update problem, and two ways PostgreSQL prevents it:
        pessimistic row lock (SELECT ... FOR UPDATE) and an atomic conditional UPDATE.

Two separate connections play the two users. Part 1 creates a temporary draft listing and deletes it
afterwards; Part 2 uses throw-away tables in the 'demo' schema that are dropped at the end.
"""
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.demos._common import DEMO_SCHEMA, ensure_demo_schema, result, session, step, title

OPTIMISTIC_UPDATE = text("""
    UPDATE opportunities SET summary = :summary, version = version + 1
    WHERE id = :id AND version = :expected_version
    RETURNING version
""")


def _optimistic_locking(checks: dict[str, bool]) -> None:
    print("\n  Part 1: Admin A and Admin B edit the same opportunity (optimistic concurrency control)")
    with session() as a, session() as b:
        # A temporary draft listing (never visible to students), deleted at the end of the demo.
        oid = a.execute(text("""
            INSERT INTO opportunities (title, slug, summary, description, category_id, organization_id,
                                       application_url, status, is_sample_data)
            SELECT 'Sample concurrency demo listing', 'sample-concurrency-demo-' || gen_random_uuid(),
                   'Original summary', 'Temporary row created by python -m app.demos concurrency.',
                   (SELECT min(id) FROM opportunity_categories), (SELECT min(id) FROM organizations),
                   'https://example.org/demo', 'draft', true
            RETURNING id
        """)).scalar_one_or_none()
        a.commit()
        if oid is None:
            print("  Needs seeded categories and organizations. Run: python -m app.seed")
            checks["seed_data_present"] = False
            return
        original = "Original summary"
        try:
            v = a.execute(text("SELECT version FROM opportunities WHERE id = :id"), {"id": oid}).scalar_one()
            a.commit()
            step("A", f"opens opportunity #{oid} 'Sample concurrency demo listing'  (version {v})")
            b_seen = b.execute(text("SELECT version FROM opportunities WHERE id = :id"), {"id": oid}).scalar_one()
            b.commit()
            step("B", f"opens the same opportunity                (version {b_seen})")

            new_a = a.execute(OPTIMISTIC_UPDATE, {"summary": f"{original} [edited by Admin A]", "id": oid,
                                                  "expected_version": v}).scalar_one_or_none()
            a.commit()
            step("A", f"saves:  UPDATE ... WHERE id = {oid} AND version = {v}   -> 1 row, now version {new_a}")

            new_b = b.execute(OPTIMISTIC_UPDATE, {"summary": f"{original} [edited by Admin B]", "id": oid,
                                                  "expected_version": b_seen}).scalar_one_or_none()
            b.commit()
            step("B", f"saves:  UPDATE ... WHERE id = {oid} AND version = {b_seen}   -> "
                      f"{'0 rows = CONFLICT' if new_b is None else f'1 row (version {new_b})'}")
            checks["second_admin_conflict_detected"] = new_a == v + 1 and new_b is None
            result(checks["second_admin_conflict_detected"],
                   "Admin B is told 'changed by someone else, reload' instead of silently overwriting Admin A")

            current = b.execute(text("SELECT summary, version FROM opportunities WHERE id = :id"),
                                {"id": oid}).mappings().one()
            b.commit()
            step("B", f"reloads: sees '{current['summary']}' (version {current['version']}), then retries")
            retry = b.execute(OPTIMISTIC_UPDATE, {"summary": f"{original} [edited by Admin B after reload]", "id": oid,
                                                  "expected_version": current["version"]}).scalar_one_or_none()
            b.commit()
            checks["retry_after_reload_succeeds"] = retry == current["version"] + 1
            result(checks["retry_after_reload_succeeds"], f"retry with the fresh version succeeds (now version {retry})")
        finally:
            a.rollback()
            a.execute(text("DELETE FROM opportunities WHERE id = :id"), {"id": oid})
            a.commit()
            step("demo", f"deleted the temporary listing #{oid}")


def _setup_seats(conn) -> None:
    conn.execute(text(f"DROP TABLE IF EXISTS {DEMO_SCHEMA}.seat_bookings, {DEMO_SCHEMA}.workshop_seats"))
    conn.execute(text(f"""
        CREATE TABLE {DEMO_SCHEMA}.workshop_seats (
            id int PRIMARY KEY, name text NOT NULL, seats_left int NOT NULL CHECK (seats_left >= 0))
    """))
    conn.execute(text(f"CREATE TABLE {DEMO_SCHEMA}.seat_bookings (student text NOT NULL)"))
    conn.execute(text(f"INSERT INTO {DEMO_SCHEMA}.workshop_seats VALUES (1, 'Sample workshop', 1)"))
    conn.commit()


def _reset_seats(conn) -> None:
    conn.execute(text(f"UPDATE {DEMO_SCHEMA}.workshop_seats SET seats_left = 1; TRUNCATE {DEMO_SCHEMA}.seat_bookings"))
    conn.commit()


def _bookings(conn) -> tuple[int, int]:
    seats = conn.execute(text(f"SELECT seats_left FROM {DEMO_SCHEMA}.workshop_seats WHERE id = 1")).scalar_one()
    booked = conn.execute(text(f"SELECT count(*) FROM {DEMO_SCHEMA}.seat_bookings")).scalar_one()
    conn.commit()
    return seats, booked


def _lost_update(checks: dict[str, bool]) -> None:
    S = DEMO_SCHEMA
    print("\n  Part 2: one seat left, two students click 'book' at the same moment")
    with session() as admin, session() as a, session() as b:
        _setup_seats(admin)

        print("\n  2a. Naive read-then-write (the bug)")
        seats_a = a.execute(text(f"SELECT seats_left FROM {S}.workshop_seats WHERE id = 1")).scalar_one()
        seats_b = b.execute(text(f"SELECT seats_left FROM {S}.workshop_seats WHERE id = 1")).scalar_one()
        step("A", f"reads seats_left = {seats_a}  -> 'a seat is free'")
        step("B", f"reads seats_left = {seats_b}  -> 'a seat is free'")
        for who, conn, seen in (("A", a, seats_a), ("B", b, seats_b)):
            conn.execute(text(f"UPDATE {S}.workshop_seats SET seats_left = :n WHERE id = 1"), {"n": seen - 1})
            conn.execute(text(f"INSERT INTO {S}.seat_bookings VALUES (:s)"), {"s": f"student {who}"})
            conn.commit()
            step(who, f"writes seats_left = {seen - 1} and inserts a booking, COMMIT")
        seats, booked = _bookings(admin)
        checks["naive_write_loses_an_update"] = booked == 2 and seats == 0
        result(checks["naive_write_loses_an_update"],
               f"anomaly reproduced: {booked} bookings for 1 seat, seats_left = {seats} (A's update was lost)")

        print("\n  2b. Fix 1 - pessimistic lock: SELECT ... FOR UPDATE")
        _reset_seats(admin)
        a.execute(text(f"SELECT seats_left FROM {S}.workshop_seats WHERE id = 1 FOR UPDATE"))
        step("A", "SELECT ... FOR UPDATE  -> row locked by A")
        try:
            b.execute(text(f"SELECT seats_left FROM {S}.workshop_seats WHERE id = 1 FOR UPDATE NOWAIT"))
            blocked = False
        except DBAPIError as exc:
            blocked = getattr(exc.orig, "sqlstate", None) == "55P03"
            b.rollback()
        step("B", "SELECT ... FOR UPDATE NOWAIT  -> ERROR 55P03 lock_not_available"
                  if blocked else "SELECT ... FOR UPDATE NOWAIT  -> got the lock (unexpected)")
        step("B", "(without NOWAIT, B would simply WAIT here until A finishes)")
        a.execute(text(f"UPDATE {S}.workshop_seats SET seats_left = seats_left - 1 WHERE id = 1"))
        a.execute(text(f"INSERT INTO {S}.seat_bookings VALUES ('student A')"))
        a.commit()
        step("A", "books the seat, COMMIT  -> lock released")
        seen_b = b.execute(text(f"SELECT seats_left FROM {S}.workshop_seats WHERE id = 1 FOR UPDATE")).scalar_one()
        step("B", f"tries again: SELECT ... FOR UPDATE -> seats_left = {seen_b} -> 'Sorry, fully booked'")
        b.commit()
        seats, booked = _bookings(admin)
        checks["row_lock_prevents_double_booking"] = blocked and booked == 1 and seats == 0
        result(checks["row_lock_prevents_double_booking"], f"{booked} booking, seats_left = {seats}")

        print("\n  2c. Fix 2 - atomic conditional UPDATE (no separate read at all)")
        _reset_seats(admin)
        atomic = text(f"UPDATE {S}.workshop_seats SET seats_left = seats_left - 1 "
                      "WHERE id = 1 AND seats_left > 0 RETURNING seats_left")
        got_a = a.execute(atomic).scalar_one_or_none()
        a.commit()
        got_b = b.execute(atomic).scalar_one_or_none()
        b.commit()
        step("A", f"UPDATE ... WHERE seats_left > 0 RETURNING  -> {'1 row' if got_a is not None else '0 rows'}")
        step("B", f"UPDATE ... WHERE seats_left > 0 RETURNING  -> {'1 row' if got_b is not None else '0 rows = fully booked'}")
        checks["atomic_update_prevents_double_booking"] = got_a == 0 and got_b is None
        result(checks["atomic_update_prevents_double_booking"], "only one student gets the seat")

        admin.execute(text(f"DROP TABLE {S}.seat_bookings, {S}.workshop_seats"))
        admin.commit()


def run() -> dict[str, bool]:
    checks: dict[str, bool] = {}
    title("DEMO 2  Concurrency control: optimistic version check, lost update, row locks")
    ensure_demo_schema()
    _optimistic_locking(checks)
    _lost_update(checks)
    print("\n  In the real app: applications use the version check (409 Conflict, see the two-tab test);")
    print("  saving an opportunity uses INSERT ... ON CONFLICT DO NOTHING so double clicks are harmless.")
    return checks
