"""Platform analytics for administrators. Every number is computed from real rows at request time.

Database techniques used here:
  * generate_series + LEFT JOIN  -> weeks with no activity still appear (as 0) instead of disappearing
  * aggregate FILTER (WHERE ...) -> several counts in one pass over a table
  * window functions             -> running totals (SUM() OVER) and ranking (DENSE_RANK() OVER)
"""
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

WEEKS = 12

_WEEKLY_SQL = text("""
    WITH weeks AS (
        SELECT generate_series(date_trunc('week', now()) - make_interval(weeks => :weeks - 1),
                               date_trunc('week', now()), interval '1 week') AS week_start
    ),
    signups AS (
        SELECT date_trunc('week', created_at) AS week_start, count(*) AS n
        FROM users WHERE role = 'student' GROUP BY 1
    ),
    tracked AS (
        SELECT date_trunc('week', created_at) AS week_start, count(*) AS n
        FROM applications GROUP BY 1
    ),
    submitted AS (
        SELECT date_trunc('week', submitted_at) AS week_start, count(*) AS n
        FROM applications WHERE submitted_at IS NOT NULL GROUP BY 1
    )
    SELECT w.week_start::date AS week_start,
           coalesce(s.n, 0) AS new_students,
           coalesce(t.n, 0) AS applications_started,
           coalesce(sub.n, 0) AS applications_submitted,
           (SELECT count(*) FROM users WHERE role = 'student' AND created_at < w.week_start + interval '1 week')
               AS total_students
    FROM weeks w
    LEFT JOIN signups s ON s.week_start = w.week_start
    LEFT JOIN tracked t ON t.week_start = w.week_start
    LEFT JOIN submitted sub ON sub.week_start = w.week_start
    ORDER BY w.week_start
""")

_FUNNEL_SQL = text("""
    SELECT s.status, coalesce(count(a.id), 0) AS count
    FROM unnest(ARRAY['interested', 'planning', 'in_progress', 'submitted', 'interview', 'accepted', 'rejected',
                      'withdrawn']) WITH ORDINALITY AS s(status, pos)
    LEFT JOIN applications a ON a.status = s.status
    GROUP BY s.status, s.pos
    ORDER BY s.pos
""")

_CATEGORY_SQL = text("""
    SELECT c.name AS category,
           count(o.id) FILTER (WHERE o.status = 'published'
                               AND (o.deadline_at IS NULL OR o.deadline_at >= now() OR o.is_rolling)) AS open,
           count(o.id) FILTER (WHERE o.status = 'published' AND o.deadline_at < now() AND NOT o.is_rolling)
               AS expired,
           count(o.id) FILTER (WHERE o.status IN ('draft', 'under_review')) AS in_preparation
    FROM opportunity_categories c
    LEFT JOIN opportunities o ON o.category_id = c.id
    GROUP BY c.id, c.name
    HAVING count(o.id) > 0
    ORDER BY open DESC, c.name
""")

_DEADLINES_SQL = text("""
    WITH weeks AS (
        SELECT generate_series(date_trunc('week', now()), date_trunc('week', now()) + interval '7 weeks',
                               interval '1 week') AS week_start
    )
    SELECT w.week_start::date AS week_start, count(v.id) AS closing
    FROM weeks w
    LEFT JOIN v_opportunities_public v
           ON NOT v.is_rolling AND v.deadline_at >= now()
          AND v.deadline_at >= w.week_start AND v.deadline_at < w.week_start + interval '1 week'
    GROUP BY w.week_start
    ORDER BY w.week_start
""")

_TOP_SQL = text("""
    WITH interest AS (
        SELECT o.id, o.title, o.slug,
               (SELECT count(*) FROM saved_opportunities s WHERE s.opportunity_id = o.id) AS saves,
               (SELECT count(*) FROM applications a WHERE a.opportunity_id = o.id) AS applications
        FROM opportunities o
        WHERE o.status = 'published'
    )
    SELECT * FROM (
        SELECT id, title, slug, saves, applications,
               DENSE_RANK() OVER (ORDER BY saves + applications DESC) AS rank
        FROM interest
        WHERE saves + applications > 0
    ) ranked
    WHERE rank <= 5
    ORDER BY rank, title
    LIMIT 10
""")

_NOTIFICATION_SQL = text("""
    SELECT count(*) AS total,
           count(*) FILTER (WHERE is_read) AS read,
           count(*) FILTER (WHERE type = 'deadline_upcoming') AS deadline_reminders,
           count(*) FILTER (WHERE created_at >= now() - interval '7 days') AS last_7_days
    FROM notifications
""")


def platform_analytics(db: Session) -> dict[str, Any]:
    def rows(sql, **params) -> list[dict[str, Any]]:
        return [dict(r) for r in db.execute(sql, params).mappings()]

    return {
        "weeks": WEEKS,
        "weekly": rows(_WEEKLY_SQL, weeks=WEEKS),
        "application_funnel": rows(_FUNNEL_SQL),
        "listings_by_category": rows(_CATEGORY_SQL),
        "deadlines_by_week": rows(_DEADLINES_SQL),
        "most_interest": rows(_TOP_SQL),
        "notifications": dict(db.execute(_NOTIFICATION_SQL).mappings().one()),
        "sample_data_only": db.execute(text(
            "SELECT coalesce(bool_and(is_sample_data), true) FROM opportunities WHERE status = 'published'"
        )).scalar_one(),
    }
