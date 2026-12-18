"""Compute and store embeddings for opportunities and student profiles."""
import time
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ai.embeddings import EmbeddingProvider, opportunity_text, profile_text, to_pgvector

_OPPORTUNITY_ROWS = text("""
    SELECT o.id, o.title, o.summary, o.description, c.name AS category_name,
           coalesce((SELECT array_agg(af.name ORDER BY af.name) FROM opportunity_fields f
                     JOIN academic_fields af ON af.id = f.field_id WHERE f.opportunity_id = o.id), '{}') AS fields,
           coalesce((SELECT array_agg(dl.name ORDER BY dl.rank) FROM opportunity_degree_levels d
                     JOIN degree_levels dl ON dl.code = d.degree_level_code WHERE d.opportunity_id = o.id), '{}')
               AS degree_levels
    FROM opportunities o JOIN opportunity_categories c ON c.id = o.category_id
    WHERE (:rebuild OR o.embedding IS NULL OR o.embedding_model IS DISTINCT FROM :model)
      AND (CAST(:only_id AS bigint) IS NULL OR o.id = :only_id)
    ORDER BY o.id
""")


def embed_opportunities(db: Session, provider: EmbeddingProvider, rebuild: bool = False,
                        only_id: int | None = None, batch_size: int = 32) -> int:
    """Embed every opportunity that has no vector yet, or whose vector came from another model."""
    rows = [dict(r) for r in db.execute(_OPPORTUNITY_ROWS,
                                        {"rebuild": rebuild, "model": provider.name, "only_id": only_id}).mappings()]
    for start in range(0, len(rows), batch_size):
        batch = rows[start:start + batch_size]
        vectors = provider.embed([opportunity_text(r) for r in batch])
        for row, vector in zip(batch, vectors, strict=True):
            db.execute(text("UPDATE opportunities SET embedding = CAST(:v AS vector), embedding_model = :m "
                            "WHERE id = :id"), {"v": to_pgvector(vector), "m": provider.name, "id": row["id"]})
    return len(rows)


def _profile_row(db: Session, user_id: int) -> dict[str, Any] | None:
    row = db.execute(text("""
        SELECT sp.interests_text, af.name AS field_name, dl.name AS degree_level_name
        FROM student_profiles sp
        LEFT JOIN academic_fields af ON af.id = sp.academic_field_id
        LEFT JOIN degree_levels dl ON dl.code = sp.degree_level_code
        WHERE sp.user_id = :u
    """), {"u": user_id}).mappings().first()
    return dict(row) if row else None


def profile_vector(db: Session, provider: EmbeddingProvider, user_id: int) -> str | None:
    """The student's interest vector in pgvector text form, or None when the profile has no interests.

    It is always computed with the CURRENT provider (a few milliseconds) and cached in
    student_profiles.interests_embedding so it can be inspected and reused.
    """
    row = _profile_row(db, user_id)
    content = profile_text(row) if row else None
    if content is None:
        return None
    vector = to_pgvector(provider.embed([content])[0])
    db.execute(text("UPDATE student_profiles SET interests_embedding = CAST(:v AS vector) WHERE user_id = :u"),
               {"v": vector, "u": user_id})
    return vector


def embed_all_profiles(db: Session, provider: EmbeddingProvider) -> int:
    ids = list(db.execute(text("SELECT user_id FROM student_profiles WHERE interests_text IS NOT NULL")).scalars())
    return sum(1 for uid in ids if profile_vector(db, provider, uid) is not None)


def run_cli(rebuild: bool) -> None:
    from app.ai.embeddings import get_provider
    from app.db.session import SessionLocal

    started = time.perf_counter()
    print("Loading the embedding model (the first run downloads ~90 MB into models_cache/) ...")
    provider = get_provider()
    print(f"Model: {provider.name}  ({provider.dim} dimensions), loaded in {time.perf_counter() - started:.1f} s")
    with SessionLocal() as db:
        t0 = time.perf_counter()
        n_opp = embed_opportunities(db, provider, rebuild=rebuild)
        n_prof = embed_all_profiles(db, provider)
        db.commit()
        print(f"Embedded {n_opp} opportunit{'y' if n_opp == 1 else 'ies'} and {n_prof} student profile"
              f"{'' if n_prof == 1 else 's'} in {time.perf_counter() - t0:.2f} s")
        total, done = db.execute(text(
            "SELECT count(*), count(*) FILTER (WHERE embedding_model = :m) FROM opportunities"),
            {"m": provider.name}).one()
        print(f"Opportunities with a current vector: {done} of {total}")
