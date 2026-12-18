"""Public (no login) endpoints."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.repositories.stats_repository import get_public_stats
from app.schemas.stats import PublicStats

router = APIRouter(prefix="/public", tags=["public"])


@router.get("/stats", response_model=PublicStats)
def public_stats(db: Session = Depends(get_db)) -> PublicStats:
    """Headline numbers for the landing page, calculated from published listings."""
    return PublicStats.model_validate(get_public_stats(db))
