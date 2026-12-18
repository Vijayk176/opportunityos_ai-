"""Demo 5 - Advanced SQL on the real (seeded) data.

Each query has a short explanation. Copy any of them into psql to run it yourself:
    docker exec -it opportunityos-db psql -U <user> -d <db>
"""
from sqlalchemy import text

from app.demos._common import DEMO_SCHEMA, ensure_demo_schema, result, session, table, title

QUERIES: list[tuple[str, str, str]] = [
    (
        "5.1 Window function: rank listings by deadline inside each category",
        "RANK() OVER (PARTITION BY ...) numbers rows per group without collapsing them like GROUP BY would.",
        """
SELECT category_name,
       title,
       days_left,
       RANK()   OVER (PARTITION BY category_name ORDER BY deadline_at NULLS LAST) AS rank_in_category,
       COUNT(*) OVER (PARTITION BY category_name)                            AS listings_in_category
FROM v_opportunities_public
WHERE NOT is_expired
ORDER BY category_name, rank_in_category
""",
    ),
    (
        "5.2 Recursive CTE: the category tree with depth and path",
        "WITH RECURSIVE starts from top-level categories and repeatedly joins children to walk the hierarchy.",
        """
WITH RECURSIVE tree AS (
    SELECT id, name, parent_id, 1 AS depth, name::text AS path
    FROM opportunity_categories WHERE parent_id IS NULL
    UNION ALL
    SELECT c.id, c.name, c.parent_id, t.depth + 1, t.path || ' > ' || c.name
    FROM opportunity_categories c JOIN tree t ON c.parent_id = t.id
)
SELECT depth, path FROM tree ORDER BY path
""",
    ),
    (
        "5.3 LATERAL join: the two soonest open listings for every top-level category",
        "LATERAL lets the subquery use columns of the current outer row (a 'for each' loop in SQL).",
        """
SELECT top.name AS category, soon.title, soon.days_left
FROM opportunity_categories top
CROSS JOIN LATERAL (
    SELECT v.title, v.days_left
    FROM v_opportunities_public v
    JOIN opportunity_categories c ON c.id = v.category_id
    WHERE (c.id = top.id OR c.parent_id = top.id) AND NOT v.is_expired
    ORDER BY v.deadline_at NULLS LAST
    LIMIT 2
) soon
WHERE top.parent_id IS NULL
ORDER BY category, soon.days_left NULLS LAST
""",
    ),
    (
        "5.4 ROLLUP: published listings (open and closed) per category and funding type, with subtotals",
        "GROUP BY ROLLUP(a, b) adds (a, all b) subtotal rows and one (all, all) total row; GROUPING() labels them.",
        """
SELECT CASE WHEN GROUPING(category_name) = 1 THEN '== ALL ==' ELSE category_name END AS category,
       CASE WHEN GROUPING(funding_type) = 1 THEN '(subtotal)' ELSE funding_type END   AS funding,
       count(*) AS listings
FROM v_opportunities_public
GROUP BY ROLLUP (category_name, funding_type)
ORDER BY GROUPING(category_name), category_name, GROUPING(funding_type), funding_type
""",
    ),
    (
        "5.5 Anti-join with NOT EXISTS: published listings that have no structured eligibility rules",
        "Useful for admins: these need a closer look at the official source.",
        """
SELECT v.title, v.organization_name
FROM v_opportunities_public v
WHERE NOT EXISTS (SELECT 1 FROM opportunity_eligibility_rules r WHERE r.opportunity_id = v.id)
ORDER BY v.title
""",
    ),
    (
        "5.6 CASE buckets + FILTER: how urgent are the open listings?",
        "count(*) FILTER (WHERE ...) is a conditional count; CASE turns numbers into readable groups.",
        """
SELECT CASE
           WHEN is_rolling                 THEN '4 rolling'
           WHEN days_left IS NULL          THEN '5 no deadline'
           WHEN days_left <= 7             THEN '1 this week'
           WHEN days_left <= 30            THEN '2 this month'
           ELSE                                 '3 later'
       END AS urgency,
       count(*) AS listings,
       count(*) FILTER (WHERE funding_type = 'fully_funded') AS fully_funded
FROM v_opportunities_public
WHERE NOT is_expired
GROUP BY 1
ORDER BY 1
""",
    ),
    (
        "5.7 JSONB: what happened recently, read from the audit log",
        "old_data / new_data are JSONB: ? tests for a key, ->> reads a field as text. The table is append-only (trigger).",
        """
SELECT action,
       count(*)                                           AS times,
       max(created_at)::timestamp(0)                      AS last_time,
       count(*) FILTER (WHERE new_data ? 'status')        AS with_status,
       string_agg(DISTINCT new_data ->> 'status', ', ')   AS statuses_written
FROM audit_logs
GROUP BY action
ORDER BY times DESC
""",
    ),
]

MATERIALIZED_VIEW = f"""
CREATE MATERIALIZED VIEW {DEMO_SCHEMA}.mv_country_stats AS
SELECT coalesce(ct.name, 'Online / not stated') AS country,
       count(*)                                  AS open_listings,
       min(v.deadline_at)::date                  AS next_deadline
FROM v_opportunities_public v
LEFT JOIN countries ct ON ct.code = v.country_code
WHERE NOT v.is_expired
GROUP BY 1
"""


# The audit log only fills up when people use the app, so a brand-new database (e.g. in CI) has no rows yet.
MAY_BE_EMPTY = {"5.7"}


def run() -> dict[str, bool]:
    checks: dict[str, bool] = {}
    title("DEMO 5  Advanced SQL on the seeded data")
    with session() as conn:
        for heading, explanation, sql in QUERIES:
            print(f"\n  {heading}\n  {explanation}")
            rows = [dict(r) for r in conn.execute(text(sql)).mappings()]
            table(rows, limit=40)
            key = heading.split()[0]
            if not rows and key in MAY_BE_EMPTY:
                print("  (empty on a freshly seeded database: log in and use the app once, then run this again)")
            checks[key] = len(rows) > 0 or key in MAY_BE_EMPTY
        conn.commit()

    ensure_demo_schema()
    print("\n  5.8 Materialized view: a stored query result you refresh on demand")
    print("  Fast to read (it is a real table), but it can be stale until REFRESH MATERIALIZED VIEW runs.")
    with session() as conn:
        conn.execute(text(f"DROP MATERIALIZED VIEW IF EXISTS {DEMO_SCHEMA}.mv_country_stats"))
        conn.execute(text(MATERIALIZED_VIEW))
        conn.execute(text(f"REFRESH MATERIALIZED VIEW {DEMO_SCHEMA}.mv_country_stats"))
        rows = [dict(r) for r in conn.execute(
            text(f"SELECT * FROM {DEMO_SCHEMA}.mv_country_stats ORDER BY open_listings DESC, country")).mappings()]
        table(rows)
        total_mv = sum(r["open_listings"] for r in rows)
        total_live = conn.execute(text("SELECT count(*) FROM v_opportunities_public WHERE NOT is_expired")).scalar_one()
        checks["materialized_view_matches_live_data"] = total_mv == total_live
        conn.execute(text(f"DROP MATERIALIZED VIEW {DEMO_SCHEMA}.mv_country_stats"))
        conn.commit()
    result(checks["materialized_view_matches_live_data"],
           f"materialized view total ({total_mv}) equals the live count ({total_live}) right after REFRESH")
    return checks
