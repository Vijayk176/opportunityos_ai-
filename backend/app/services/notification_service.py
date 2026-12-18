"""In-app notifications: deadline reminders without duplicates, read state, and preferences.

Generation is "pull based" and free: no paid e-mail or push service. Reminders are created
  * when a student opens their notifications (only for that student), and
  * by `python -m app.notifications run` (all students), which a scheduler such as cron or
    Windows Task Scheduler can call, or an admin can trigger from the admin area.
Because duplicates are blocked by a UNIQUE constraint, running any of these as often as you like is safe.
"""
from typing import Any

from sqlalchemy.orm import Session

from app.repositories import notification_repository as repo
from app.services import audit


def _commit(db: Session, work: Any) -> Any:
    try:
        result = work()
        db.commit()
        return result
    except Exception:
        db.rollback()
        raise


def generate(db: Session, user_id: int | None = None) -> int:
    """Create every reminder that is due (for one user, or everyone). Returns how many were new."""
    return _commit(db, lambda: repo.generate_deadline_reminders(db, user_id))


def run_for_everyone(db: Session, admin_id: int) -> int:
    """Admin button: same SQL for all students, recorded in the audit log in the same transaction."""
    def work() -> int:
        created = repo.generate_deadline_reminders(db, None)
        audit.record(db, actor_user_id=admin_id, action="notifications_generated", entity_type="user",
                     entity_id=admin_id, new_data={"created": created})
        return created
    return _commit(db, work)


def feed(db: Session, user_id: int, *, unread_only: bool = False, limit: int = 50) -> dict[str, Any]:
    generate(db, user_id)
    return {"items": repo.list_for_user(db, user_id, unread_only=unread_only, limit=limit),
            "unread_count": repo.unread_count(db, user_id)}


def unread_count(db: Session, user_id: int) -> int:
    generate(db, user_id)
    return repo.unread_count(db, user_id)


def mark_read(db: Session, user_id: int, notification_id: int) -> bool:
    return _commit(db, lambda: repo.mark_read(db, user_id, notification_id))


def mark_all_read(db: Session, user_id: int) -> int:
    return _commit(db, lambda: repo.mark_all_read(db, user_id))


def get_preferences(db: Session, user_id: int) -> dict[str, Any]:
    return repo.get_preferences(db, user_id)


def save_preferences(db: Session, user_id: int, reminder_days_before: int, in_app_notifications: bool) -> dict:
    _commit(db, lambda: repo.save_preferences(db, user_id, reminder_days_before, in_app_notifications))
    return repo.get_preferences(db, user_id)
