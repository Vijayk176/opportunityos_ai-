"""Personal recommendations and 'similar opportunities'."""
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.ai.embeddings import EmbeddingProvider, get_provider
from app.api.deps import CurrentUser, DbSession
from app.schemas.recommendation import RecommendationsOut, SimilarOpportunity
from app.services import recommendation_service
from app.services.recommendation_service import OpportunityNotFoundError

router = APIRouter(tags=["recommendations"])
log = logging.getLogger(__name__)


def get_embedding_provider() -> EmbeddingProvider:
    """Load the embedding model once per process. A clear 503 instead of a crash if it cannot load."""
    try:
        return get_provider()
    except Exception as exc:  # missing package, no internet on the first download, broken cache ...
        log.exception("Embedding model could not be loaded")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"The embedding model could not be loaded ({type(exc).__name__}). "
                   "Run 'python -m app.ai embed' in the backend folder to download it and see the error.",
        ) from None


Provider = Annotated[EmbeddingProvider, Depends(get_embedding_provider)]


@router.get("/me/recommendations", response_model=RecommendationsOut)
def my_recommendations(db: DbSession, user: CurrentUser, provider: Provider,
                       limit: Annotated[int, Query(ge=1, le=30)] = 10) -> dict:
    """Hybrid ranking: semantic + keyword + preferences, after the eligibility filter. Every item has reasons."""
    return recommendation_service.recommend(db, provider, user.id, limit)


@router.get("/opportunities/{slug}/similar", response_model=list[SimilarOpportunity])
def similar_opportunities(slug: str, db: DbSession, provider: Provider,
                          limit: Annotated[int, Query(ge=1, le=12)] = 4) -> list[dict]:
    """Open listings closest in meaning to this one (pgvector cosine distance). Public, like the listing."""
    try:
        return recommendation_service.similar(db, provider, slug, limit)
    except OpportunityNotFoundError:
        raise HTTPException(status_code=404, detail="Opportunity not found.") from None
