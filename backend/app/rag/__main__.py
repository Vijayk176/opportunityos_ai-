"""Command line for the document assistant (run from the backend folder).

    python -m app.rag samples              generate the 3 fictional sample PDFs and index them (safe to repeat)
    python -m app.rag ask "question" --slug sample-masters-scholarship-ai-germany
    python -m app.rag reembed              re-embed chunks after changing the embedding model
"""
import argparse
import sys
import time

from sqlalchemy import text

from app.ai.embeddings import get_provider
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.rag.answer import answer_question
from app.rag.ingest import ingest_pdf, reembed_chunks
from app.rag.llm import get_llm
from app.rag.sample_docs import SAMPLE_DOCUMENTS, build_pdf


def samples() -> None:
    provider = get_provider()
    with SessionLocal() as db:
        admin_id = db.execute(text("SELECT id FROM users WHERE email = :e"),
                              {"e": get_settings().demo_admin_email}).scalar()
        if admin_id is None:
            sys.exit("Demo admin not found. Run 'python -m app.seed' first.")
        for spec in SAMPLE_DOCUMENTS:
            opp_id = db.execute(text("SELECT id FROM opportunities WHERE slug = :s"), {"s": spec["slug"]}).scalar()
            if opp_id is None:
                print(f"skip   {spec['filename']}: listing {spec['slug']} not found")
                continue
            exists = db.execute(text("SELECT id FROM knowledge_documents WHERE opportunity_id = :o "
                                     "AND original_filename = :f"), {"o": opp_id, "f": spec["filename"]}).scalar()
            if exists:
                print(f"exists {spec['filename']} (document {exists})")
                continue
            result = ingest_pdf(db, provider, data=build_pdf(spec), filename=spec["filename"], uploaded_by=admin_id,
                                opportunity_id=opp_id, approve=True)
            print(f"added  {spec['filename']}: {result['page_count']} pages, {result['chunk_count']} chunks "
                  f"(document {result['id']})")
    print(f"Embedding model: {provider.name}")


def ask(question: str, slug: str | None) -> None:
    provider, llm = get_provider(), get_llm()
    with SessionLocal() as db:
        opp_id = None
        if slug:
            opp_id = db.execute(text("SELECT id FROM opportunities WHERE slug = :s"), {"s": slug}).scalar()
            if opp_id is None:
                sys.exit(f"No listing with slug {slug}")
        started = time.perf_counter()
        result = answer_question(db, provider, llm, question, opp_id)
        elapsed = time.perf_counter() - started
    print(f"\nQ: {question}\n\nA ({result.mode}, found={result.found}, {elapsed:.2f} s):\n{result.answer}\n")
    for s in result.sources:
        sim = "-" if s["similarity"] is None else f"{s['similarity']:.2f}"
        print(f"  [{s['n']}] {s['document_name']} p.{s['page_number']}  similarity {sim}  "
              f"semantic rank {s['semantic_rank'] or '-'}  keyword rank {s['keyword_rank'] or '-'}")
    for note in result.notes:
        print(f"  note: {note}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.rag")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("samples")
    p_ask = sub.add_parser("ask")
    p_ask.add_argument("question")
    p_ask.add_argument("--slug")
    sub.add_parser("reembed")
    args = parser.parse_args()
    if args.command == "samples":
        samples()
    elif args.command == "ask":
        ask(args.question, args.slug)
    else:
        provider = get_provider()
        with SessionLocal() as db:
            n = reembed_chunks(db, provider)
            db.commit()
        print(f"Re-embedded {n} chunks with {provider.name}")


if __name__ == "__main__":
    main()
