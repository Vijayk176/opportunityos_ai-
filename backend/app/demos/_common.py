"""Small helpers shared by the demos: printing and two independent database sessions."""
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Any

from sqlalchemy import Connection, text

from app.db.session import engine

DEMO_SCHEMA = "demo"


def title(text_: str) -> None:
    print("\n" + "=" * 78)
    print(text_)
    print("=" * 78)


def step(who: str, message: str) -> None:
    print(f"  [{who}] {message}")


def result(ok: bool, message: str) -> None:
    print(f"  {'PASS' if ok else 'FAIL'}: {message}")


def table(rows: Sequence[dict[str, Any]], columns: Sequence[str] | None = None, limit: int = 20) -> None:
    if not rows:
        print("  (no rows)")
        return
    cols = list(columns or rows[0].keys())
    shown = rows[:limit]
    widths = {c: max(len(c), *(len(_fmt(r.get(c))) for r in shown)) for c in cols}
    print("  " + " | ".join(c.ljust(widths[c]) for c in cols))
    print("  " + "-+-".join("-" * widths[c] for c in cols))
    for r in shown:
        print("  " + " | ".join(_fmt(r.get(c)).ljust(widths[c]) for c in cols))
    if len(rows) > limit:
        print(f"  ... {len(rows) - limit} more rows")


def _fmt(value: Any) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)


@contextmanager
def session(isolation_level: str = "READ COMMITTED") -> Iterator[Connection]:
    """A separate database connection = a separate 'user'. Each demo opens two of these (A and B)."""
    with engine.connect() as conn:
        conn = conn.execution_options(isolation_level=isolation_level)
        yield conn


def ensure_demo_schema() -> None:
    with engine.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {DEMO_SCHEMA}"))
