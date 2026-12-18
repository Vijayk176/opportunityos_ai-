"""PDF text extraction (PyMuPDF) and page-aware chunking.

A chunk never crosses a page boundary, so every chunk (and every answer sentence taken from it)
can be cited with one exact page number.
"""
import re
from dataclasses import dataclass

import pymupdf

CHUNK_TARGET_CHARS = 700   # about 120 words: small enough to be specific, big enough to keep context
CHUNK_OVERLAP_SENTENCES = 1  # repeat the last sentence at the start of the next chunk

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(\"'])")
_SPACES = re.compile(r"[ \t\u00a0]+")
_PAGE_LABEL = re.compile(r"(page\s*)?\d+(\s*(of|/)\s*\d+)?", re.IGNORECASE)
_HEADING = re.compile(r"^\d+(\.\d+)*\.?\s+\S.{0,60}$")  # "3. Eligibility requirements"


class PdfError(Exception):
    """The file is not a readable PDF, or it has no extractable text (e.g. a scanned image)."""


@dataclass(frozen=True)
class Chunk:
    page_number: int  # 1-based, as shown in a PDF viewer
    content: str


def extract_pages(data: bytes) -> list[str]:
    """Plain text of every page, in order. Raises PdfError for broken or image-only PDFs."""
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:  # PyMuPDF raises several types for corrupt files
        raise PdfError("The file could not be opened as a PDF.") from exc
    with doc:
        if doc.needs_pass:
            raise PdfError("The PDF is password-protected.")
        # "blocks" keeps paragraphs apart; each block is (x0, y0, x1, y1, text, block_no, block_type)
        page_blocks = [[_clean(b[4]) for b in page.get_text("blocks", sort=True) if b[6] == 0] for page in doc]
    # Running headers/footers (the same text on every page, or "Page 2 of 5") are noise for search.
    repeated = set.intersection(*(set(b) for b in page_blocks)) if len(page_blocks) > 1 else set()
    pages = ["\n\n".join(b for b in blocks if b and b not in repeated and not _PAGE_LABEL.fullmatch(b))
             for blocks in page_blocks]
    if not any(pages):
        raise PdfError("No text found in the PDF. Scanned (image-only) PDFs are not supported.")
    return pages


def _clean(text: str) -> str:
    text = text.replace("-\n", "")  # re-join words hyphenated at a line break
    text = text.replace("\n", " ")
    return _SPACES.sub(" ", text).strip()


def split_sentences(text: str) -> list[str]:
    out: list[str] = []
    for part in (s.strip() for s in _SENTENCE_END.split(text)):
        if not part:
            continue
        if out and re.fullmatch(r"\d+(\.\d+)*\.", out[-1]):  # "3." + "Who can apply: ..." is one unit
            out[-1] = f"{out[-1]} {part}"
        else:
            out.append(part)
    return out


def chunk_pages(pages: list[str], target: int = CHUNK_TARGET_CHARS) -> list[Chunk]:
    """Greedy sentence packing per page, with a one-sentence overlap between neighbouring chunks."""
    chunks: list[Chunk] = []
    for page_number, text in enumerate(pages, start=1):
        sentences = []
        for para in text.split("\n\n"):
            if _HEADING.match(para) and not para.endswith("."):
                sentences.append(para + ":")  # keep a section heading as one unit, never split at "3."
            else:
                sentences.extend(split_sentences(para))
        current: list[str] = []
        fresh = 0  # sentences in `current` that are not just the overlap from the previous chunk
        for sentence in sentences:
            if fresh and len(" ".join(current)) + 1 + len(sentence) > target:
                heading = current.pop() if len(current) > 1 and current[-1].endswith(":") else None
                chunks.append(Chunk(page_number, " ".join(current)))
                current = current[-CHUNK_OVERLAP_SENTENCES:] if CHUNK_OVERLAP_SENTENCES else []
                if heading:  # a heading belongs with the text that follows it
                    current.append(heading)
                fresh = 0
            current.append(sentence)
            fresh += 1
        if fresh:
            chunks.append(Chunk(page_number, " ".join(current)))
    return chunks
