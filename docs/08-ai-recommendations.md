# 08 · AI Recommendations (embeddings + pgvector + eligibility)

## What the student sees

* **For you** (`/recommendations`): up to 20 open listings. Each one shows *why* it was chosen and a table with
  the exact arithmetic behind its score.
* **Dashboard**: the top three picks.
* **Opportunity page**: "Similar opportunities", the four open listings closest in meaning.

## The model (free, local, no API key)

| | |
|---|---|
| Model | `sentence-transformers/all-MiniLM-L6-v2` |
| Runtime | `fastembed` 0.10.0 (ONNX Runtime on the CPU, no PyTorch, no GPU) |
| Size | about 90 MB, downloaded once into `models_cache/` (ignored by Git) |
| Output | 384 numbers per text, unit length, so cosine similarity = dot product |
| Where vectors live | `opportunities.embedding vector(384)` (HNSW index, `vector_cosine_ops`) and `student_profiles.interests_embedding` |

Every stored vector records the model that made it (`opportunities.embedding_model`). Vectors from different
models are never compared: the SQL filters on `embedding_model = :model`.

**Fallback.** `EMBEDDING_PROVIDER=hashing` in `.env` switches to a word-hashing provider that needs no download.
It only matches shared *words*, not meaning, and it is labelled that way in the UI. The tests use it so they
run on any machine. If the real model cannot load, the API answers **503** with a clear message instead of crashing.

```powershell
python -m app.ai embed            # embed listings without a current vector, and student interests
python -m app.ai embed --rebuild  # re-embed everything (e.g. after changing the model)
```
Listings that are missing a vector are also embedded automatically on the next recommendation request.

## The algorithm (`backend/app/services/recommendation_service.py`)

1. **Retrieve** candidates with one SQL statement, a `UNION` of three sources (50 each):
   * **semantic**: `ORDER BY embedding <=> :profile_vector` (pgvector cosine distance, HNSW index)
   * **keyword**: full-text match of the interests (`search_vector @@ query`, GIN index). The words are joined with
     OR, so one shared word is enough.
   * **preference**: listings in a preferred country or category (including child categories)
   Expired listings are removed (`NOT is_expired` from the view `v_opportunities_public`).
2. **Filter** with the eligibility engine from Phase 8 Step 1:
   * `not_eligible` → hidden, **however similar it is**. Similarity is never treated as eligibility.
     The page says how many were hidden.
   * `possibly_eligible` (some rule unknown) → kept, score × 0.85.
3. **Score** with fixed, published weights:

| Signal | Value 0..1 | Weight |
|---|---|---|
| Meaning match | `1 - cosine distance` | 50% |
| Shared words | `ts_rank_cd(..., 32)` (normalised rank) | 20% |
| Preferred type | 1 or 0 | 15% |
| Preferred country | 1 or 0 | 10% |
| Preferred funding | 1 or 0 (fully funded also satisfies "partially funded") | 5% |

The response includes every part, the weights and the reasons, so any score can be checked by hand.

**Similar opportunities** is pure vector search: `ORDER BY o.embedding <=> src.embedding`, excluding the listing
itself and expired listings.

## Evidence

* Tests: `tests/test_recommendations_api.py` (8) and `tests/test_embeddings.py` (3). They check that
  not-eligible listings are hidden, that every item has reasons, that each score equals the weighted sum of its
  parts, that a profile without interests gets no semantic score, that missing vectors are created, and that
  "similar" excludes the listing itself and expired listings. `test_real_model_ranks_by_meaning` is skipped
  until the model has been downloaded.
* Claude's sandbox (2026-12-17): the model loaded in 2.3 s. Embedding 12 listings and 3 profiles took 0.20 s.
  Similarity "machine learning scholarship Germany" vs "deep learning master's funding" = 0.50, and vs a cooking
  text = 0.24. A recommendation request took 15–40 ms. Windows test PC (Windows, 2026-12-17): the first `python -m app.ai embed` downloaded 91.1 MB and loaded the model in 57.3 s (including the download). It embedded 12 of 12 listings in 0.55 s, and `pytest` reported 94 passed.

## Common questions

* *Why not just use similarity?* A very similar listing can still be impossible (wrong nationality).
  Hard rules are checked first; similarity only orders what is left.
* *Why store the model name?* Two models produce vectors in different "spaces". Comparing them gives meaningless
  numbers.
* *Why HNSW?* It is an approximate nearest-neighbour index: very fast reads at the cost of slightly
  approximate results and a slower build. With 12 listings a sequential scan is just as fast; the index matters
  at thousands of rows.
* *Why a local model?* It is free, works offline after the first download, and no student data leaves the PC.
