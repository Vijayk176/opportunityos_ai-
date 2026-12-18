# 09 · Document Assistant (Retrieval-Augmented Generation)

## What the student sees

On an opportunity page that has approved official PDFs, the panel **Ask the official documents** lists the PDFs
and accepts a question. The answer:

* quotes sentences **word for word** from the PDF, each followed by a citation such as `[1, p.2]` that opens the
  PDF at that page;
* lists the passages it searched, with how each was found (meaning rank, similarity, keyword rank);
* says **"I could not find this in the official documents"** when no passage is relevant enough. It never guesses.

Logged-out visitors see the documents and a "Log in to ask" button. Listings without approved PDFs show no panel.

## Pipeline

```
PDF upload (admin) ──► PyMuPDF text per page ──► remove repeated headers/footers ──► chunks (never cross pages)
                                                                                        │ embed (local model)
                                                                                        ▼
         knowledge_documents + document_chunks + audit_logs   ◄── ONE transaction (all or nothing)

Question ──► embed ──► semantic top 20 (pgvector <=>, HNSW) ┐
         └──────────► keyword top 20 (tsvector @@, GIN)     ┴─► Reciprocal Rank Fusion ─► top 5 chunks
                                                                              │
                     best sentences (similarity ≥ 0.40) ◄─────────────────────┘
                     └─► cited answer, or "not found"
```

| Step | File |
|---|---|
| Extraction and chunking | `backend/app/rag/pdf.py` |
| Transactional ingestion, duplicates | `backend/app/rag/ingest.py` |
| Hybrid retrieval (SQL) | `backend/app/rag/retrieve.py` |
| Answer, grounding gate, optional LLM | `backend/app/rag/answer.py`, `backend/app/rag/llm.py` |
| API | `backend/app/api/assistant.py` |
| Sample PDFs (fictional) | `backend/app/rag/sample_docs.py` |
| UI | `frontend/src/components/assistant/document-assistant.tsx` |

### Chunking
* Text is read per page, so every chunk has exactly one page number for its citation.
* Text that appears on every page (running header, banner) and "Page 2 of 5" labels is removed.
* Sentences are packed into chunks of about 700 characters. The last sentence is repeated at the start of the
  next chunk (overlap), so a fact cut at a chunk border is still found. Section headings stay with their text.

### Database points
* **Atomic ingestion.** The document row (`processing_status = 'ready'`), every chunk and the audit row are written in
  one transaction. A crash in the middle rolls everything back and deletes the stored file
  (`tests/test_rag.py::test_failed_ingestion_leaves_no_rows_and_no_file`). The slow work (reading the PDF and computing
  embeddings) happens **before** the transaction starts, so no locks are held meanwhile.
* **Duplicates are prevented by the database.** `knowledge_documents.sha256` is `UNIQUE`. If two admins upload the same
  file at the same moment, both pass the first check, but only one `INSERT` succeeds. The other gets SQLSTATE 23505,
  which the API reports as **409 Conflict**.
* **Only approved, ready documents are searched or served.** The filter
  `review_status = 'approved' AND processing_status = 'ready'` is part of the retrieval SQL and of the file download.
* **Two indexes, one query.** The semantic half uses the HNSW index on `document_chunks.embedding`. The keyword half uses
  the GIN index on the generated column `content_tsv`. A `FULL OUTER JOIN` fuses both lists.
* **Migration 0002** adds `document_chunks.embedding_model`. Adding a nullable column without a default changes only
  the catalog, so it is instant even on a big table. Vectors from different models are never compared.

### Reciprocal Rank Fusion
Each list gives a chunk `1 / (60 + rank)` points, and the points are added. Cosine similarity and `ts_rank` use
different scales, so their raw scores cannot be added. Ranks can. A chunk found by both methods rises to the top.

### Grounding gate (no hallucination)
The best sentence must have cosine similarity ≥ **0.40** with the question. This threshold was chosen by measuring
the sample documents in Claude's sandbox (2026-12-17). Thirteen test questions were used:

| Question type | Best-sentence similarity |
|---|---|
| Answerable (stipend, IELTS, documents, age limit, results, insurance, CGPA, interview) | 0.50 – 0.77 |
| Unanswerable (pet dog, Berlin weather, football, cooking) | 0.11 – 0.29 |

**Known limitation:** very short, vague questions such as "Who can apply?" score about 0.36 and get "not found".
A specific question ("What is the minimum CGPA?") works. The eligibility panel on the same page answers
"am I eligible?" rule by rule.

## Optional LLM (free, local)
`LLM_PROVIDER=none` is the default: answers are extractive, so they are free, offline, instant and cannot invent
anything. With `LLM_PROVIDER=ollama`, a local model served by [Ollama](https://ollama.com) rewrites the answer from
the same sources. Every LLM answer is checked:

* No `[n]` citation, or a citation number that does not exist → the answer is discarded and the quoted sentences are
  shown, with a note.
* `NOT_FOUND` → "not found".
* Ollama is not running → the quoted sentences are shown, with a note.

> The LLM path is covered by tests with a fake LLM. It has **not** been run against a real Ollama model yet.
> The core project does not need it.

## Commands (backend folder)
```powershell
alembic upgrade head
python -m app.rag samples
python -m app.rag ask "How much is the monthly stipend?" --slug sample-masters-scholarship-ai-germany
```

## API
| Method | Path | Who |
|---|---|---|
| GET | `/api/opportunities/{slug}/documents` | public |
| GET | `/api/documents/{id}/file` (open at a page with `#page=N`) | public, approved documents only |
| POST | `/api/opportunities/{slug}/ask` `{question}` | logged in (the question text is not stored) |
| POST | `/api/admin/documents` (multipart: `file`, optional `opportunity_id`) | admin; PDF only, max 10 MB, 409 on duplicate |

## Evidence
* `tests/test_rag.py`: 16 tests. They cover extraction, header removal, broken and empty PDFs, chunks that never cross
  pages, overlap, upload with all rows together, rollback on a mid-transaction crash, validation (403, 422, 409),
  page-correct citations, "not found", unapproved documents hidden, file download, and the LLM fallbacks.
* Claude's sandbox (2026-12-17): 109 passed, plus the known PG16-only health failure. Each answer took 0.07–0.10 s
  with the real model. Windows test PC (Windows, PostgreSQL 17, 2026-12-17): `pytest` reported 110 passed. Running `python -m app.rag samples` a second time printed "exists" three times (idempotent). The IELTS question returned the page-2 quote with similarity 0.63; it ranked 1st in both semantic and keyword search, and the answer took 0.14 s.

## Common questions
* *What is RAG?* Retrieve relevant text from your own documents first, then answer only from it. The answer can be
  checked, because it cites its source.
* *Why page-level chunks?* Every citation needs one exact page.
* *Why both vector and keyword search?* Meaning search finds "stipend" for "how much money do I get". Keyword search
  finds exact terms such as "IELTS" or "TOEFL" that a small model may blur.
* *Why is the default not an LLM?* An LLM costs memory and time and can invent text. Quoting is free, fast and
  checkable. The LLM is an optional extra behind the same interface.
* *How do you stop hallucination?* With a grounding gate, citations that are verified, and a "not found" answer.
