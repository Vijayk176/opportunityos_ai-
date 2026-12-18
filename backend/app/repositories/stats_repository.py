"""Read-only aggregate queries for public statistics (computed from real rows, never hardcoded)."""
from sqlalchemy import text
from sqlalchemy.orm import Session

PUBLIC_STATS_SQL = text("""
    SELECT
        count(*) FILTER (WHERE NOT is_expired)                                   AS open_opportunities,
        count(*) FILTER (WHERE is_expired)                                       AS expired_opportunities,
        count(DISTINCT category_id)                                              AS categories,
        count(DISTINCT country_code)                                             AS countries,
        count(*) FILTER (WHERE NOT is_expired AND funding_type = 'fully_funded') AS fully_funded_open,
        coalesce(bool_and(is_sample_data), true)                                 AS sample_data_only
    FROM v_opportunities_public
""")


def get_public_stats(db: Session) -> dict[str, int | bool]:
    row = db.execute(PUBLIC_STATS_SQL).mappings().one()
    return dict(row)
