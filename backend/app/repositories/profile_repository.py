"""Reads and writes the student profile (student_profiles + user_preferences + preference junction tables)."""
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.eligibility import DegreeLevel, Rule, StudentFacts


def get_profile(db: Session, user_id: int) -> dict[str, Any] | None:
    row = db.execute(text("""
        SELECT u.full_name, u.email,
               sp.degree_level_code, af.slug AS academic_field_slug, sp.institution_name, sp.cgpa,
               to_char(sp.cgpa_scale, 'FM90.00') AS cgpa_scale, sp.graduation_year, sp.nationality_code,
               sp.residence_country_code, sp.interests_text,
               coalesce(pref.funding_preference, 'any') AS funding_preference,
               coalesce((SELECT array_agg(country_code ORDER BY country_code)
                         FROM student_preferred_countries WHERE user_id = u.id), '{}') AS preferred_countries,
               coalesce((SELECT array_agg(c.slug ORDER BY c.slug) FROM student_preferred_categories pc
                         JOIN opportunity_categories c ON c.id = pc.category_id WHERE pc.user_id = u.id), '{}')
                   AS preferred_categories
        FROM users u
        LEFT JOIN student_profiles sp ON sp.user_id = u.id
        LEFT JOIN academic_fields af ON af.id = sp.academic_field_id
        LEFT JOIN user_preferences pref ON pref.user_id = u.id
        WHERE u.id = :u
    """), {"u": user_id}).mappings().first()
    return dict(row) if row else None


def resolve_field_id(db: Session, slug: str) -> int | None:
    return db.execute(text("SELECT id FROM academic_fields WHERE slug = :s"), {"s": slug}).scalar_one_or_none()


def degree_exists(db: Session, code: str) -> bool:
    return db.execute(text("SELECT EXISTS (SELECT 1 FROM degree_levels WHERE code = :c)"), {"c": code}).scalar_one()


def existing_countries(db: Session, codes: list[str]) -> set[str]:
    if not codes:
        return set()
    return set(db.execute(text("SELECT code FROM countries WHERE code = ANY(:c)"), {"c": codes}).scalars())


def category_ids(db: Session, slugs: list[str]) -> dict[str, int]:
    if not slugs:
        return {}
    rows = db.execute(text("SELECT slug, id FROM opportunity_categories WHERE slug = ANY(:s)"), {"s": slugs})
    return {slug: cid for slug, cid in rows}


def save_profile(db: Session, user_id: int, data: dict[str, Any], field_id: int | None, cat_ids: list[int]) -> None:
    db.execute(text("""
        INSERT INTO student_profiles (user_id, degree_level_code, academic_field_id, institution_name, cgpa,
                                      cgpa_scale, graduation_year, nationality_code, residence_country_code,
                                      interests_text)
        VALUES (:u, :degree, :field, :inst, :cgpa, :scale, :grad, :nat, :res, :interests)
        ON CONFLICT (user_id) DO UPDATE SET
            degree_level_code = EXCLUDED.degree_level_code, academic_field_id = EXCLUDED.academic_field_id,
            institution_name = EXCLUDED.institution_name, cgpa = EXCLUDED.cgpa, cgpa_scale = EXCLUDED.cgpa_scale,
            graduation_year = EXCLUDED.graduation_year, nationality_code = EXCLUDED.nationality_code,
            residence_country_code = EXCLUDED.residence_country_code,
            -- the interests embedding is now stale: clear it so it gets recomputed (Phase 8 Step 2)
            interests_embedding = CASE WHEN student_profiles.interests_text IS DISTINCT FROM EXCLUDED.interests_text
                                       THEN NULL ELSE student_profiles.interests_embedding END,
            interests_text = EXCLUDED.interests_text
    """), {
        "u": user_id, "degree": data["degree_level_code"], "field": field_id, "inst": data["institution_name"],
        "cgpa": data["cgpa"], "scale": Decimal(data["cgpa_scale"]), "grad": data["graduation_year"],
        "nat": data["nationality_code"], "res": data["residence_country_code"], "interests": data["interests_text"],
    })
    db.execute(text("""
        INSERT INTO user_preferences (user_id, funding_preference) VALUES (:u, :f)
        ON CONFLICT (user_id) DO UPDATE SET funding_preference = EXCLUDED.funding_preference
    """), {"u": user_id, "f": data["funding_preference"]})
    # Junction tables: replace the whole set (delete + insert, same transaction)
    db.execute(text("DELETE FROM student_preferred_countries WHERE user_id = :u"), {"u": user_id})
    for code in data["preferred_countries"]:
        db.execute(text("INSERT INTO student_preferred_countries (user_id, country_code) VALUES (:u, :c)"),
                   {"u": user_id, "c": code})
    db.execute(text("DELETE FROM student_preferred_categories WHERE user_id = :u"), {"u": user_id})
    for cid in cat_ids:
        db.execute(text("INSERT INTO student_preferred_categories (user_id, category_id) VALUES (:u, :c)"),
                   {"u": user_id, "c": cid})


def options(db: Session) -> dict[str, list[dict[str, str]]]:
    def rows(sql: str) -> list[dict[str, str]]:
        return [dict(r) for r in db.execute(text(sql)).mappings()]

    return {
        "degree_levels": rows("SELECT code AS value, name AS label FROM degree_levels ORDER BY rank"),
        "fields": rows("SELECT slug AS value, name AS label FROM academic_fields ORDER BY name"),
        "countries": rows("SELECT code AS value, name AS label FROM countries ORDER BY name"),
        "categories": rows("SELECT slug AS value, name AS label FROM opportunity_categories "
                           "WHERE parent_id IS NULL ORDER BY name"),
    }


# ---------- inputs for the eligibility engine ----------

def student_facts(db: Session, user_id: int) -> StudentFacts:
    row = db.execute(text("""
        SELECT sp.degree_level_code, dl.name AS degree_level_name, dl.rank AS degree_rank,
               af.slug AS field_slug, af.name AS field_name, sp.cgpa, sp.cgpa_scale,
               sp.nationality_code, nat.name AS nationality_name,
               sp.residence_country_code AS residence_code, res.name AS residence_name
        FROM student_profiles sp
        LEFT JOIN degree_levels dl ON dl.code = sp.degree_level_code
        LEFT JOIN academic_fields af ON af.id = sp.academic_field_id
        LEFT JOIN countries nat ON nat.code = sp.nationality_code
        LEFT JOIN countries res ON res.code = sp.residence_country_code
        WHERE sp.user_id = :u
    """), {"u": user_id}).mappings().first()
    return StudentFacts(**dict(row)) if row else StudentFacts()


def opportunity_requirements(db: Session, opportunity_id: int) -> dict[str, Any]:
    rules = [
        Rule(
            rule_type=r["rule_type"], operator=r["operator"], description=r["description"],
            is_mandatory=r["is_mandatory"], value_numeric=r["value_numeric"], value_scale=r["value_scale"],
            value_text=r["value_text"], country_codes=tuple(r["codes"]), country_names=tuple(r["names"]),
            source_url=r["source_url"],
        )
        for r in db.execute(text("""
            SELECT r.rule_type, r.operator, r.description, r.is_mandatory, r.value_numeric, r.value_scale,
                   r.value_text, src.url AS source_url,
                   coalesce(array_agg(c.code ORDER BY c.name) FILTER (WHERE c.code IS NOT NULL), '{}') AS codes,
                   coalesce(array_agg(c.name ORDER BY c.name) FILTER (WHERE c.code IS NOT NULL), '{}') AS names
            FROM opportunity_eligibility_rules r
            LEFT JOIN eligibility_rule_countries rc ON rc.rule_id = r.id
            LEFT JOIN countries c ON c.code = rc.country_code
            LEFT JOIN official_sources src ON src.id = r.source_id
            WHERE r.opportunity_id = :o
            GROUP BY r.id, src.url
            ORDER BY r.is_mandatory DESC, r.id
        """), {"o": opportunity_id}).mappings()
    ]
    levels = [DegreeLevel(**dict(r)) for r in db.execute(text("""
        SELECT dl.code, dl.name, dl.rank FROM opportunity_degree_levels d
        JOIN degree_levels dl ON dl.code = d.degree_level_code
        WHERE d.opportunity_id = :o ORDER BY dl.rank
    """), {"o": opportunity_id}).mappings()]
    fields = db.execute(text("""
        SELECT af.slug, af.name FROM opportunity_fields f JOIN academic_fields af ON af.id = f.field_id
        WHERE f.opportunity_id = :o ORDER BY af.name
    """), {"o": opportunity_id}).all()
    return {"rules": rules, "degree_levels": levels,
            "field_slugs": [f[0] for f in fields], "field_names": [f[1] for f in fields]}
