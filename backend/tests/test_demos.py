"""The database demos must keep proving what the docs claim, and must leave no data behind.

Timings are NOT asserted (they depend on the machine); only behaviour and query plans are.
"""
import pytest
from sqlalchemy import text

from app.db.session import engine
from app.demos import (
    advanced_sql,
    concurrency,
    indexes,
    isolation,
    notifications,
    transactions,
)


def _snapshot() -> dict[str, int]:
    with engine.connect() as conn:
        return {
            "opportunities": conn.execute(text("SELECT count(*) FROM opportunities")).scalar_one(),
            "applications": conn.execute(text("SELECT count(*) FROM applications")).scalar_one(),
            "users": conn.execute(text("SELECT count(*) FROM users")).scalar_one(),
            "notifications": conn.execute(text("SELECT count(*) FROM notifications")).scalar_one(),
            "demo_tables": conn.execute(text(
                "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'demo'")).scalar_one(),
        }


@pytest.mark.parametrize("demo", [transactions, concurrency, isolation, advanced_sql, notifications],
                         ids=["transactions", "concurrency", "isolation", "advanced_sql", "notifications"])
def test_demo_checks_pass_and_leave_no_trace(demo, capsys) -> None:
    before = _snapshot()
    checks = demo.run()
    assert checks and all(checks.values()), {k: v for k, v in checks.items() if not v}
    after = _snapshot()
    assert after["opportunities"] == before["opportunities"]
    assert after["applications"] == before["applications"]
    assert after["users"] == before["users"] and after["notifications"] == before["notifications"]
    assert after["demo_tables"] == 0


def test_index_demo_switches_from_seq_scan_to_index(capsys) -> None:
    checks = indexes.run(rows=50_000)
    plan_checks = {k: v for k, v in checks.items() if not k.endswith("_faster_after")}
    assert all(plan_checks.values()), {k: v for k, v in plan_checks.items() if not v}
    assert _snapshot()["demo_tables"] == 0
