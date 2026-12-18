"""Store a PDF and its chunks (with embeddings) in ONE transaction.

Order of work:
  1. validate + extract + chunk + embed   (slow; done BEFORE the transaction, so no locks are held meanwhile)
  2. write the file under a random name
  3. BEGIN
       INSERT knowledge_documents (processing_status = 'ready')
       INSERT every document_chunks row
       INSERT audit_logs
     COMMIT
  If anything in step 3 fails, ROLLBACK and delete the file: either the document is fully searchable,
  or it does not exist. A half-indexed document can never be seen.

Duplicates: knowledge_documents.sha256 is UNIQUE. Two admins uploading the same file at the same moment
both pass the first check, but the database lets only one INSERT succeed; the other gets an
IntegrityError (SQLSTATE 23505) and is reported as a duplicate.
"""
import hashlib
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai.embeddings import EmbeddingProvider, to_pgvector
from app.models.document import MAX_UPLOAD_BYTES
from app.rag import storage
from app.rag.pdf import PdfError, chunk_pages, extract_pages
from app.services import audit


class DuplicateDocumentError(Exception):
    def __init__(self, existing_id: int | None) -> None:
        super().__init__("This PDF has already been uploaded.")
        self.existing_id = existing_id


def _existing_id(db: Session, sha256: str) -> int | None:
    return db.execute(text("SELECT id FROM knowledge_documents WHERE sha256 = :h"), {"h": sha256}).scalar()


def ingest_pdf(db: Session, provider: EmbeddingProvider, *, data: bytes, filename: str, uploaded_by: int,
               opportunity_id: int | None, approve: bool) -> dict[str, Any]:
    if not data.startswith(b"%PDF-"):
        raise PdfError("Only PDF files can be uploaded.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise PdfError(f"The file is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
    sha256 = hashlib.sha256(data).hexdigest()
    if (existing := _existing_id(db, sha256)) is not None:
        raise DuplicateDocumentError(existing)

    pages = extract_pages(data)
    chunks = chunk_pages(pages)
    vectors = provider.embed([c.content for c in chunks])

    storage_name = storage.new_storage_name()
    path = storage.path_for(storage_name)
    path.write_bytes(data)
    try:
        doc_id = db.execute(text("""
            INSERT INTO knowledge_documents (opportunity_id, uploaded_by, original_filename, storage_path, mime_type,
                file_size_bytes, sha256, page_count, processing_status, review_status, reviewed_by, reviewed_at)
            VALUES (:opp, :by, :name, :path, 'application/pdf', :size, :sha, :pages, 'ready',
                    :review, :reviewer, CASE WHEN :approve THEN now() END)
            RETURNING id
        """), {"opp": opportunity_id, "by": uploaded_by, "name": filename[:255], "path": storage_name,
               "size": len(data), "sha": sha256, "pages": len(pages),
               "review": "approved" if approve else "pending", "reviewer": uploaded_by if approve else None,
               "approve": approve}).scalar_one()
        db.execute(text("""
            INSERT INTO document_chunks (document_id, chunk_index, page_number, content, char_count,
                                         embedding, embedding_model)
            VALUES (:doc, :i, :page, :content, :chars, CAST(:vec AS vector), :model)
        """), [{"doc": doc_id, "i": i, "page": c.page_number, "content": c.content, "chars": len(c.content),
                "vec": to_pgvector(v), "model": provider.name} for i, (c, v) in enumerate(zip(chunks, vectors,
                                                                                             strict=True))])
        audit.record(db, actor_user_id=uploaded_by, action="document_ingested", entity_type="knowledge_document",
                     entity_id=doc_id, new_data={"filename": filename[:255], "pages": len(pages),
                                                 "chunks": len(chunks), "opportunity_id": opportunity_id,
                                                 "approved": approve})
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        path.unlink(missing_ok=True)
        if "sha256" in str(exc.orig):
            raise DuplicateDocumentError(_existing_id(db, sha256)) from None
        raise
    except BaseException:
        db.rollback()
        path.unlink(missing_ok=True)
        raise
    return {"id": doc_id, "page_count": len(pages), "chunk_count": len(chunks), "sha256": sha256}


def reembed_chunks(db: Session, provider: EmbeddingProvider) -> int:
    """Re-embed chunks whose vector is missing or came from another model (e.g. after switching provider)."""
    rows = db.execute(text("SELECT id, content FROM document_chunks WHERE embedding_model IS DISTINCT FROM :m "
                           "ORDER BY id"), {"m": provider.name}).all()
    for start in range(0, len(rows), 32):
        batch = rows[start:start + 32]
        vectors = provider.embed([r.content for r in batch])
        db.execute(text("UPDATE document_chunks SET embedding = CAST(:v AS vector), embedding_model = :m "
                        "WHERE id = :id"), [{"v": to_pgvector(v), "m": provider.name, "id": r.id}
                                            for r, v in zip(batch, vectors, strict=True)])
    return len(rows)
