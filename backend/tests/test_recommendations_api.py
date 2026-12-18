"""Recommendations + similar listings (rolled back after each test).

These tests use the HashingProvider (no model download), so they run anywhere. The real model is
checked separately in test_embeddings.py and is skipped when it has not been downloaded.
"""
import uuid
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, text

from app.ai.embeddings import HashingProvider
from app.api.recommendations import get_embedding_provider
from app.main import app
from app.services.recommendation_service import POSSIBLY_ELIGIBLE_FACTOR, WEIGHTS

PHD_SLUG = "sample-south-asia-phd-fellowship"  # nationality PK/BD/NP/LK, in GB
EXPIRED_SLUG = "sample-programming-contest-expired"
PROFILE = {
    "degree_level_code": "master", "academic_field_slug": "computer-science",
    "institution_name": "Sample University", "cgpa": "3.50", "cgpa_scale": "4.00", "graduation_year": 2027,
    "nationality_code": "PK", "residence_country_code": "PK",
    "interests_text": "Machine learning research, databases and scholarships",
    "preferred_countries": ["DE", "GB"], "preferred_categories": ["scholarships"],
    "funding_preference": "fully_funded",
}


@pytest.fixture(autouse=True)
def hashing_provider() -> Generator[HashingProvider, None, None]:
    provider = HashingProvider()
    app.dependency_overrides[get_embedding_provider] = lambda: provider
    yield provider
    app.dependency_overrides.pop(get_embedding_provider, None)


def _login(client: TestClient, profile: dict | None = None) -> None:
    r = client.post("/api/auth/register", json={
        "full_name": "Reco Tester", "email": f"r-{uuid.uuid4().hex[:10]}@example.com", "password": "Secret123"})
    assert r.status_code == 201
    if profile:
        assert client.put("/api/me/profile", json=profile).status_code == 200


def test_recommendations_require_login(client: TestClient) -> None:
    assert client.get("/api/me/recommendations").status_code == 401


def test_empty_profile_gets_no_recommendations(client: TestClient) -> None:
    _login(client)
    body = client.get("/api/me/recommendations").json()
    assert body["items"] == [] and body["has_preferences"] is False and body["uses_semantic_model"] is False


def test_recommendations_are_explained_and_scored_by_the_published_weights(client: TestClient) -> None:
    _login(client, PROFILE)
    body = client.get("/api/me/recommendations?limit=30").json()
    assert body["uses_semantic_model"] is True and body["items"]
    assert body["weights"] == WEIGHTS
    scores = [i["score"] for i in body["items"]]
    assert scores == sorted(scores, reverse=True)
    for item in body["items"]:
        assert item["reasons"], item["slug"]
        assert item["eligibility"] in ("eligible", "possibly_eligible")
        assert item["slug"] != EXPIRED_SLUG and item["is_expired"] is False
        expected = sum(WEIGHTS[k] * v for k, v in item["score_parts"].items())
        if item["eligibility"] == "possibly_eligible":
            expected *= POSSIBLY_ELIGIBLE_FACTOR
        assert item["score"] == pytest.approx(expected, abs=1e-3)
    phd = next(i for i in body["items"] if i["slug"] == PHD_SLUG)
    assert phd["eligibility"] == "eligible" and phd["score_parts"]["country"] == 1.0


def test_not_eligible_listings_are_hidden_even_when_similar(client: TestClient) -> None:
    _login(client, {**PROFILE, "nationality_code": "IN"})
    body = client.get("/api/me/recommendations?limit=30").json()
    assert PHD_SLUG not in {i["slug"] for i in body["items"]}
    assert body["hidden_not_eligible"] >= 1


def test_preferences_without_interests_use_no_semantic_score(client: TestClient) -> None:
    _login(client, {**PROFILE, "interests_text": None})
    body = client.get("/api/me/recommendations").json()
    assert body["uses_semantic_model"] is False and body["has_preferences"] is True and body["items"]
    assert all(i["score_parts"]["semantic"] == 0 and i["score_parts"]["keyword"] == 0 for i in body["items"])


def test_missing_vectors_are_created_on_demand(client: TestClient, db_conn: Connection,
                                               hashing_provider: HashingProvider) -> None:
    _login(client, PROFILE)
    client.get("/api/me/recommendations")
    missing = db_conn.execute(text("SELECT count(*) FROM opportunities WHERE embedding_model IS DISTINCT FROM :m"),
                              {"m": hashing_provider.name}).scalar_one()
    assert missing == 0


def test_similar_excludes_itself_and_expired_listings(client: TestClient) -> None:
    body = client.get(f"/api/opportunities/{PHD_SLUG}/similar?limit=12").json()
    slugs = [i["slug"] for i in body]
    assert body and PHD_SLUG not in slugs and EXPIRED_SLUG not in slugs
    sims = [i["similarity"] for i in body]
    assert sims == sorted(sims, reverse=True)


def test_similar_404_for_unknown_listing(client: TestClient) -> None:
    assert client.get("/api/opportunities/no-such-listing/similar").status_code == 404
