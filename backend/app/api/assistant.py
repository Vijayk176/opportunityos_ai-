"""Document assistant: official PDFs per opportunity, cited answers, and admin upload."""
from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import text

from app.api.deps import AdminUser, CurrentUser, DbSession
from app.api.recommendations import Provider
from app.models.document import MAX_UPLOAD_BYTES
from app.rag import storage
from app.rag.answer import answer_question
from app.rag.ingest import DuplicateDocumentError, ingest_pdf
from app.rag.llm import get_llm
from app.rag.pdf import PdfError
from app.schemas.assistant import AnswerOut, AskIn, DocumentOut, UploadResult

router = APIRouter(tags=["assistant"])

_APPROVED = "review_status = 'approved' AND processing_status = 'ready'"


def _published_id(db: DbSession, slug: str) -> int:
    opp_id = db.execute(text("SELECT id FROM v_opportunities_public WHERE slug = :s"), {"s": slug}).scalar()
    if opp_id is None:
        raise HTTPException(status_code=404, detail="Opportunity not found.")
    return opp_id


@router.get("/opportunities/{slug}/documents", response_model=list[DocumentOut])
def opportunity_documents(slug: str, db: DbSession) -> list[dict]:
    """Approved official documents of a listing (public, like the listing itself)."""
    opp_id = _published_id(db, slug)
    rows = db.execute(text(f"SELECT id, original_filename, page_count, created_at FROM knowledge_documents "
                           f"WHERE opportunity_id = :o AND {_APPROVED} ORDER BY id"), {"o": opp_id}).mappings()
    return [dict(r) for r in rows]


@router.get("/documents/{document_id}/file", response_class=FileResponse)
def document_file(document_id: int, db: DbSession) -> FileResponse:
    """The PDF itself, shown inline. Add #page=N to the URL to open a cited page."""
    row = db.execute(text(f"SELECT storage_path, original_filename FROM knowledge_documents "
                          f"WHERE id = :id AND {_APPROVED}"), {"id": document_id}).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    path = storage.path_for(row.storage_path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="The file is missing on the server.")
    return FileResponse(path, media_type="application/pdf", filename=row.original_filename,
                        content_disposition_type="inline")


@router.post("/opportunities/{slug}/ask", response_model=AnswerOut)
def ask(slug: str, body: AskIn, db: DbSession, _user: CurrentUser, provider: Provider) -> dict:
    """Answer a question from this listing's approved documents, with page citations.

    The question text is not stored (it may contain personal details).
    """
    opp_id = _published_id(db, slug)
    return asdict(answer_question(db, provider, get_llm(), body.question, opp_id))


@router.post("/admin/documents", response_model=UploadResult, status_code=status.HTTP_201_CREATED)
def upload_document(admin: AdminUser, db: DbSession, provider: Provider,
                    file: Annotated[UploadFile, File(description="PDF, at most 10 MB")],
                    opportunity_id: Annotated[int | None, Form()] = None) -> dict:
    """Admin only. Extract, chunk, embed and store a PDF in one transaction. Admin uploads are approved."""
    if opportunity_id is not None and db.execute(text("SELECT 1 FROM opportunities WHERE id = :o"),
                                                 {"o": opportunity_id}).first() is None:
        raise HTTPException(status_code=422, detail="Unknown opportunity.")
    data = file.file.read(MAX_UPLOAD_BYTES + 1)  # never read more than the limit into memory
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail="The file is larger than 10 MB.")
    try:
        result = ingest_pdf(db, provider, data=data, filename=file.filename or "document.pdf",
                            uploaded_by=admin.id, opportunity_id=opportunity_id, approve=True)
    except PdfError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except DuplicateDocumentError as exc:
        raise HTTPException(status_code=409, detail={"message": str(exc), "existing_id": exc.existing_id}) from None
    return result
