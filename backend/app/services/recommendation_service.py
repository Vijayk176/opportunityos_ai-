"""Hybrid, explainable recommendations.

Step 1  RETRIEVE candidates from three sources (UNION):
          a) semantic  - nearest opportunities to the student's interest vector (pgvector <=>, HNSW index)
          b) keyword   - full-text match of the interests against search_vector (GIN index)
          c) preference- listings in the student's preferred countries or categories
Step 2  FILTER with the eligibility engine: not_eligible listings are removed (hard rules always win
        over similarity); possibly_eligible ones stay but are ranked lower.
Step 3  SCORE with fixed, visible weights and keep the reasons, so every recommendation can be explained.
"""
from dataclasses import dataclass
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ai.embed_service import embed_opportunities, profile_vector
from app.ai.embeddings import EmbeddingProvider
from app.repositories import profile_repository
from app.services.eligibility import evaluate

WEIGHTS = {"semantic": 0.50, "keyword": 0.20, "category": 0.15, "country": 0.10, "funding": 0.05}
POSSIBLY_ELIGIBLE_FACTOR = 0.85
CANDIDATES_PER_SOURCE = 50
FUNDING_LABEL = {"fully_funded": "Fully funded", "partially_funded": "Partially funded"}


class OpportunityNotFoundError(Exception):
    pass


def _ensure_vectors(db: Session, provider: EmbeddingProvider) -> None:
    """Embed listings that have no vector from the current model yet (e.g. just created by an admin).

    When everything is already embedded this is one cheap query. Running 'python -m app.ai embed'
    beforehand does the same work in bulk.
    """
    if embed_opportunities(db, provider):
        db.commit()


@dataclass(frozen=True)
class Preferences:
    countries: tuple[str, ...]
    categories: tuple[str, ...]
    funding: str
    interests: str | None


def _preferences(db: Session, user_id: int) -> Preferences:
    p = profile_repository.get_profile(db, user_id) or {}
    return Preferences(tuple(p.get("preferred_countries") or ()), tuple(p.get("preferred_categories") or ()),
                       p.get("funding_preference") or "any", p.get("interests_text"))


def _candidate_sql(has_vector: bool, has_interests: bool) -> str:
    sources = []
    if has_vector:
        sources.append("""(SELECT o.id FROM opportunities o
            WHERE o.status = 'published' AND o.embedding_model = :model
            ORDER BY o.embedding <=> CAST(:vec AS vector) LIMIT :k)""")
    if has_interests:
        sources.append("""(SELECT o.id FROM opportunities o, q
            WHERE o.status = 'published' AND o.search_vector @@ q.query
            ORDER BY ts_rank_cd(o.search_vector, q.query) DESC LIMIT :k)""")
    sources.append("""(SELECT v.id FROM v_opportunities_public v
            JOIN opportunity_categories c ON c.id = v.category_id
            LEFT JOIN opportunity_categories p ON p.id = c.parent_id
            WHERE v.country_code = ANY(:countries) OR c.slug = ANY(:cats) OR p.slug = ANY(:cats)
            LIMIT :k)""")
    semantic = "1 - (o.embedding <=> CAST(:vec AS vector))" if has_vector else "NULL::float"
    keyword = "ts_rank_cd(o.search_vector, q.query, 32)" if has_interests else "0::float"  # 32: rank/(rank+1) -> 0..1
    return f"""
        WITH q AS (
            -- interests as an OR-query: any shared word counts (plainto_tsquery would require ALL words)
            SELECT CAST(replace(CAST(plainto_tsquery('english', coalesce(:interests, '')) AS text), '&', '|')
                        AS tsquery) AS query
        ),
        candidates AS ({" UNION ".join(sources)})
        SELECT v.id, v.slug, v.title, v.summary, v.category_name, v.category_slug, v.organization_name,
               v.country_code, ct.name AS country_name, v.location_text, v.is_remote, v.funding_type,
               v.deadline_at, v.deadline_timezone, v.is_rolling, v.is_expired, v.days_left,
               v.verification_status, v.is_sample_data,
               {semantic} AS semantic,
               {keyword} AS keyword,
               (v.category_slug = ANY(:cats) OR p.slug = ANY(:cats)) AS category_match,
               (v.country_code = ANY(:countries)) AS country_match
        FROM candidates cand
        JOIN v_opportunities_public v ON v.id = cand.id
        JOIN opportunities o ON o.id = v.id
        JOIN opportunity_categories c ON c.id = v.category_id
        LEFT JOIN opportunity_categories p ON p.id = c.parent_id
        LEFT JOIN countries ct ON ct.code = v.country_code
        CROSS JOIN q
        WHERE NOT v.is_expired
    """


def recommend(db: Session, provider: EmbeddingProvider, user_id: int, limit: int = 10) -> dict[str, Any]:
    prefs = _preferences(db, user_id)
    _ensure_vectors(db, provider)
    vec = profile_vector(db, provider, user_id)  # also caches it in student_profiles.interests_embedding
    db.commit()
    rows = [dict(r) for r in db.execute(text(_candidate_sql(vec is not None, bool(prefs.interests))), {
        "vec": vec, "model": provider.name, "k": CANDIDATES_PER_SOURCE, "interests": prefs.interests,
        "countries": list(prefs.countries), "cats": list(prefs.categories),
    }).mappings()]

    facts = profile_repository.student_facts(db, user_id)
    items, hidden = [], 0
    for row in rows:
        req = profile_repository.opportunity_requirements(db, row["id"])
        result = evaluate(facts, req["rules"], req["degree_levels"], req["field_slugs"], req["field_names"])
        if result.verdict == "not_eligible":
            hidden += 1  # hard rules always win over similarity
            continue
        parts = {
            "semantic": max(0.0, float(row["semantic"] or 0.0)),
            "keyword": float(row["keyword"] or 0.0),
            "category": 1.0 if row["category_match"] else 0.0,
            "country": 1.0 if row["country_match"] else 0.0,
            "funding": 1.0 if prefs.funding != "any" and (
                row["funding_type"] == prefs.funding
                or (prefs.funding == "partially_funded" and row["funding_type"] == "fully_funded")) else 0.0,
        }
        score = sum(WEIGHTS[k] * v for k, v in parts.items())
        if result.verdict == "possibly_eligible":
            score *= POSSIBLY_ELIGIBLE_FACTOR
        reasons = []
        if parts["semantic"] >= 0.35:
            reasons.append(f"Close to your interests (similarity {parts['semantic']:.2f})")
        if parts["keyword"] > 0:
            reasons.append("Mentions words from your interests")
        if parts["category"]:
            reasons.append(f"{row['category_name']} is a type you chose")
        if parts["country"]:
            reasons.append(f"In {row['country_name']}, one of your preferred countries")
        if parts["funding"]:
            reasons.append(f"{FUNDING_LABEL.get(row['funding_type'], row['funding_type'])}, as you prefer")
        if result.verdict == "eligible":
            reasons.append("You meet every recorded requirement")
        else:
            reasons.append(f"{result.counts['unknown']} requirement(s) could not be checked yet")
        items.append({
            **{k: row[k] for k in ("id", "slug", "title", "summary", "organization_name", "country_code",
                                   "country_name", "location_text", "is_remote", "funding_type", "deadline_at",
                                   "deadline_timezone", "is_rolling", "is_expired", "days_left",
                                   "verification_status", "is_sample_data")},
            "category": {"name": row["category_name"], "slug": row["category_slug"]},
            "score": round(score, 4),
            "score_parts": {k: round(v, 4) for k, v in parts.items()},
            "eligibility": result.verdict,
            "reasons": reasons,
        })
    items.sort(key=lambda i: (-i["score"], i["deadline_at"] is None, i["deadline_at"] or 0, i["id"]))
    return {
        "items": items[:limit],
        "hidden_not_eligible": hidden,
        "uses_semantic_model": vec is not None,
        "has_preferences": bool(prefs.interests or prefs.countries or prefs.categories or prefs.funding != "any"),
        "model": provider.name,
        "weights": WEIGHTS,
    }


def similar(db: Session, provider: EmbeddingProvider, slug: str, limit: int = 4) -> list[dict[str, Any]]:
    """Nearest open listings to this one by meaning (pure pgvector query)."""
    if not db.execute(text("SELECT EXISTS (SELECT 1 FROM v_opportunities_public WHERE slug = :s)"),
                      {"s": slug}).scalar_one():
        raise OpportunityNotFoundError(slug)
    _ensure_vectors(db, provider)
    rows = db.execute(text("""
        SELECT v.id, v.slug, v.title, v.category_name, v.organization_name, v.funding_type,
               v.deadline_at, v.is_rolling, v.is_expired, v.days_left, v.is_sample_data,
               round(CAST(1 - (o.embedding <=> src.embedding) AS numeric), 3) AS similarity
        FROM opportunities src
        JOIN opportunities o ON o.id <> src.id AND o.embedding_model = src.embedding_model
        JOIN v_opportunities_public v ON v.id = o.id
        WHERE src.slug = :slug AND src.embedding IS NOT NULL AND src.embedding_model = :model AND NOT v.is_expired
        ORDER BY o.embedding <=> src.embedding
        LIMIT :limit
    """), {"slug": slug, "model": provider.name, "limit": limit}).mappings()
    return [dict(r) for r in rows]
