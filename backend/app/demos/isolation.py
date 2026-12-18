"""Demo 3 - Transaction isolation levels in PostgreSQL.

  3a  READ COMMITTED   : a second read in the same transaction can see another user's new commit
                         (non-repeatable read).
  3b  REPEATABLE READ  : the transaction works on one snapshot, so the second read is the same.
  3c  REPEATABLE READ  : updating a row someone else changed meanwhile -> serialization error 40001.
  3d  Write skew       : two reviewers both go off duty. REPEATABLE READ allows it (rule broken);
                         SERIALIZABLE detects it and aborts one transaction.

Uses throw-away tables in the 'demo' schema, dropped at the end.
"""
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.demos._common import DEMO_SCHEMA, ensure_demo_schema, result, session, step, title

S = DEMO_SCHEMA


def _is_serialization_failure(exc: DBAPIError) -> bool:
    return getattr(exc.orig, "sqlstate", None) == "40001"


def _setup() -> None:
    with session() as conn:
        conn.execute(text(f"DROP TABLE IF EXISTS {S}.scholarship_budget, {S}.reviewers"))
        conn.execute(text(f"CREATE TABLE {S}.scholarship_budget (id int PRIMARY KEY, seats int NOT NULL)"))
        conn.execute(text(f"CREATE TABLE {S}.reviewers (name text PRIMARY KEY, on_duty boolean NOT NULL)"))
        conn.commit()


def _reset() -> None:
    with session() as conn:
        conn.execute(text(f"TRUNCATE {S}.scholarship_budget, {S}.reviewers"))
        conn.execute(text(f"INSERT INTO {S}.scholarship_budget VALUES (1, 5)"))
        conn.execute(text(f"INSERT INTO {S}.reviewers VALUES ('Ayesha', true), ('Bilal', true)"))
        conn.commit()


READ_SEATS = text(f"SELECT seats FROM {S}.scholarship_budget WHERE id = 1")


def _read_twice(level: str) -> tuple[int, int]:
    _reset()
    with session(level) as a, session() as b:
        first = a.execute(READ_SEATS).scalar_one()          # A's transaction (and snapshot) starts here
        step("A", f"{level}: BEGIN; SELECT seats -> {first}")
        b.execute(text(f"UPDATE {S}.scholarship_budget SET seats = 3 WHERE id = 1"))
        b.commit()
        step("B", "UPDATE seats = 3; COMMIT")
        second = a.execute(READ_SEATS).scalar_one()
        step("A", f"same transaction, SELECT seats again -> {second}")
        a.commit()
    return first, second


def _update_conflict() -> bool:
    _reset()
    with session("REPEATABLE READ") as a, session() as b:
        seen = a.execute(READ_SEATS).scalar_one()
        step("A", f"REPEATABLE READ: BEGIN; SELECT seats -> {seen}")
        b.execute(text(f"UPDATE {S}.scholarship_budget SET seats = seats - 1 WHERE id = 1"))
        b.commit()
        step("B", "UPDATE seats = seats - 1; COMMIT")
        try:
            a.execute(text(f"UPDATE {S}.scholarship_budget SET seats = seats - 1 WHERE id = 1"))
            a.commit()
            step("A", "UPDATE seats = seats - 1 -> ok (unexpected)")
            return False
        except DBAPIError as exc:
            a.rollback()
            step("A", f"UPDATE seats = seats - 1 -> ERROR {getattr(exc.orig, 'sqlstate', '?')}: "
                      f"{str(exc.orig).splitlines()[0]}")
            step("A", "the application must retry the whole transaction")
            return _is_serialization_failure(exc)


def _write_skew(level: str) -> tuple[int, bool]:
    """Rule: at least one reviewer must stay on duty. Each transaction checks the rule, then goes off duty."""
    _reset()
    aborted = False
    count_sql = text(f"SELECT count(*) FROM {S}.reviewers WHERE on_duty")
    with session(level) as a, session(level) as b:
        on_a = a.execute(count_sql).scalar_one()
        on_b = b.execute(count_sql).scalar_one()
        step("A", f"{level}: reviewers on duty = {on_a} -> 'someone else is on duty, I can leave'")
        step("B", f"{level}: reviewers on duty = {on_b} -> 'someone else is on duty, I can leave'")
        a.execute(text(f"UPDATE {S}.reviewers SET on_duty = false WHERE name = 'Ayesha'"))
        b.execute(text(f"UPDATE {S}.reviewers SET on_duty = false WHERE name = 'Bilal'"))
        a.commit()
        step("A", "UPDATE Ayesha off duty; COMMIT -> ok")
        try:
            b.commit()
            step("B", "UPDATE Bilal off duty;  COMMIT -> ok")
        except DBAPIError as exc:
            b.rollback()
            aborted = _is_serialization_failure(exc)
            step("B", f"UPDATE Bilal off duty;  COMMIT -> ERROR {getattr(exc.orig, 'sqlstate', '?')}: "
                      f"{str(exc.orig).splitlines()[0]}")
    with session() as check:
        remaining = check.execute(count_sql).scalar_one()
    return remaining, aborted


def run() -> dict[str, bool]:
    checks: dict[str, bool] = {}
    title("DEMO 3  Isolation levels: READ COMMITTED, REPEATABLE READ, SERIALIZABLE")
    ensure_demo_schema()
    _setup()

    print("\n  3a. READ COMMITTED (PostgreSQL's default)")
    first, second = _read_twice("READ COMMITTED")
    checks["read_committed_sees_new_commit"] = (first, second) == (5, 3)
    result(checks["read_committed_sees_new_commit"], f"non-repeatable read: {first} then {second} in ONE transaction")

    print("\n  3b. REPEATABLE READ")
    first, second = _read_twice("REPEATABLE READ")
    checks["repeatable_read_keeps_snapshot"] = (first, second) == (5, 5)
    result(checks["repeatable_read_keeps_snapshot"], f"same snapshot: {first} then {second} (B's commit is invisible to A)")

    print("\n  3c. REPEATABLE READ + updating a row someone else changed")
    checks["repeatable_read_update_conflict"] = _update_conflict()
    result(checks["repeatable_read_update_conflict"], "PostgreSQL refuses instead of losing B's update")

    print("\n  3d. Write skew under REPEATABLE READ")
    remaining, aborted = _write_skew("REPEATABLE READ")
    checks["repeatable_read_allows_write_skew"] = remaining == 0 and not aborted
    result(checks["repeatable_read_allows_write_skew"], f"anomaly reproduced: reviewers on duty = {remaining} (rule broken)")

    print("\n  3e. The same write skew under SERIALIZABLE")
    remaining, aborted = _write_skew("SERIALIZABLE")
    checks["serializable_prevents_write_skew"] = remaining == 1 and aborted
    result(checks["serializable_prevents_write_skew"], f"one transaction aborted, reviewers on duty = {remaining} (rule kept)")

    with session() as conn:
        conn.execute(text(f"DROP TABLE {S}.scholarship_budget, {S}.reviewers"))
        conn.commit()
    print("\n  Why the app uses READ COMMITTED + version checks: short transactions, no retries needed for")
    print("  normal reads, and every risky write is protected by a constraint, a version check or a row lock.")
    return checks
