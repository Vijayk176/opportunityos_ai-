"""Schemas for opportunity discovery."""
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict

FundingType = Literal["fully_funded", "partially_funded", "unfunded", "unknown"]
SortOption = Literal["relevance", "deadline", "newest"]


class CategoryRef(BaseModel):
    name: str
    slug: str


class OpportunitySummary(BaseModel):
    """One card in the search results."""
    model_config = ConfigDict(from_attributes=True)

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
    is_saved: bool = False


class Page(BaseModel):
    items: list[OpportunitySummary]
    total: int
    page: int
    page_size: int
    pages: int


class EligibilityRuleOut(BaseModel):
    rule_type: str
    operator: str
    value_numeric: Decimal | None
    value_scale: Decimal | None
    value_text: str | None
    is_mandatory: bool
    description: str
    countries: list[str]
    source_url: str | None


class SourceOut(BaseModel):
    url: str
    source_type: str
    title: str | None
    is_primary: bool
    last_checked_at: datetime | None


class OpportunityDetail(OpportunitySummary):
    description: str
    benefits_text: str | None
    application_url: str
    organization_website: str | None
    last_verified_at: datetime | None
    published_at: datetime | None
    degree_levels: list[str]
    fields: list[str]
    eligibility_rules: list[EligibilityRuleOut]
    sources: list[SourceOut]
    application_id: int | None = None  # set when the logged-in student already tracks this listing


class FilterOption(BaseModel):
    value: str
    label: str
    count: int


class FilterOptions(BaseModel):
    categories: list[FilterOption]
    countries: list[FilterOption]
    funding_types: list[FilterOption]
    degree_levels: list[FilterOption]


class SavedOpportunity(OpportunitySummary):
    saved_at: datetime


class SaveResult(BaseModel):
    opportunity_id: int
    saved: bool
