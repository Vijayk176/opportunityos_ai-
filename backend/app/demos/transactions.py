"""Demo 1 - Atomicity: ROLLBACK and SAVEPOINT.

Story: a student starts an application. Three writes must succeed TOGETHER:
  1. INSERT the application        2. INSERT its history event        3. UPDATE its status
If step 3 breaks a rule (a CHECK constraint), steps 1 and 2 must disappear too.

Nothing in this demo is kept: everything happens inside one outer transaction that is rolled back at the end.
"""
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.db.session import engine
from app.demos._common import result, step, title

PICK_SQL = text("""
    SELECT u.id AS user_id, o.id AS opportunity_id, o.title
    FROM users u
    CROSS JOIN LATERAL (
        SELECT v.id, v.title FROM v_opportunities_public v
        WHERE NOT v.is_expired
          AND NOT EXISTS (SELECT 1 FROM applications a WHERE a.user_id = u.id AND a.opportunity_id = v.id)
        ORDER BY v.id LIMIT 1
    ) o
    WHERE u.role = 'student'
    ORDER BY u.id LIMIT 1
""")

COUNT_SQL = text("SELECT count(*) FROM applications WHERE user_id = :u AND opportunity_id = :o")


def run() -> dict[str, bool]:
    checks: dict[str, bool] = {}
    title("DEMO 1  Atomicity: all-or-nothing with ROLLBACK and SAVEPOINT")

    with engine.connect() as conn:
        outer = conn.begin()  # BEGIN
        pick = conn.execute(PICK_SQL).mappings().first()
        if pick is None:
            print("  Needs a student and an open opportunity. Run: python -m app.seed")
            outer.rollback()
            return {"seed_data_present": False}
        u, o = pick["user_id"], pick["opportunity_id"]
        before = conn.execute(COUNT_SQL, {"u": u, "o": o}).scalar_one()
        step("SQL", f"BEGIN;  -- student #{u}, opportunity #{o} ({pick['title']})")
        step("SQL", f"applications for this pair before: {before}")

        # ---- Part A: a failing transaction leaves nothing behind ----
        print("\n  Part A: three writes, the third one breaks a CHECK constraint")
        attempt = conn.begin_nested()  # SAVEPOINT attempt (stands in for a whole transaction so the demo can continue)
        app_id = conn.execute(
            text("INSERT INTO applications (user_id, opportunity_id, status) VALUES (:u, :o, 'interested') RETURNING id"),
            {"u": u, "o": o},
        ).scalar_one()
        step("SQL", f"INSERT INTO applications ...            -> new id {app_id}")
        conn.execute(
            text("INSERT INTO application_events (application_id, event_type, to_status, actor_user_id) "
                 "VALUES (:a, 'created', 'interested', :u)"),
            {"a": app_id, "u": u},
        )
        step("SQL", "INSERT INTO application_events ...      -> ok")
        try:
            conn.execute(text("UPDATE applications SET status = 'accepted' WHERE id = :a"), {"a": app_id})
            step("SQL", "UPDATE ... SET status = 'accepted'     -> unexpectedly ok")
            failed = False
        except IntegrityError as exc:
            constraint = getattr(exc.orig.diag, "constraint_name", None)
            step("SQL", f"UPDATE ... SET status = 'accepted'     -> ERROR: violates CHECK {constraint}")
            step("why", "'accepted' requires submitted_at (rule: no outcome before submission)")
            failed = True
        attempt.rollback()
        step("SQL", "ROLLBACK TO SAVEPOINT attempt;  -- in the app this is a plain ROLLBACK of the whole transaction")
        app_left = conn.execute(text("SELECT count(*) FROM applications WHERE id = :a"), {"a": app_id}).scalar_one()
        events_left = conn.execute(
            text("SELECT count(*) FROM application_events WHERE application_id = :a"), {"a": app_id}
        ).scalar_one()
        step("check", f"application row #{app_id} still exists? {bool(app_left)}   its event? {bool(events_left)}")
        checks["constraint_rejected_bad_status"] = failed
        checks["failed_transaction_left_nothing"] = app_left == 0 and events_left == 0
        result(checks["failed_transaction_left_nothing"], "the earlier INSERTs were undone together with the failed UPDATE")

        # ---- Part B: SAVEPOINT = undo only part of a transaction ----
        print("\n  Part B: SAVEPOINT keeps the good work and undoes only the failed step")
        app_id = conn.execute(
            text("INSERT INTO applications (user_id, opportunity_id) VALUES (:u, :o) RETURNING id"), {"u": u, "o": o}
        ).scalar_one()
        step("SQL", f"INSERT INTO applications ...            -> new id {app_id}")
        sp = conn.begin_nested()
        step("SQL", "SAVEPOINT before_task;")
        try:
            conn.execute(
                text("INSERT INTO application_tasks (application_id, title, task_type) VALUES (:a, 'Bad task', 'video')"),
                {"a": app_id},
            )
        except IntegrityError as exc:
            constraint = getattr(exc.orig.diag, "constraint_name", None)
            step("SQL", f"INSERT task with task_type 'video'      -> ERROR: violates CHECK {constraint}")
        sp.rollback()
        step("SQL", "ROLLBACK TO SAVEPOINT before_task;")
        kept = conn.execute(text("SELECT count(*) FROM applications WHERE id = :a"), {"a": app_id}).scalar_one()
        tasks = conn.execute(text("SELECT count(*) FROM application_tasks WHERE application_id = :a"), {"a": app_id}).scalar_one()
        checks["savepoint_kept_earlier_work"] = kept == 1 and tasks == 0
        result(checks["savepoint_kept_earlier_work"], f"application #{app_id} kept, failed task undone (tasks = {tasks})")

        outer.rollback()
        step("SQL", "ROLLBACK;  -- end of demo, undo everything")

    with engine.connect() as check_conn:
        after = check_conn.execute(COUNT_SQL, {"u": u, "o": o}).scalar_one()
    checks["database_unchanged_after_demo"] = after == before
    result(checks["database_unchanged_after_demo"], f"applications for this pair after the demo: {after} (was {before})")
    print("\n  In the real app: app/services/application_service.py wraps every write in try/commit/except/rollback,")
    print("  and tests/test_applications_api.py::test_failure_mid_transaction_rolls_everything_back proves it.")
    return checks
