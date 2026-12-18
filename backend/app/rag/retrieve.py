"""Hybrid retrieval: pgvector (meaning) + full-text search (exact words), merged with Reciprocal Rank Fusion.

Only chunks of documents that are   review_status = 'approved'   AND   processing_status = 'ready'
are ever searched, so an unreviewed upload can never appear in an answer.

Reciprocal Rank Fusion (RRF): each list votes 1 / (60 + rank) for its chunks; the votes are added.
It needs no tuning between the two very different score scales (cosine similarity vs ts_rank), and a chunk
found by BOTH methods rises to the top.
"""
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ai.embeddings import EmbeddingProvider, to_pgvector

RRF_K = 60
CANDIDATES = 20


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: int
    document_id: int
    document_name: str
    page_number: int
    content: str
    similarity: float | None   # cosine similarity 0..1 (None if found only by keywords)
    keyword_rank: int | None   # 1 = best keyword match
    semantic_rank: int | None
    rrf_score: float


_SQL = text("""
    WITH docs AS (
        SELECT d.id, d.original_filename FROM knowledge_documents d
        WHERE d.review_status = 'approved' AND d.processing_status = 'ready'
          AND (CAST(:opp AS bigint) IS NULL OR d.opportunity_id = :opp)
    ),
    q AS (  -- OR-query: a chunk sharing ANY meaningful word with the question can match
        SELECT CAST(replace(CAST(plainto_tsquery('english', :question) AS text), '&', '|') AS tsquery) AS query
    ),
    semantic AS (
        SELECT c.id, row_number() OVER (ORDER BY c.embedding <=> CAST(:vec AS vector)) AS rank,
               1 - (c.embedding <=> CAST(:vec AS vector)) AS similarity
        FROM document_chunks c JOIN docs ON docs.id = c.document_id
        WHERE c.embedding_model = :model
        ORDER BY c.embedding <=> CAST(:vec AS vector) LIMIT :k
    ),
    keyword AS (
        SELECT c.id, row_number() OVER (ORDER BY ts_rank_cd(c.content_tsv, q.query) DESC, c.id) AS rank
        FROM document_chunks c JOIN docs ON docs.id = c.document_id CROSS JOIN q
        WHERE c.content_tsv @@ q.query
        ORDER BY ts_rank_cd(c.content_tsv, q.query) DESC, c.id LIMIT :k
    ),
    fused AS (
        SELECT coalesce(s.id, k.id) AS id, s.similarity, s.rank AS semantic_rank, k.rank AS keyword_rank,
               coalesce(1.0 / (:rrf_k + s.rank), 0) + coalesce(1.0 / (:rrf_k + k.rank), 0) AS rrf_score
        FROM semantic s FULL OUTER JOIN keyword k ON k.id = s.id
    )
    SELECT c.id AS chunk_id, c.document_id, docs.original_filename AS document_name, c.page_number, c.content,
           f.similarity, f.keyword_rank, f.semantic_rank, f.rrf_score
    FROM fused f JOIN document_chunks c ON c.id = f.id JOIN docs ON docs.id = c.document_id
    ORDER BY f.rrf_score DESC, c.id
    LIMIT :top
""")


def retrieve(db: Session, provider: EmbeddingProvider, question: str, opportunity_id: int | None,
             top: int = 5) -> list[RetrievedChunk]:
    vec = to_pgvector(provider.embed([question])[0])
    rows = db.execute(_SQL, {"opp": opportunity_id, "question": question, "vec": vec, "model": provider.name,
                             "k": CANDIDATES, "rrf_k": RRF_K, "top": top}).mappings()
    return [RetrievedChunk(**{**r, "similarity": None if r["similarity"] is None else float(r["similarity"]),
                              "rrf_score": float(r["rrf_score"])}) for r in rows]
