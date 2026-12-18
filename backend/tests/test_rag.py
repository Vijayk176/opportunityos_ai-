"""Document assistant (RAG): PDF parsing, chunking, transactional ingestion, retrieval and cited answers.

Uses the HashingProvider (no model download) and a temporary upload folder. Every database change is
rolled back after each test, and the temporary files are deleted by pytest.
"""
import uuid
from collections.abc import Generator
from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, text

from app.ai.embeddings import HashingProvider
from app.api.recommendations import get_embedding_provider
from app.core.config import get_settings
from app.core.security import hash_password
from app.main import app
from app.rag import answer as answer_module
from app.rag.llm import LLMError
from app.rag.pdf import PdfError, chunk_pages, extract_pages, split_sentences

SLUG = "sample-masters-scholarship-ai-germany"


def make_pdf(pages: list[str], banner: str = "OFFICIAL DOCUMENT HEADER") -> bytes:
    pdf = pymupdf.open()
    for i, body in enumerate(pages, start=1):
        page = pdf.new_page()
        page.insert_textbox(pymupdf.Rect(50, 30, 545, 50), banner, fontsize=8)
        page.insert_textbox(pymupdf.Rect(50, 70, 545, 780), body, fontsize=10)
        page.insert_textbox(pymupdf.Rect(50, 800, 545, 820), f"Page {i} of {len(pages)}", fontsize=8)
    data = pdf.tobytes()
    pdf.close()
    return data


def guidelines_pdf() -> bytes:
    marker = uuid.uuid4().hex[:8]  # unique bytes, so the SHA-256 duplicate check never collides between tests
    return make_pdf([
        f"Reference {marker}. The scholarship pays a monthly stipend of 1,200 euros to every scholar. "
        "Health insurance is included for the whole programme.",
        "Applicants need a minimum CGPA of 3.0 on a 4.0 scale. "
        "An IELTS score of 6.5 overall is required for English proficiency.",
    ])


# ---------------------------------------------------------------- pure functions

def test_extract_removes_repeated_header_and_page_labels() -> None:
    pages = extract_pages(make_pdf(["First page text.", "Second page text."]))
    assert pages == ["First page text.", "Second page text."]


def test_extract_rejects_broken_and_empty_pdfs() -> None:
    with pytest.raises(PdfError):
        extract_pages(b"%PDF-1.7 this is not really a pdf")
    empty = pymupdf.open()
    empty.new_page()
    with pytest.raises(PdfError, match="No text"):
        extract_pages(empty.tobytes())


def test_chunks_never_cross_pages_and_overlap_by_one_sentence() -> None:
    long_page = " ".join(f"Sentence number {i} talks about scholarships and deadlines." for i in range(40))
    chunks = chunk_pages([long_page, "Short second page."], target=300)
    assert {c.page_number for c in chunks} == {1, 2}
    assert chunks[-1].content == "Short second page."
    page1 = [c for c in chunks if c.page_number == 1]
    assert len(page1) > 2 and all(len(c.content) <= 300 for c in page1)
    last_sentence = split_sentences(page1[0].content)[-1]
    assert page1[1].content.startswith(last_sentence)  # overlap keeps context across the cut


def test_section_numbers_stay_with_their_heading() -> None:
    assert split_sentences("Funding is full. 3. Who can apply: Everyone.") == [
        "Funding is full.", "3. Who can apply: Everyone."]


# ---------------------------------------------------------------- API

@pytest.fixture(autouse=True)
def isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Generator[None, None, None]:
    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path / "uploads")
    monkeypatch.setattr(get_settings(), "llm_provider", "none")
    provider = HashingProvider()
    app.dependency_overrides[get_embedding_provider] = lambda: provider
    yield
    app.dependency_overrides.pop(get_embedding_provider, None)


def _login_admin(client: TestClient, db_conn: Connection) -> None:
    email = f"admin-{uuid.uuid4().hex[:8]}@example.com"
    db_conn.execute(text("INSERT INTO users (email, password_hash, full_name, role) VALUES (:e, :h, 'A', 'admin')"),
                    {"e": email, "h": hash_password("Admin1234")})
    client.cookies.clear()
    assert client.post("/api/auth/login", json={"email": email, "password": "Admin1234"}).status_code == 200


def _login_student(client: TestClient) -> None:
    client.cookies.clear()
    r = client.post("/api/auth/register", json={"full_name": "Student", "password": "Secret123",
                                                "email": f"s-{uuid.uuid4().hex[:8]}@example.com"})
    assert r.status_code == 201


def _opp_id(db_conn: Connection) -> int:
    return db_conn.execute(text("SELECT id FROM opportunities WHERE slug = :s"), {"s": SLUG}).scalar_one()


def _upload(client: TestClient, data: bytes, opp_id: int | None, name: str = "guidelines.pdf"):
    form = {"opportunity_id": str(opp_id)} if opp_id else {}
    return client.post("/api/admin/documents", files={"file": (name, data, "application/pdf")}, data=form)


def test_upload_stores_document_chunks_and_audit_together(client: TestClient, db_conn: Connection) -> None:
    _login_admin(client, db_conn)
    r = _upload(client, guidelines_pdf(), _opp_id(db_conn))
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["page_count"] == 2 and body["chunk_count"] == 2
    doc = db_conn.execute(text("SELECT processing_status, review_status, storage_path FROM knowledge_documents "
                               "WHERE id = :i"), {"i": body["id"]}).one()
    assert doc.processing_status == "ready" and doc.review_status == "approved"
    assert (get_settings().upload_dir / doc.storage_path).is_file()
    pages = db_conn.execute(text("SELECT page_number FROM document_chunks WHERE document_id = :i ORDER BY "
                                 "chunk_index"), {"i": body["id"]}).scalars().all()
    assert pages == [1, 2]
    assert db_conn.execute(text("SELECT count(*) FROM audit_logs WHERE action = 'document_ingested' "
                                "AND entity_id = :i"), {"i": body["id"]}).scalar_one() == 1


def test_failed_ingestion_leaves_no_rows_and_no_file(client: TestClient, db_conn: Connection,
                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    _login_admin(client, db_conn)
    before = db_conn.execute(text("SELECT count(*) FROM knowledge_documents")).scalar_one()

    def broken_audit(*args, **kwargs):
        raise RuntimeError("simulated crash after the chunks were inserted")

    monkeypatch.setattr("app.rag.ingest.audit.record", broken_audit)
    with pytest.raises(RuntimeError):
        _upload(client, guidelines_pdf(), _opp_id(db_conn))
    assert db_conn.execute(text("SELECT count(*) FROM knowledge_documents")).scalar_one() == before
    assert list((get_settings().upload_dir).glob("*.pdf")) == []


def test_upload_validation(client: TestClient, db_conn: Connection) -> None:
    _login_student(client)
    assert _upload(client, guidelines_pdf(), None).status_code == 403
    _login_admin(client, db_conn)
    assert _upload(client, b"hello, not a pdf", None, "notes.txt").status_code == 422
    data = guidelines_pdf()
    assert _upload(client, data, None).status_code == 201
    dup = _upload(client, data, None, "same-file-new-name.pdf")
    assert dup.status_code == 409 and dup.json()["detail"]["existing_id"]
    assert _upload(client, guidelines_pdf(), 999999999).status_code == 422


def test_ask_answers_with_page_citation(client: TestClient, db_conn: Connection) -> None:
    _login_admin(client, db_conn)
    doc_id = _upload(client, guidelines_pdf(), _opp_id(db_conn)).json()["id"]
    _login_student(client)
    r = client.post(f"/api/opportunities/{SLUG}/ask", json={"question": "What IELTS score is required?"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["found"] is True and body["mode"] == "extractive"
    assert "IELTS score of 6.5" in body["answer"] and "[1]" in body["answer"]
    first = body["sources"][0]
    assert first["document_id"] == doc_id and first["page_number"] == 2  # the IELTS sentence is on page 2


def test_ask_says_not_found_instead_of_guessing(client: TestClient, db_conn: Connection) -> None:
    _login_admin(client, db_conn)
    _upload(client, guidelines_pdf(), _opp_id(db_conn))
    _login_student(client)
    body = client.post(f"/api/opportunities/{SLUG}/ask", json={"question": "How do I cook biryani?"}).json()
    assert body["found"] is False and body["sources"] == []
    assert "could not find" in body["answer"]


def test_unapproved_documents_are_never_searched_or_served(client: TestClient, db_conn: Connection) -> None:
    _login_admin(client, db_conn)
    doc_id = _upload(client, guidelines_pdf(), _opp_id(db_conn)).json()["id"]
    db_conn.execute(text("UPDATE knowledge_documents SET review_status = 'pending' WHERE id = :i"), {"i": doc_id})
    assert client.get(f"/api/documents/{doc_id}/file").status_code == 404
    assert doc_id not in [d["id"] for d in client.get(f"/api/opportunities/{SLUG}/documents").json()]
    body = client.post(f"/api/opportunities/{SLUG}/ask", json={"question": "What IELTS score is required?"}).json()
    assert all(s["document_id"] != doc_id for s in body["sources"])


def test_documents_list_and_file_download(client: TestClient, db_conn: Connection) -> None:
    _login_admin(client, db_conn)
    doc_id = _upload(client, guidelines_pdf(), _opp_id(db_conn), "official.pdf").json()["id"]
    client.cookies.clear()  # both endpoints are public
    docs = client.get(f"/api/opportunities/{SLUG}/documents").json()
    listed = [{k: d[k] for k in ("id", "original_filename", "page_count")} for d in docs]
    assert {"id": doc_id, "original_filename": "official.pdf", "page_count": 2} in listed
    pdf = client.get(f"/api/documents/{doc_id}/file")
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF-")


def test_ask_requires_login_and_valid_question(client: TestClient) -> None:
    client.cookies.clear()
    assert client.post(f"/api/opportunities/{SLUG}/ask", json={"question": "What is the stipend?"}).status_code == 401
    _login_student(client)
    assert client.post(f"/api/opportunities/{SLUG}/ask", json={"question": "  "}).status_code == 422
    assert client.post("/api/opportunities/no-such-listing/ask", json={"question": "Hello there"}).status_code == 404


class FakeLLM:
    name = "fake-llm"

    def __init__(self, reply: str) -> None:
        self.reply = reply

    def complete(self, system: str, user: str) -> str:
        assert "ONLY the numbered sources" in system and "[1]" in user
        return self.reply


@pytest.mark.parametrize("reply, mode, found", [
    ("The stipend is 1,200 euros per month [1].", "llm", True),
    ("The stipend is generous.", "extractive", True),          # no citation -> rejected, quoted passages shown
    ("NOT_FOUND", "llm", False),
])
def test_optional_llm_is_checked_and_falls_back(client: TestClient, db_conn: Connection,
                                                monkeypatch: pytest.MonkeyPatch, reply: str, mode: str,
                                                found: bool) -> None:
    _login_admin(client, db_conn)
    _upload(client, guidelines_pdf(), _opp_id(db_conn))
    monkeypatch.setattr("app.api.assistant.get_llm", lambda: FakeLLM(reply))
    body = client.post(f"/api/opportunities/{SLUG}/ask", json={"question": "How much is the monthly stipend?"}).json()
    assert (body["mode"], body["found"]) == (mode, found)
    if mode == "extractive":
        assert "no valid citations" in body["notes"][0]


def test_llm_errors_never_reach_the_user(monkeypatch: pytest.MonkeyPatch) -> None:
    class Down:
        name = "down"

        def complete(self, system: str, user: str) -> str:
            raise LLMError("Ollama did not answer (URLError). Is 'ollama serve' running?")

    chunk = answer_module.RetrievedChunk(1, 1, "a.pdf", 1, "The stipend is 1,200 euros per month.", None, 1, None, 0.1)
    monkeypatch.setattr(answer_module, "retrieve", lambda *a, **k: [chunk])
    result = answer_module.answer_question(None, HashingProvider(), Down(), "What is the monthly stipend?", 1)
    assert result.found and result.mode == "extractive" and "ollama serve" in result.notes[0]
