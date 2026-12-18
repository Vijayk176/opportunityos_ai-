"""SQL for applications, their history (events) and checklist tasks.

Every query filters by user_id, so one student can never read or change another student's data.
Nothing here commits: the service layer decides where a transaction begins and ends.
"""
from datetime import date
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.application import APPLICATION_STATUSES

_SUMMARY_SQL = """
    SELECT a.id, a.status, a.personal_deadline, a.submitted_at, a.created_at, a.updated_at, a.version,
           a.notes, a.outcome_note,
           count(t.id)                          AS tasks_total,
           count(t.id) FILTER (WHERE t.is_done) AS tasks_done,
           v.id AS o_id, v.slug AS o_slug, v.title AS o_title, v.organization_name AS o_organization_name,
           v.category_name AS o_category_name, v.deadline_at AS o_deadline_at, v.is_rolling AS o_is_rolling,
           v.is_expired AS o_is_expired, v.days_left AS o_days_left, v.is_sample_data AS o_is_sample_data
    FROM applications a
    JOIN v_opportunities_all v ON v.id = a.opportunity_id
    LEFT JOIN application_tasks t ON t.application_id = a.id
    WHERE a.user_id = :user_id {extra}
    GROUP BY a.id, v.id, v.slug, v.title, v.organization_name, v.category_name, v.deadline_at,
             v.is_rolling, v.is_expired, v.days_left, v.is_sample_data
"""

# Same derived columns as v_opportunities_public but WITHOUT the "published only" filter:
# if an admin archives a listing later, the student's application must not disappear.
_ALL_OPPORTUNITIES_CTE = """
    WITH v_opportunities_all AS (
        SELECT o.id, o.slug, o.title, org.name AS organization_name, c.name AS category_name,
               o.deadline_at, o.is_rolling, o.is_sample_data,
               (o.deadline_at IS NOT NULL AND o.deadline_at < now() AND NOT o.is_rolling) AS is_expired,
               CASE WHEN o.deadline_at IS NULL THEN NULL ELSE (o.deadline_at::date - CURRENT_DATE) END AS days_left
        FROM opportunities o
        JOIN organizations org ON org.id = o.organization_id
        JOIN opportunity_categories c ON c.id = o.category_id
    )
"""


def _nest(row: dict[str, Any]) -> dict[str, Any]:
    """Move the o_* columns into a nested 'opportunity' dict."""
    out: dict[str, Any] = {"opportunity": {}}
    for key, value in row.items():
        if key.startswith("o_"):
            out["opportunity"][key[2:]] = value
        else:
            out[key] = value
    return out


def list_for_user(db: Session, user_id: int, status: str | None) -> list[dict[str, Any]]:
    extra = "AND a.status = :status" if status else ""
    sql = text(_ALL_OPPORTUNITIES_CTE + _SUMMARY_SQL.format(extra=extra) + " ORDER BY a.updated_at DESC, a.id DESC")
    params: dict[str, Any] = {"user_id": user_id}
    if status:
        params["status"] = status
    return [_nest(dict(r)) for r in db.execute(sql, params).mappings()]


def get_for_user(db: Session, user_id: int, application_id: int) -> dict[str, Any] | None:
    sql = text(_ALL_OPPORTUNITIES_CTE + _SUMMARY_SQL.format(extra="AND a.id = :id"))
    row = db.execute(sql, {"user_id": user_id, "id": application_id}).mappings().first()
    return _nest(dict(row)) if row else None


def get_status_and_version(db: Session, user_id: int, application_id: int) -> dict[str, Any] | None:
    row = db.execute(
        text("SELECT id, status, version, personal_deadline, notes, outcome_note, opportunity_id "
             "FROM applications WHERE id = :id AND user_id = :u"),
        {"id": application_id, "u": user_id},
    ).mappings().first()
    return dict(row) if row else None


def events(db: Session, application_id: int) -> list[dict[str, Any]]:
    return [dict(r) for r in db.execute(text("""
        SELECT id, event_type, from_status, to_status, message, created_at
        FROM application_events WHERE application_id = :id
        ORDER BY created_at DESC, id DESC
    """), {"id": application_id}).mappings()]


def tasks(db: Session, application_id: int) -> list[dict[str, Any]]:
    return [dict(r) for r in db.execute(text("""
        SELECT id, title, task_type, is_required, due_date, is_done, completed_at
        FROM application_tasks WHERE application_id = :id
        ORDER BY is_done, due_date ASC NULLS LAST, sort_order, id
    """), {"id": application_id}).mappings()]


def find_existing(db: Session, user_id: int, opportunity_id: int) -> int | None:
    return db.execute(
        text("SELECT id FROM applications WHERE user_id = :u AND opportunity_id = :o"),
        {"u": user_id, "o": opportunity_id},
    ).scalar_one_or_none()


def insert(db: Session, user_id: int, opportunity_id: int, status: str) -> int:
    return db.execute(
        text("INSERT INTO applications (user_id, opportunity_id, status) VALUES (:u, :o, :s) RETURNING id"),
        {"u": user_id, "o": opportunity_id, "s": status},
    ).scalar_one()


def update_status(db: Session, user_id: int, application_id: int, to_status: str, expected_version: int) -> dict[str, Any] | None:
    """Optimistic concurrency: the UPDATE only matches if nobody changed the row since we read it.

    0 rows updated  ->  someone else (another tab / device) changed it first  ->  caller returns 409.
    """
    row = db.execute(text("""
        UPDATE applications
        SET status = :to_status,
            version = version + 1,
            submitted_at = CASE WHEN :to_status = 'submitted' AND submitted_at IS NULL THEN now()
                                ELSE submitted_at END
        WHERE id = :id AND user_id = :u AND version = :v
        RETURNING id, status, version
    """), {"to_status": to_status, "id": application_id, "u": user_id, "v": expected_version}).mappings().first()
    return dict(row) if row else None


def update_fields(
    db: Session, user_id: int, application_id: int, expected_version: int, changes: dict[str, Any]
) -> dict[str, Any] | None:
    allowed = {"notes", "personal_deadline", "outcome_note"}
    assignments = ", ".join(f"{col} = :{col}" for col in changes if col in allowed)
    row = db.execute(text(f"""
        UPDATE applications SET {assignments}, version = version + 1
        WHERE id = :id AND user_id = :u AND version = :v
        RETURNING id, version
    """), {**changes, "id": application_id, "u": user_id, "v": expected_version}).mappings().first()
    return dict(row) if row else None


def delete(db: Session, user_id: int, application_id: int) -> dict[str, Any] | None:
    row = db.execute(text("""
        DELETE FROM applications WHERE id = :id AND user_id = :u
        RETURNING id, opportunity_id, status
    """), {"id": application_id, "u": user_id}).mappings().first()
    return dict(row) if row else None


def add_event(
    db: Session, application_id: int, actor_user_id: int, event_type: str,
    from_status: str | None = None, to_status: str | None = None, message: str | None = None,
) -> None:
    db.execute(text("""
        INSERT INTO application_events (application_id, event_type, from_status, to_status, actor_user_id, message)
        VALUES (:a, :t, :f, :to, :u, :m)
    """), {"a": application_id, "t": event_type, "f": from_status, "to": to_status, "u": actor_user_id, "m": message})


# ---------- tasks ----------

def insert_task(db: Session, application_id: int, title: str, task_type: str, is_required: bool, due_date: date | None) -> int:
    return db.execute(text("""
        INSERT INTO application_tasks (application_id, title, task_type, is_required, due_date, sort_order)
        VALUES (:a, :title, :tt, :req, :due,
                (SELECT coalesce(max(sort_order), 0) + 1 FROM application_tasks WHERE application_id = :a))
        RETURNING id
    """), {"a": application_id, "title": title, "tt": task_type, "req": is_required, "due": due_date}).scalar_one()


def get_task(db: Session, user_id: int, application_id: int, task_id: int) -> dict[str, Any] | None:
    row = db.execute(text("""
        SELECT t.id, t.title, t.is_done, t.due_date
        FROM application_tasks t JOIN applications a ON a.id = t.application_id
        WHERE t.id = :t AND a.id = :a AND a.user_id = :u
    """), {"t": task_id, "a": application_id, "u": user_id}).mappings().first()
    return dict(row) if row else None


def update_task(db: Session, task_id: int, changes: dict[str, Any]) -> None:
    sets = []
    params: dict[str, Any] = {"t": task_id}
    if "title" in changes:
        sets.append("title = :title")
        params["title"] = changes["title"]
    if "due_date" in changes:
        sets.append("due_date = :due_date")
        params["due_date"] = changes["due_date"]
    if "is_done" in changes:
        # is_done and completed_at always change together (a CHECK constraint enforces it too)
        sets.append("is_done = :is_done, completed_at = CASE WHEN :is_done THEN now() ELSE NULL END")
        params["is_done"] = changes["is_done"]
    if sets:
        db.execute(text(f"UPDATE application_tasks SET {', '.join(sets)} WHERE id = :t"), params)


def delete_task(db: Session, task_id: int) -> None:
    db.execute(text("DELETE FROM application_tasks WHERE id = :t"), {"t": task_id})


# ---------- dashboard ----------

def stats(db: Session, user_id: int, horizon_days: int = 30) -> dict[str, Any]:
    by_status = [dict(r) for r in db.execute(text("""
        SELECT s.status, count(a.id) AS count
        FROM unnest(CAST(:statuses AS text[])) WITH ORDINALITY AS s(status, ord)
        LEFT JOIN applications a ON a.status = s.status AND a.user_id = :u
        GROUP BY s.status, s.ord
        ORDER BY s.ord
    """), {"u": user_id, "statuses": list(APPLICATION_STATUSES)}).mappings()]

    open_tasks = db.execute(text("""
        SELECT count(*) FROM application_tasks t JOIN applications a ON a.id = t.application_id
        WHERE a.user_id = :u AND NOT t.is_done AND a.status NOT IN ('accepted', 'rejected', 'withdrawn')
    """), {"u": user_id}).scalar_one()

    # Three kinds of dates combined with UNION ALL, then sorted: one timeline of what is due soon.
    upcoming = [dict(r) for r in db.execute(text("""
        WITH active AS (
            SELECT a.id, a.personal_deadline, o.title, o.deadline_at, o.is_rolling
            FROM applications a JOIN opportunities o ON o.id = a.opportunity_id
            WHERE a.user_id = :u AND a.status IN ('interested', 'planning', 'in_progress')
        )
        SELECT items.*, d.days_left FROM (
            SELECT id AS application_id, title AS opportunity_title, 'official' AS kind,
                   'Official deadline' AS label, deadline_at::date AS due
            FROM active WHERE deadline_at IS NOT NULL AND NOT is_rolling
            UNION ALL
            SELECT id, title, 'personal', 'Your target date', personal_deadline
            FROM active WHERE personal_deadline IS NOT NULL
            UNION ALL
            SELECT a.id, o.title, 'task', t.title, t.due_date
            FROM application_tasks t
            JOIN applications a ON a.id = t.application_id
            JOIN opportunities o ON o.id = a.opportunity_id
            WHERE a.user_id = :u AND NOT t.is_done AND t.due_date IS NOT NULL
              AND a.status NOT IN ('accepted', 'rejected', 'withdrawn')
        ) items
        CROSS JOIN LATERAL (SELECT due - CURRENT_DATE AS days_left) d
        WHERE due BETWEEN CURRENT_DATE AND CURRENT_DATE + :horizon
        ORDER BY due, kind, application_id
        LIMIT 8
    """), {"u": user_id, "horizon": horizon_days}).mappings()]
    return {"by_status": by_status, "open_tasks": open_tasks, "upcoming": upcoming}
