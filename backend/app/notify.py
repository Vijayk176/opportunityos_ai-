"""Create due deadline reminders for every student (run from the backend folder).

    python -m app.notify

Safe to run as often as you like: duplicates are blocked by UNIQUE (user_id, dedupe_key). To run it daily for
free, point Windows Task Scheduler or cron at this command; the app also creates a student's reminders when
they open their notifications, so a scheduler is optional for local development.
"""
import sys

from app.db.session import SessionLocal
from app.repositories.notification_repository import generate_deadline_reminders


def main() -> int:
    with SessionLocal() as db:
        try:
            created = generate_deadline_reminders(db, None)
            db.commit()
        except Exception:
            db.rollback()
            raise
    print(f"Created {created} new reminder(s). Reminders that already existed were skipped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
