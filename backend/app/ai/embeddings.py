"""Embedding providers behind one small interface.

An embedding turns text into a list of 384 numbers so that texts with similar MEANING end up close
together. PostgreSQL + pgvector stores these vectors and finds the nearest ones (cosine distance, <=>).

Providers:
  * FastEmbedProvider  - sentence-transformers/all-MiniLM-L6-v2 run with ONNX Runtime on the CPU.
                         Free, no API key, ~90 MB downloaded once. Vectors are unit length.
  * HashingProvider    - no download at all: hashes words into 384 buckets. It only matches shared
                         WORDS, not meaning. Used for tests and as an offline fallback, and labelled as such.

Every stored vector records which provider/model made it (opportunities.embedding_model), because
vectors from different models must never be compared with each other.
"""
import hashlib
import math
import os
import re
from functools import lru_cache
from typing import Protocol

from app.core.config import get_settings
from app.models.user import EMBEDDING_DIM


class EmbeddingProvider(Protocol):
    name: str
    dim: int

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class FastEmbedProvider:
    def __init__(self, model: str, cache_dir: str) -> None:
        # Plain HTTPS download (no Xet protocol): works behind strict firewalls and proxies.
        os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
        from fastembed import TextEmbedding  # imported here so the app starts even if fastembed is missing

        self._model = TextEmbedding(model, cache_dir=cache_dir)
        self.name = model
        self.dim = EMBEDDING_DIM

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self._model.embed(texts)]


_WORD = re.compile(r"[a-z0-9]+")


class HashingProvider:
    name = f"hashing-bow-{EMBEDDING_DIM} (keyword fallback, not semantic)"
    dim = EMBEDDING_DIM

    def embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for text in texts:
            vec = [0.0] * self.dim
            for word in _WORD.findall(text.lower()):
                if len(word) < 3:
                    continue
                h = int(hashlib.md5(word.encode()).hexdigest(), 16)  # stable across runs (unlike hash())
                vec[h % self.dim] += 1.0 if (h >> 9) % 2 else -1.0
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            out.append([v / norm for v in vec])
        return out


@lru_cache
def get_provider() -> EmbeddingProvider:
    """One provider per process (loading the model takes ~2 s, so it is done once)."""
    settings = get_settings()
    if settings.embedding_provider == "hashing":
        return HashingProvider()
    return FastEmbedProvider(settings.embedding_model, str(settings.model_cache_dir))


def to_pgvector(vector: list[float]) -> str:
    """pgvector's text format: '[0.1,0.2,...]'. Used with CAST(:v AS vector) in SQL."""
    return "[" + ",".join(f"{x:.7f}" for x in vector) + "]"


def opportunity_text(row: dict) -> str:
    """What the model reads for an opportunity: the words a student would search with."""
    parts = [row["title"], row.get("summary") or "", row.get("category_name") or "",
             "Fields: " + ", ".join(row.get("fields") or []), "Levels: " + ", ".join(row.get("degree_levels") or []),
             (row.get("description") or "")[:1500]]
    return ". ".join(p for p in parts if p and not p.endswith(": "))


def profile_text(row: dict) -> str | None:
    """What the model reads for a student. Interests are required; without them there is nothing to match."""
    interests = (row.get("interests_text") or "").strip()
    if not interests:
        return None
    extra = [row.get("field_name") or "", row.get("degree_level_name") or ""]
    return ". ".join([interests, *[e for e in extra if e]])
