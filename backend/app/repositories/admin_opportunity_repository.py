"""SQL for the admin side of opportunities. Every function runs inside the caller's transaction."""
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

SCALAR_FIELDS = ("title", "summary", "description", "category_id", "organization_id", "country_code",
                 "location_text", "is_remote", "funding_type", "benefits_text", "deadline_at", "deadline_timezone",
                 "is_rolling", "application_url")


def list_rows(db: Session, status: str | None, q: str | None) -> list[dict[str, Any]]:
    rows = db.execute(text("""
        SELECT o.id, o.slug, o.title, o.status, o.verification_status, o.version, org.name AS organization_name,
               c.name AS category_name, o.deadline_at, o.is_rolling, o.is_sample_data, o.updated_at,
               (SELECT count(*) FROM knowledge_documents d WHERE d.opportunity_id = o.id) AS document_count,
               (SELECT count(*) FROM applications a WHERE a.opportunity_id = o.id) AS application_count
        FROM opportunities o
        JOIN organizations org ON org.id = o.organization_id
        JOIN opportunity_categories c ON c.id = o.category_id
        WHERE (CAST(:status AS text) IS NULL OR o.status = :status)
          AND (CAST(:q AS text) IS NULL OR o.title ILIKE '%' || :q || '%' OR org.name ILIKE '%' || :q || '%')
        ORDER BY o.updated_at DESC, o.id DESC
    """), {"status": status, "q": q}).mappings()
    return [dict(r) for r in rows]


def get_row(db: Session, opportunity_id: int) -> dict[str, Any] | None:
    row = db.execute(text("""
        SELECT o.*, c.slug AS category_slug FROM opportunities o
        JOIN opportunity_categories c ON c.id = o.category_id WHERE o.id = :id
    """), {"id": opportunity_id}).mappings().first()
    return dict(row) if row else None


def children(db: Session, opportunity_id: int) -> dict[str, Any]:
    p = {"id": opportunity_id}
    rules = [dict(r) for r in db.execute(text("""
        SELECT r.id, r.rule_type, r.operator, r.value_numeric, r.value_scale, r.value_text, r.is_mandatory,
               r.description,
               coalesce((SELECT array_agg(rc.country_code ORDER BY rc.country_code)
                         FROM eligibility_rule_countries rc WHERE rc.rule_id = r.id), '{}') AS countries
        FROM opportunity_eligibility_rules r WHERE r.opportunity_id = :id ORDER BY r.id
    """), p).mappings()]
    return {
        "degree_levels": list(db.execute(text(
            "SELECT degree_level_code FROM opportunity_degree_levels WHERE opportunity_id = :id ORDER BY 1"),
            p).scalars()),
        "field_slugs": list(db.execute(text(
            "SELECT af.slug FROM opportunity_fields f JOIN academic_fields af ON af.id = f.field_id "
            "WHERE f.opportunity_id = :id ORDER BY 1"), p).scalars()),
        "rules": rules,
        "sources": [dict(r) for r in db.execute(text(
            "SELECT id, url, source_type, title, is_primary, last_checked_at FROM official_sources "
            "WHERE opportunity_id = :id ORDER BY is_primary DESC, id"), p).mappings()],
        "verification_events": [dict(r) for r in db.execute(text("""
            SELECT e.id, e.action, e.note, e.field_name, e.old_value, e.new_value, u.full_name AS admin_name,
                   s.url AS source_url, e.created_at
            FROM verification_events e JOIN users u ON u.id = e.admin_user_id
            LEFT JOIN official_sources s ON s.id = e.source_id
            WHERE e.opportunity_id = :id ORDER BY e.created_at DESC, e.id DESC LIMIT 50
        """), p).mappings()],
    }


def category_id(db: Session, slug: str) -> int | None:
    return db.execute(text("SELECT id FROM opportunity_categories WHERE slug = :s"), {"s": slug}).scalar()


def exists(db: Session, table: str, column: str, values: list[Any]) -> set[Any]:
    if not values:
        return set()
    return set(db.execute(text(f"SELECT {column} FROM {table} WHERE {column} = ANY(:v)"), {"v": values}).scalars())


def slug_taken(db: Session, slug: str) -> bool:
    return db.execute(text("SELECT EXISTS (SELECT 1 FROM opportunities WHERE slug = :s)"), {"s": slug}).scalar_one()


def insert(db: Session, values: dict[str, Any], slug: str, created_by: int) -> int:
    cols = ", ".join(SCALAR_FIELDS)
    params = ", ".join(f":{c}" for c in SCALAR_FIELDS)
    return db.execute(text(f"""
        INSERT INTO opportunities ({cols}, slug, created_by, status, verification_status)
        VALUES ({params}, :slug, :by, 'draft', 'unverified') RETURNING id
    """), {**values, "slug": slug, "by": created_by}).scalar_one()


def update_versioned(db: Session, opportunity_id: int, expected_version: int, values: dict[str, Any],
                     clear_embedding: bool, demote_verification: bool) -> int | None:
    """Optimistic concurrency: matches 0 rows if someone saved first. Returns the new version or None."""
    sets = ", ".join(f"{c} = :{c}" for c in SCALAR_FIELDS)
    return db.execute(text(f"""
        UPDATE opportunities SET {sets},
            version = version + 1,
            embedding = CASE WHEN :clear THEN NULL ELSE embedding END,
            embedding_model = CASE WHEN :clear THEN NULL ELSE embedding_model END,
            verification_status = CASE WHEN :demote THEN 'needs_review' ELSE verification_status END
        WHERE id = :id AND version = :v
        RETURNING version
    """), {**values, "id": opportunity_id, "v": expected_version, "clear": clear_embedding,
           "demote": demote_verification}).scalar()


def set_status(db: Session, opportunity_id: int, expected_version: int, to_status: str) -> int | None:
    return db.execute(text("""
        UPDATE opportunities SET status = :to, version = version + 1,
               published_at = CASE WHEN :to = 'published' THEN coalesce(published_at, now()) ELSE published_at END
        WHERE id = :id AND version = :v RETURNING version
    """), {"to": to_status, "id": opportunity_id, "v": expected_version}).scalar()


def set_verification(db: Session, opportunity_id: int, expected_version: int, new_status: str) -> int | None:
    return db.execute(text("""
        UPDATE opportunities SET verification_status = :s, version = version + 1,
               last_verified_at = CASE WHEN :s = 'verified' THEN now() ELSE last_verified_at END
        WHERE id = :id AND version = :v RETURNING version
    """), {"s": new_status, "id": opportunity_id, "v": expected_version}).scalar()


def add_verification_event(db: Session, opportunity_id: int, admin_id: int, action: str, note: str | None,
                           source_id: int | None = None, field_name: str | None = None,
                           old_value: str | None = None, new_value: str | None = None) -> None:
    db.execute(text("""
        INSERT INTO verification_events (opportunity_id, admin_user_id, action, note, source_id, field_name,
                                         old_value, new_value)
        VALUES (:o, :a, :action, :note, :src, :f, :old, :new)
    """), {"o": opportunity_id, "a": admin_id, "action": action, "note": note, "src": source_id, "f": field_name,
           "old": old_value, "new": new_value})


def replace_children(db: Session, opportunity_id: int, degree_levels: list[str], field_ids: list[int],
                     rules: list[dict[str, Any]]) -> None:
    p = {"id": opportunity_id}
    db.execute(text("DELETE FROM opportunity_degree_levels WHERE opportunity_id = :id"), p)
    if degree_levels:
        db.execute(text("INSERT INTO opportunity_degree_levels (opportunity_id, degree_level_code) VALUES (:id, :c)"),
                   [{"id": opportunity_id, "c": c} for c in degree_levels])
    db.execute(text("DELETE FROM opportunity_fields WHERE opportunity_id = :id"), p)
    if field_ids:
        db.execute(text("INSERT INTO opportunity_fields (opportunity_id, field_id) VALUES (:id, :f)"),
                   [{"id": opportunity_id, "f": f} for f in field_ids])
    db.execute(text("DELETE FROM opportunity_eligibility_rules WHERE opportunity_id = :id"), p)  # cascades countries
    for rule in rules:
        rule_id = db.execute(text("""
            INSERT INTO opportunity_eligibility_rules (opportunity_id, rule_type, operator, value_numeric,
                value_scale, value_text, is_mandatory, description)
            VALUES (:id, :rule_type, :operator, :value_numeric, :value_scale, :value_text, :is_mandatory, :description)
            RETURNING id
        """), {"id": opportunity_id, **{k: v for k, v in rule.items() if k != "countries"}}).scalar_one()
        if rule["countries"]:
            db.execute(text("INSERT INTO eligibility_rule_countries (rule_id, country_code) VALUES (:r, :c)"),
                       [{"r": rule_id, "c": c} for c in rule["countries"]])


def last_editor(db: Session, opportunity_id: int) -> dict[str, Any] | None:
    row = db.execute(text("""
        SELECT u.full_name, a.created_at FROM audit_logs a LEFT JOIN users u ON u.id = a.actor_user_id
        WHERE a.entity_type = 'opportunity' AND a.entity_id = :id ORDER BY a.created_at DESC, a.id DESC LIMIT 1
    """), {"id": opportunity_id}).mappings().first()
    return dict(row) if row else None


def reference(db: Session) -> dict[str, list[dict[str, str]]]:
    def rows(sql: str) -> list[dict[str, str]]:
        return [dict(r) for r in db.execute(text(sql)).mappings()]

    return {
        "organizations": rows("SELECT CAST(id AS text) AS value, name AS label FROM organizations ORDER BY name"),
        "categories": rows("""SELECT c.slug AS value,
                                     CASE WHEN p.id IS NULL THEN c.name ELSE p.name || ' › ' || c.name END AS label
                              FROM opportunity_categories c LEFT JOIN opportunity_categories p ON p.id = c.parent_id
                              ORDER BY label"""),
        "degree_levels": rows("SELECT code AS value, name AS label FROM degree_levels ORDER BY rank"),
        "fields": rows("SELECT slug AS value, name AS label FROM academic_fields ORDER BY name"),
        "countries": rows("SELECT code AS value, name AS label FROM countries ORDER BY name"),
    }
