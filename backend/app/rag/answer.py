"""Turn retrieved chunks into a cited answer.

Default (no LLM): EXTRACTIVE. The answer is made of the most relevant sentences copied word for word from the
documents, each followed by its citation [n]. Nothing is invented, so nothing can be hallucinated.

Grounding gate: the best SENTENCE must be close in meaning to the question (cosine >= 0.40 with the real
model). Measured on the sample documents: real questions scored 0.50-0.77, unrelated ones 0.11-0.29.
Below the gate the assistant says it could not find the answer instead of guessing.
"""
import re
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.ai.embeddings import EmbeddingProvider, HashingProvider
from app.rag.llm import SYSTEM_PROMPT, LLMError, LLMProvider
from app.rag.pdf import split_sentences
from app.rag.retrieve import RetrievedChunk, retrieve

MIN_SENTENCE_SIMILARITY = 0.40  # grounding gate (all-MiniLM-L6-v2 scale), see module docstring
MIN_WORD_OVERLAP = 0.5           # gate used by the hashing fallback, which has no real semantics
SENTENCE_MARGIN = 0.15           # also quote sentences almost as relevant as the best one
MAX_SENTENCES = 3
NOT_FOUND = ("I could not find this in the official documents for this opportunity. "
             "Please check the official source or contact the provider.")

_WORD = re.compile(r"[a-z0-9]+")
_STOP = set("""a an and are as at be by can do does for from has have how i if in is it its me my of on or
should the their there this to was what when where which who why will with would you your am about any""".split())
_CITE = re.compile(r"\[(\d+)\]")


def _content_words(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.lower()) if w not in _STOP and len(w) > 1}


def _dot(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


@dataclass
class Answer:
    found: bool
    answer: str
    mode: str                       # "extractive" | "llm"
    sources: list[dict[str, Any]]
    retrieval_model: str
    llm_model: str | None = None
    notes: list[str] = field(default_factory=list)


def _sources(chunks: list[RetrievedChunk]) -> list[dict[str, Any]]:
    return [{"n": i, "chunk_id": c.chunk_id, "document_id": c.document_id, "document_name": c.document_name,
             "page_number": c.page_number, "excerpt": c.content, "similarity": c.similarity,
             "keyword_rank": c.keyword_rank, "semantic_rank": c.semantic_rank}
            for i, c in enumerate(chunks, start=1)]


def _best_sentences(provider: EmbeddingProvider, question: str, chunks: list[RetrievedChunk],
                    semantic: bool) -> str | None:
    """Pick the most relevant sentences from the top chunks; None if none passes the grounding gate."""
    q_words = _content_words(question)
    candidates = [(n, pos, s) for n, c in enumerate(chunks[:3], start=1)
                  for pos, s in enumerate(split_sentences(c.content))]
    if not candidates:
        return None
    vectors = provider.embed([question] + [s for _, _, s in candidates])
    scored = []
    for (n, pos, sentence), vec in zip(candidates, vectors[1:], strict=True):
        similarity = _dot(vectors[0], vec)
        overlap = len(q_words & _content_words(sentence)) / max(1, len(q_words))
        relevance = similarity if semantic else overlap
        scored.append((relevance + 0.25 * overlap, relevance, n, pos, sentence))
    scored.sort(reverse=True)
    best_relevance = scored[0][1]
    if best_relevance < (MIN_SENTENCE_SIMILARITY if semantic else MIN_WORD_OVERLAP):
        return None
    chosen = [s for s in scored[:MAX_SENTENCES] if s[1] >= best_relevance - SENTENCE_MARGIN]
    parts = [f"{sentence} [{n}]" for _, _, n, _, sentence in sorted(chosen, key=lambda s: (s[2], s[3]))]
    return " ".join(parts)


def _llm_answer(llm: LLMProvider, question: str, chunks: list[RetrievedChunk]) -> str | None:
    """None means 'the LLM says the sources do not contain it'. Raises LLMError for unusable output."""
    numbered = "\n\n".join(f"[{i}] (page {c.page_number} of {c.document_name})\n{c.content}"
                           for i, c in enumerate(chunks, start=1))
    text = llm.complete(SYSTEM_PROMPT, f"Sources:\n{numbered}\n\nQuestion: {question}")
    if "NOT_FOUND" in text:
        return None
    cited = {int(n) for n in _CITE.findall(text)}
    if not cited or not cited <= set(range(1, len(chunks) + 1)):
        raise LLMError("The LLM answer had no valid citations, so it was not shown.")
    return text


def answer_question(db: Session, provider: EmbeddingProvider, llm: LLMProvider | None, question: str,
                    opportunity_id: int | None) -> Answer:
    chunks = retrieve(db, provider, question, opportunity_id)
    semantic = not isinstance(provider, HashingProvider)
    base = {"retrieval_model": provider.name}
    quoted = _best_sentences(provider, question, chunks, semantic) if chunks else None
    if quoted is None:  # grounding gate: never answer from passages that are about something else
        return Answer(False, NOT_FOUND, "extractive", [], **base,
                      notes=["No passage in the approved documents was relevant enough to answer from. "
                             "A more specific question (for example \"What is the minimum CGPA?\") often helps."])
    fallback_note = ""
    if llm is not None:
        try:
            text = _llm_answer(llm, question, chunks)
            if text is None:
                return Answer(False, NOT_FOUND, "llm", _sources(chunks), **base, llm_model=llm.name)
            return Answer(True, text, "llm", _sources(chunks), **base, llm_model=llm.name,
                          notes=["Written by a local language model from the sources below. Check the citations."])
        except LLMError as exc:
            fallback_note = f"{exc} Showing quoted passages instead."
    notes = ["Sentences quoted word for word from the official documents (no AI text generation)."]
    if fallback_note:
        notes.insert(0, fallback_note)
    return Answer(True, quoted, "extractive", _sources(chunks), **base, notes=notes)
