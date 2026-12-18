"""Run the database demonstrations.

    python -m app.demos                  list the demos
    python -m app.demos transactions     one demo
    python -m app.demos all              every demo, then a PASS/FAIL summary
    python -m app.demos indexes --rows 500000 --keep
"""
import argparse
import sys
from collections.abc import Callable

from app.demos import advanced_sql, concurrency, indexes, isolation, notifications, transactions

DEMOS: dict[str, tuple[str, Callable[..., dict[str, bool]]]] = {
    "transactions": ("Atomicity: ROLLBACK and SAVEPOINT", transactions.run),
    "concurrency": ("Admin A/B optimistic locking, lost update, SELECT ... FOR UPDATE", concurrency.run),
    "isolation": ("READ COMMITTED vs REPEATABLE READ vs SERIALIZABLE", isolation.run),
    "indexes": ("EXPLAIN ANALYZE before and after indexes on generated rows", indexes.run),
    "advanced": ("Window functions, recursive CTE, LATERAL, ROLLUP, JSONB, materialized view", advanced_sql.run),
    "notifications": ("Two reminder generators at once: UNIQUE + ON CONFLICT prevents duplicates", notifications.run),
}


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.demos", description="OpportunityOS database demonstrations")
    parser.add_argument("demo", nargs="?", choices=[*DEMOS, "all"])
    parser.add_argument("--rows", type=int, default=200_000, help="rows for the index benchmark (default 200000)")
    parser.add_argument("--keep", action="store_true", help="keep the benchmark table after the index demo")
    args = parser.parse_args()

    if args.demo is None:
        print("Available demos:")
        for name, (description, _) in DEMOS.items():
            print(f"  {name:<13} {description}")
        print("  all           run every demo and print a summary")
        return 0

    selected = DEMOS if args.demo == "all" else {args.demo: DEMOS[args.demo]}
    summary: dict[str, dict[str, bool]] = {}
    for name, (_, run) in selected.items():
        summary[name] = run(rows=args.rows, keep=args.keep) if name == "indexes" else run()

    print("\n" + "=" * 78 + "\nSUMMARY\n" + "=" * 78)
    failed = 0
    for name, checks in summary.items():
        for check, ok in checks.items():
            failed += not ok
            print(f"  {'PASS' if ok else 'FAIL'}  {name}: {check}")
    print(f"\n  {sum(len(c) for c in summary.values()) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
