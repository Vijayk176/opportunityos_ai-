"""Run with:  python -m app.seed   (from the backend/ folder, venv active)."""
from app.db.session import engine
from app.seed.runner import seed_database


def main() -> None:
    # engine.begin() = one transaction: either ALL seed data is inserted or NONE of it
    with engine.begin() as conn:
        report = seed_database(conn)

    total = sum(report.inserted.values())
    print("Seed complete." if total else "Seed complete: nothing new to insert (already seeded).")
    for table, count in sorted(report.inserted.items()):
        if count:
            print(f"  {table:<32} +{count}")


if __name__ == "__main__":
    main()
