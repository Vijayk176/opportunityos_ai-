"""SQL for opportunity discovery: search, filters, sorting, pagination, detail, saved items.

Written as explicit SQL on purpose: every query here can be copied into
psql and run with EXPLAIN ANALYZE. All user input goes through bound parameters (:name),
never string formatting, so SQL injection is not possible.
"""
from dataclasses import dataclass
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

PAGE_SIZE_MAX = 50


@dataclass(frozen=True)
class SearchFilters:
    q: str | None = None
    category: str | None = None   # category slug; includes its subcategories
    country: str | None = None    # ISO alpha-2
    funding: str | None = None
    degree: str | None = None     # degree level code
    field: str | None = None      # academic field slug
    remote: bool | None = None
    include_expired: bool = False


def _escape_like(value: str) -> str:
    """Make % and _ literal inside an ILIKE pattern."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


# Columns shared by the list and detail queries (one summary card).
_SUMMARY_COLUMNS = """
    v.id, v.slug, v.title, v.summary,
    v.category_name, v.category_slug, v.organization_name,
    v.country_code, ct.name AS country_name, v.location_text, v.is_remote,
    v.funding_type, v.deadline_at, v.deadline_timezone, v.is_rolling,
    v.is_expired, v.days_left, v.verification_status, v.is_sample_data,
    v.published_at,
    CASE WHEN CAST(:user_id AS bigint) IS NULL THEN false
         ELSE EXISTS (SELECT 1 FROM saved_opportunities s
                      WHERE s.user_id = :user_id AND s.opportunity_id = v.id)
    END AS is_saved
"""


def _where(filters: SearchFilters) -> tuple[list[str], dict[str, Any]]:
    clauses: list[str] = []
    params: dict[str, Any] = {}
    if filters.q:
        # Full-text search (GIN index on search_vector) OR a title substring match for short/partial words.
        clauses.append(
            "(o.search_vector @@ websearch_to_tsquery('english', :q) "
            "OR v.title ILIKE :q_like ESCAPE '\\')"
        )
        params["q"] = filters.q
        params["q_like"] = f"%{_escape_like(filters.q)}%"
    if filters.category:
        clauses.append(
            "v.category_id IN (SELECT c.id FROM opportunity_categories c "
            "LEFT JOIN opportunity_categories p ON p.id = c.parent_id "
            "WHERE c.slug = :category OR p.slug = :category)"
        )
        params["category"] = filters.category
    if filters.country:
        clauses.append("v.country_code = :country")
        params["country"] = filters.country.upper()
    if filters.funding:
        clauses.append("v.funding_type = :funding")
        params["funding"] = filters.funding
    if filters.degree:
        clauses.append(
            "EXISTS (SELECT 1 FROM opportunity_degree_levels d "
            "WHERE d.opportunity_id = v.id AND d.degree_level_code = :degree)"
        )
        params["degree"] = filters.degree
    if filters.field:
        clauses.append(
            "EXISTS (SELECT 1 FROM opportunity_fields f JOIN academic_fields af ON af.id = f.field_id "
            "WHERE f.opportunity_id = v.id AND af.slug = :field)"
        )
        params["field"] = filters.field
    if filters.remote is not None:
        clauses.append("v.is_remote = :remote")
        params["remote"] = filters.remote
    if not filters.include_expired:
        clauses.append("NOT v.is_expired")
    return clauses, params


def _order_by(sort: str, has_query: bool) -> str:
    # Open listings first, soonest deadline first, rolling/no-deadline last; id makes paging stable.
    by_deadline = "v.is_expired, v.deadline_at ASC NULLS LAST, v.id"
    if sort == "newest":
        return "v.published_at DESC, v.id DESC"
    if sort == "relevance" and has_query:
        return "rank DESC, " + by_deadline
    return by_deadline


def search(
    db: Session, filters: SearchFilters, sort: str, page: int, page_size: int, user_id: int | None
) -> tuple[list[dict[str, Any]], int]:
    clauses, params = _where(filters)
    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    rank_sql = (
        "ts_rank_cd(o.search_vector, websearch_to_tsquery('english', :q))" if filters.q else "0"
    )
    params |= {"user_id": user_id, "limit": page_size, "offset": (page - 1) * page_size}

    # count(*) OVER () = window function: total matching rows, returned with each page row,
    # so we need only ONE round trip for both the page and the total.
    sql = text(f"""
        SELECT {_SUMMARY_COLUMNS},
               {rank_sql} AS rank,
               count(*) OVER () AS total_count
        FROM v_opportunities_public v
        JOIN opportunities o ON o.id = v.id
        LEFT JOIN countries ct ON ct.code = v.country_code
        {where_sql}
        ORDER BY {_order_by(sort, bool(filters.q))}
        LIMIT :limit OFFSET :offset
    """)
    rows = [dict(r) for r in db.execute(sql, params).mappings()]
    if rows:
        return rows, rows[0]["total_count"]
    if page == 1:
        return [], 0
    # Asked for a page past the end: still report the real total.
    count_sql = text(f"""
        SELECT count(*) FROM v_opportunities_public v
        JOIN opportunities o ON o.id = v.id {where_sql}
    """)
    return [], db.execute(count_sql, params).scalar_one()


def get_by_slug(db: Session, slug: str, user_id: int | None) -> dict[str, Any] | None:
    sql = text(f"""
        SELECT {_SUMMARY_COLUMNS},
               o.description, o.benefits_text, o.application_url, o.last_verified_at,
               org.website_url AS organization_website,
               (SELECT a.id FROM applications a
                WHERE a.user_id = :user_id AND a.opportunity_id = v.id) AS application_id
        FROM v_opportunities_public v
        JOIN opportunities o ON o.id = v.id
        JOIN organizations org ON org.id = v.organization_id
        LEFT JOIN countries ct ON ct.code = v.country_code
        WHERE v.slug = :slug
    """)
    row = db.execute(sql, {"slug": slug, "user_id": user_id}).mappings().first()
    if row is None:
        return None
    detail = dict(row)
    oid = detail["id"]
    detail["degree_levels"] = list(db.execute(text("""
        SELECT dl.name FROM opportunity_degree_levels d
        JOIN degree_levels dl ON dl.code = d.degree_level_code
        WHERE d.opportunity_id = :id ORDER BY dl.rank
    """), {"id": oid}).scalars())
    detail["fields"] = list(db.execute(text("""
        SELECT af.name FROM opportunity_fields f
        JOIN academic_fields af ON af.id = f.field_id
        WHERE f.opportunity_id = :id ORDER BY af.name
    """), {"id": oid}).scalars())
    detail["eligibility_rules"] = [dict(r) for r in db.execute(text("""
        SELECT r.rule_type, r.operator, r.value_numeric, r.value_scale, r.value_text,
               r.is_mandatory, r.description, src.url AS source_url,
               coalesce(array_agg(c.name ORDER BY c.name) FILTER (WHERE c.code IS NOT NULL),
                        '{}') AS countries
        FROM opportunity_eligibility_rules r
        LEFT JOIN eligibility_rule_countries rc ON rc.rule_id = r.id
        LEFT JOIN countries c ON c.code = rc.country_code
        LEFT JOIN official_sources src ON src.id = r.source_id
        WHERE r.opportunity_id = :id
        GROUP BY r.id, src.url
        ORDER BY r.is_mandatory DESC, r.id
    """), {"id": oid}).mappings()]
    detail["sources"] = [dict(r) for r in db.execute(text("""
        SELECT url, source_type, title, is_primary, last_checked_at
        FROM official_sources WHERE opportunity_id = :id
        ORDER BY is_primary DESC, id
    """), {"id": oid}).mappings()]
    return detail


def filter_options(db: Session) -> dict[str, list[dict[str, Any]]]:
    """Facet counts over OPEN published listings (what a student can still apply to)."""
    categories = db.execute(text("""
        SELECT top.slug AS value, top.name AS label, count(v.id) AS count
        FROM opportunity_categories top
        LEFT JOIN opportunity_categories c ON c.id = top.id OR c.parent_id = top.id
        LEFT JOIN v_opportunities_public v ON v.category_id = c.id AND NOT v.is_expired
        WHERE top.parent_id IS NULL
        GROUP BY top.id ORDER BY top.name
    """)).mappings()
    countries = db.execute(text("""
        SELECT ct.code AS value, ct.name AS label, count(*) AS count
        FROM v_opportunities_public v JOIN countries ct ON ct.code = v.country_code
        WHERE NOT v.is_expired
        GROUP BY ct.code ORDER BY ct.name
    """)).mappings()
    funding = db.execute(text("""
        SELECT v.funding_type AS value, v.funding_type AS label, count(*) AS count
        FROM v_opportunities_public v WHERE NOT v.is_expired
        GROUP BY v.funding_type ORDER BY v.funding_type
    """)).mappings()
    degrees = db.execute(text("""
        SELECT dl.code AS value, dl.name AS label, count(v.id) AS count
        FROM degree_levels dl
        LEFT JOIN opportunity_degree_levels d ON d.degree_level_code = dl.code
        LEFT JOIN v_opportunities_public v ON v.id = d.opportunity_id AND NOT v.is_expired
        GROUP BY dl.code ORDER BY dl.rank
    """)).mappings()
    return {
        "categories": [dict(r) for r in categories],
        "countries": [dict(r) for r in countries],
        "funding_types": [dict(r) for r in funding],
        "degree_levels": [dict(r) for r in degrees],
    }


def get_public_brief(db: Session, opportunity_id: int) -> dict[str, Any] | None:
    row = db.execute(
        text("SELECT id, is_expired FROM v_opportunities_public WHERE id = :id"), {"id": opportunity_id}
    ).mappings().first()
    return dict(row) if row else None


def is_published(db: Session, opportunity_id: int) -> bool:
    return db.execute(
        text("SELECT EXISTS (SELECT 1 FROM v_opportunities_public WHERE id = :id)"), {"id": opportunity_id}
    ).scalar_one()


def save(db: Session, user_id: int, opportunity_id: int) -> bool:
    """Returns True if newly saved; saving twice is harmless (primary key + ON CONFLICT)."""
    result = db.execute(text("""
        INSERT INTO saved_opportunities (user_id, opportunity_id) VALUES (:u, :o)
        ON CONFLICT (user_id, opportunity_id) DO NOTHING
        RETURNING 1
    """), {"u": user_id, "o": opportunity_id})
    return result.first() is not None


def unsave(db: Session, user_id: int, opportunity_id: int) -> bool:
    result = db.execute(
        text("DELETE FROM saved_opportunities WHERE user_id = :u AND opportunity_id = :o RETURNING 1"),
        {"u": user_id, "o": opportunity_id},
    )
    return result.first() is not None


def list_saved(db: Session, user_id: int) -> list[dict[str, Any]]:
    """Saved items, newest first. Expired ones stay visible (and are labelled) so nothing silently vanishes."""
    sql = text(f"""
        SELECT {_SUMMARY_COLUMNS}, s.saved_at
        FROM saved_opportunities s
        JOIN v_opportunities_public v ON v.id = s.opportunity_id
        LEFT JOIN countries ct ON ct.code = v.country_code
        WHERE s.user_id = :user_id
        ORDER BY s.saved_at DESC, v.id DESC
    """)
    return [dict(r) for r in db.execute(sql, {"user_id": user_id}).mappings()]
