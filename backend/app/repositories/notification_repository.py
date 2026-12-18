"""SQL for in-app notifications.

Duplicate protection lives in the DATABASE, not in Python: notifications has UNIQUE (user_id, dedupe_key), and
every insert below uses ON CONFLICT DO NOTHING. Two generators running at the same moment (two browser tabs, a
cron job and a page load) therefore cannot create the same reminder twice: the second insert waits for the first
transaction's unique-index entry, sees the conflict and skips the row.
"""
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

# Listings the student is watching: saved, or tracked in an application that is not finished yet.
_WATCHED = """
    SELECT s.user_id, s.opportunity_id FROM saved_opportunities s
    UNION
    SELECT a.user_id, a.opportunity_id FROM applications a
    WHERE a.status IN ('interested', 'planning', 'in_progress')
"""

# Official deadline reminders, in two stages: inside the student's reminder window, and the final 24 hours.
# The dedupe key contains the deadline itself, so if an admin moves the deadline a fresh reminder is allowed.
_DEADLINE_SQL = text(f"""
    WITH watched AS ({_WATCHED}),
    due AS (
        SELECT w.user_id, v.id AS opportunity_id, v.title, v.slug, v.deadline_at,
               coalesce(v.deadline_timezone, 'UTC') AS tz,
               CASE WHEN v.deadline_at <= now() + interval '1 day' THEN 'final' ELSE 'window' END AS stage
        FROM watched w
        JOIN v_opportunities_public v ON v.id = w.opportunity_id
        JOIN users u ON u.id = w.user_id AND u.is_active
        LEFT JOIN user_preferences p ON p.user_id = w.user_id
        WHERE NOT v.is_rolling
          AND v.deadline_at > now()
          AND v.deadline_at <= now() + make_interval(days => greatest(coalesce(p.reminder_days_before, 7), 1))
          AND coalesce(p.in_app_notifications, true)
          AND (CAST(:user_id AS bigint) IS NULL OR w.user_id = CAST(:user_id AS bigint))
    )
    INSERT INTO notifications (user_id, type, title, body, link_path, dedupe_key)
    SELECT user_id, 'deadline_upcoming',
           left(CASE stage WHEN 'final' THEN 'Closes within 24 hours: ' ELSE 'Deadline coming up: ' END || title, 200),
           'Applications close ' || to_char(deadline_at AT TIME ZONE tz, 'DD Mon YYYY, HH24:MI') || ' (' || tz || ').',
           '/opportunities/' || slug,
           'deadline:' || opportunity_id || ':' || extract(epoch FROM deadline_at)::bigint || ':' || stage
    FROM due
    ON CONFLICT (user_id, dedupe_key) DO NOTHING
    RETURNING id
""")

# The student's own target date on an application (applications.personal_deadline).
_PERSONAL_SQL = text("""
    INSERT INTO notifications (user_id, type, title, body, link_path, dedupe_key)
    SELECT a.user_id, 'reminder',
           left('Your target date is near: ' || o.title, 200),
           'You planned to finish this application by ' || to_char(a.personal_deadline, 'DD Mon YYYY') || '.',
           '/applications/' || a.id,
           'personal:' || a.id || ':' || a.personal_deadline
    FROM applications a
    JOIN opportunities o ON o.id = a.opportunity_id
    JOIN users u ON u.id = a.user_id AND u.is_active
    LEFT JOIN user_preferences p ON p.user_id = a.user_id
    WHERE a.status IN ('interested', 'planning', 'in_progress')
      AND a.personal_deadline BETWEEN CURRENT_DATE
          AND CURRENT_DATE + greatest(coalesce(p.reminder_days_before, 7), 1)
      AND coalesce(p.in_app_notifications, true)
      AND (CAST(:user_id AS bigint) IS NULL OR a.user_id = CAST(:user_id AS bigint))
    ON CONFLICT (user_id, dedupe_key) DO NOTHING
    RETURNING id
""")

# A change an admin made to a listing that students are watching (deadline moved, listing archived).
_WATCHERS_SQL = text(f"""
    INSERT INTO notifications (user_id, type, title, body, link_path, dedupe_key)
    SELECT DISTINCT w.user_id, :type, left(:title, 200), :body, :link, :key
    FROM ({_WATCHED}) w
    JOIN users u ON u.id = w.user_id AND u.is_active
    LEFT JOIN user_preferences p ON p.user_id = w.user_id
    WHERE w.opportunity_id = :opportunity_id AND coalesce(p.in_app_notifications, true)
    ON CONFLICT (user_id, dedupe_key) DO NOTHING
    RETURNING id
""")


def generate_deadline_reminders(db: Session, user_id: int | None = None) -> int:
    """Insert every reminder that is due. Returns how many NEW rows were created (0 when all already exist)."""
    created = len(db.execute(_DEADLINE_SQL, {"user_id": user_id}).all())
    created += len(db.execute(_PERSONAL_SQL, {"user_id": user_id}).all())
    return created


def notify_watchers(db: Session, opportunity_id: int, *, type_: str, title: str, body: str, link: str,
                    dedupe_key: str) -> int:
    rows = db.execute(_WATCHERS_SQL, {"opportunity_id": opportunity_id, "type": type_, "title": title,
                                      "body": body, "link": link, "key": dedupe_key}).all()
    return len(rows)


def list_for_user(db: Session, user_id: int, *, unread_only: bool, limit: int) -> list[dict[str, Any]]:
    rows = db.execute(text("""
        SELECT id, type, title, body, link_path, is_read, read_at, created_at
        FROM notifications
        WHERE user_id = :u AND (NOT :unread_only OR NOT is_read)
        ORDER BY created_at DESC, id DESC
        LIMIT :limit
    """), {"u": user_id, "unread_only": unread_only, "limit": limit}).mappings().all()
    return [dict(r) for r in rows]


def unread_count(db: Session, user_id: int) -> int:
    # Served by the partial index ix_notifications_user_unread (WHERE NOT is_read).
    return db.execute(text("SELECT count(*) FROM notifications WHERE user_id = :u AND NOT is_read"),
                      {"u": user_id}).scalar_one()


def mark_read(db: Session, user_id: int, notification_id: int) -> bool:
    """Only the owner's row can match, so another user's id behaves exactly like a missing one."""
    row = db.execute(text("""
        UPDATE notifications SET is_read = true, read_at = coalesce(read_at, now())
        WHERE id = :id AND user_id = :u
        RETURNING id
    """), {"id": notification_id, "u": user_id}).first()
    return row is not None


def mark_all_read(db: Session, user_id: int) -> int:
    rows = db.execute(text("""
        UPDATE notifications SET is_read = true, read_at = now()
        WHERE user_id = :u AND NOT is_read
        RETURNING id
    """), {"u": user_id}).all()
    return len(rows)


def get_preferences(db: Session, user_id: int) -> dict[str, Any]:
    row = db.execute(text("""
        SELECT reminder_days_before, in_app_notifications FROM user_preferences WHERE user_id = :u
    """), {"u": user_id}).mappings().first()
    return dict(row) if row else {"reminder_days_before": 7, "in_app_notifications": True}


def save_preferences(db: Session, user_id: int, reminder_days_before: int, in_app_notifications: bool) -> None:
    db.execute(text("""
        INSERT INTO user_preferences (user_id, reminder_days_before, in_app_notifications)
        VALUES (:u, :d, :n)
        ON CONFLICT (user_id) DO UPDATE
        SET reminder_days_before = EXCLUDED.reminder_days_before,
            in_app_notifications = EXCLUDED.in_app_notifications
    """), {"u": user_id, "d": reminder_days_before, "n": in_app_notifications})
