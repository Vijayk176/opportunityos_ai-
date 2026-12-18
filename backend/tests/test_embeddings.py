"""Embedding providers. The real-model test is skipped until 'python -m app.ai embed' has downloaded it."""
import math

import pytest

from app.ai.embeddings import HashingProvider, profile_text, to_pgvector
from app.core.config import get_settings


def _cos(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def test_hashing_provider_is_stable_and_unit_length() -> None:
    p = HashingProvider()
    a, b = p.embed(["Machine learning scholarship", "Machine learning scholarship"])
    assert a == b and len(a) == 384
    assert math.isclose(math.sqrt(sum(x * x for x in a)), 1.0, rel_tol=1e-9)
    assert to_pgvector([0.5, -0.25]) == "[0.5000000,-0.2500000]"


def test_profile_text_needs_interests() -> None:
    assert profile_text({"interests_text": "  "}) is None
    assert profile_text({"interests_text": "AI", "field_name": "Computer Science"}) == "AI. Computer Science"


def test_real_model_ranks_by_meaning() -> None:
    pytest.importorskip("fastembed")
    if not any(get_settings().model_cache_dir.glob("models--*MiniLM*")):
        pytest.skip("Model not downloaded yet: run 'python -m app.ai embed' first.")
    from app.ai.embeddings import FastEmbedProvider

    settings = get_settings()  # the real model on purpose, even when EMBEDDING_PROVIDER=hashing
    provider = FastEmbedProvider(settings.embedding_model, str(settings.model_cache_dir))
    query, related, unrelated = provider.embed([
        "machine learning scholarship in Germany",
        "funded master's degree in deep learning and artificial intelligence",
        "a recipe for chocolate cake",
    ])
    # Different words, same meaning -> closer than an unrelated text.
    assert _cos(query, related) > _cos(query, unrelated) + 0.15
