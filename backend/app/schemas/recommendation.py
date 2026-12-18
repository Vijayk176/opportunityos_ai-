"""Schemas for hybrid recommendations and similar listings."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.opportunity import CategoryRef, FundingType


class ScoreParts(BaseModel):
    """Each part is 0..1 before its weight is applied."""
    semantic: float
    keyword: float
    category: float
    country: float
    funding: float


class Recommendation(BaseModel):
    id: int
    slug: str
    title: str
    summary: str | None
    category: CategoryRef
    organization_name: str
    country_code: str | None
    country_name: str | None
    location_text: str | None
    is_remote: bool
    funding_type: FundingType
    deadline_at: datetime | None
    deadline_timezone: str | None
    is_rolling: bool
    is_expired: bool
    days_left: int | None
    verification_status: str
    is_sample_data: bool
    score: float
    score_parts: ScoreParts
    eligibility: Literal["eligible", "possibly_eligible"]
    reasons: list[str]


class RecommendationsOut(BaseModel):
    items: list[Recommendation]
    hidden_not_eligible: int
    uses_semantic_model: bool
    has_preferences: bool
    model: str
    weights: ScoreParts


class SimilarOpportunity(BaseModel):
    id: int
    slug: str
    title: str
    category_name: str
    organization_name: str
    funding_type: FundingType
    deadline_at: datetime | None
    is_rolling: bool
    days_left: int | None
    is_sample_data: bool
    similarity: float
