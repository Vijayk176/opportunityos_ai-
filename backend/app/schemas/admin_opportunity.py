"""Schemas for administrators: editing listings, publishing, verification, sources and documents."""
from datetime import datetime
from decimal import Decimal
from typing import Literal
from zoneinfo import available_timezones

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.opportunity import FundingType

ListingStatus = Literal["draft", "under_review", "published", "archived"]
VerificationStatus = Literal["unverified", "verified", "needs_review"]
RuleType = Literal["min_cgpa", "nationality", "residency", "max_age", "language", "work_experience", "other"]
Operator = Literal["gte", "lte", "in", "not_in", "text"]
SourceType = Literal["official_webpage", "official_pdf", "announcement", "other"]

_TIMEZONES = available_timezones()


def _blank_to_none(v: str | None) -> str | None:
    if v is None:
        return None
    v = " ".join(v.split()) if "\n" not in v else v.strip()
    return v or None


class RuleIn(BaseModel):
    rule_type: RuleType
    operator: Operator
    value_numeric: Decimal | None = Field(default=None, ge=0, le=9999)
    value_scale: Decimal | None = Field(default=None, gt=0, le=100)
    value_text: str | None = Field(default=None, max_length=200)
    is_mandatory: bool = True
    description: str = Field(min_length=5, max_length=500)
    countries: list[str] = []

    @field_validator("countries")
    @classmethod
    def upper(cls, v: list[str]) -> list[str]:
        return sorted({c.strip().upper() for c in v if c.strip()})

    @model_validator(mode="after")
    def consistent(self) -> "RuleIn":
        # The same rules as the CHECK constraints, checked early to give a readable message.
        if self.rule_type == "min_cgpa" and (self.operator != "gte" or self.value_numeric is None
                                             or self.value_scale is None):
            raise ValueError("A minimum CGPA rule needs operator 'gte', a value and a scale.")
        if self.rule_type == "min_cgpa" and self.value_numeric > self.value_scale:
            raise ValueError("The minimum CGPA cannot be higher than the scale.")
        if self.rule_type in ("nationality", "residency"):
            if self.operator not in ("in", "not_in") or not self.countries:
                raise ValueError("A nationality/residency rule needs 'in' or 'not_in' and at least one country.")
        elif self.countries:
            raise ValueError("Only nationality and residency rules can list countries.")
        if self.rule_type == "max_age" and (self.operator != "lte" or self.value_numeric is None):
            raise ValueError("A maximum age rule needs operator 'lte' and a value.")
        return self


class OpportunityIn(BaseModel):
    title: str = Field(min_length=5, max_length=250)
    summary: str | None = Field(default=None, max_length=500)
    description: str = Field(min_length=20, max_length=20000)
    category_slug: str
    organization_id: int
    country_code: str | None = Field(default=None, min_length=2, max_length=2)
    location_text: str | None = Field(default=None, max_length=200)
    is_remote: bool = False
    funding_type: FundingType = "unknown"
    benefits_text: str | None = Field(default=None, max_length=5000)
    deadline_at: datetime | None = None
    deadline_timezone: str | None = None
    is_rolling: bool = False
    application_url: str = Field(max_length=2000, pattern=r"^https?://\S+$")
    degree_levels: list[str] = []
    field_slugs: list[str] = []
    rules: list[RuleIn] = Field(default=[], max_length=20)

    _clean = field_validator("summary", "location_text", "benefits_text", "deadline_timezone",
                             mode="before")(classmethod(lambda cls, v: _blank_to_none(v)))

    @field_validator("title")
    @classmethod
    def squash(cls, v: str) -> str:
        return " ".join(v.split())

    @field_validator("country_code")
    @classmethod
    def country_upper(cls, v: str | None) -> str | None:
        return v.upper() if v else None

    @field_validator("deadline_timezone")
    @classmethod
    def valid_tz(cls, v: str | None) -> str | None:
        if v is not None and v not in _TIMEZONES:
            raise ValueError("Unknown time zone. Use a name like Asia/Karachi or Europe/Berlin.")
        return v

    @field_validator("deadline_at")
    @classmethod
    def aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("The deadline must include a time zone offset.")
        return v

    @model_validator(mode="after")
    def deadline_or_rolling(self) -> "OpportunityIn":
        if self.is_rolling and self.deadline_at is not None:
            raise ValueError("A rolling opportunity has no fixed deadline. Remove the deadline or untick rolling.")
        return self


class OpportunityUpdate(OpportunityIn):
    version: int = Field(ge=1)  # the version the admin loaded; a different current version means a conflict


class StatusChangeIn(BaseModel):
    to_status: ListingStatus
    version: int = Field(ge=1)


class VerificationIn(BaseModel):
    action: Literal["verified", "marked_needs_review", "unverified"]
    note: str = Field(min_length=5, max_length=1000)
    source_id: int | None = None
    version: int = Field(ge=1)


class SourceIn(BaseModel):
    url: str = Field(max_length=2000, pattern=r"^https?://\S+$")
    source_type: SourceType
    title: str | None = Field(default=None, max_length=250)
    is_primary: bool = False


class SourceOut(BaseModel):
    id: int
    url: str
    source_type: SourceType
    title: str | None
    is_primary: bool
    last_checked_at: datetime | None


class RuleOut(RuleIn):
    id: int


class VerificationEventOut(BaseModel):
    id: int
    action: str
    note: str | None
    field_name: str | None
    old_value: str | None
    new_value: str | None
    admin_name: str
    source_url: str | None
    created_at: datetime


class AdminOpportunityRow(BaseModel):
    id: int
    slug: str
    title: str
    status: ListingStatus
    verification_status: VerificationStatus
    version: int
    organization_name: str
    category_name: str
    deadline_at: datetime | None
    is_rolling: bool
    is_sample_data: bool
    document_count: int
    application_count: int
    updated_at: datetime


class AdminOpportunityDetail(BaseModel):
    id: int
    slug: str
    title: str
    summary: str | None
    description: str
    category_slug: str
    organization_id: int
    country_code: str | None
    location_text: str | None
    is_remote: bool
    funding_type: FundingType
    benefits_text: str | None
    deadline_at: datetime | None
    deadline_timezone: str | None
    is_rolling: bool
    application_url: str
    status: ListingStatus
    verification_status: VerificationStatus
    last_verified_at: datetime | None
    published_at: datetime | None
    is_sample_data: bool
    version: int
    updated_at: datetime
    embedding_model: str | None
    degree_levels: list[str]
    field_slugs: list[str]
    rules: list[RuleOut]
    sources: list[SourceOut]
    verification_events: list[VerificationEventOut]
    allowed_status_changes: list[ListingStatus]


class Option(BaseModel):
    value: str
    label: str


class AdminReference(BaseModel):
    organizations: list[Option]
    categories: list[Option]
    degree_levels: list[Option]
    fields: list[Option]
    countries: list[Option]


class AdminDocumentRow(BaseModel):
    id: int
    original_filename: str
    opportunity_id: int | None
    opportunity_title: str | None
    page_count: int | None
    chunk_count: int
    file_size_bytes: int
    processing_status: str
    review_status: Literal["pending", "approved", "rejected"]
    uploaded_by_name: str
    created_at: datetime


class DocumentReviewIn(BaseModel):
    review_status: Literal["approved", "rejected"]


class AdminOverviewOut(BaseModel):
    users_by_role: dict[str, int]
    listings_by_status: dict[str, int]
    listings_by_verification: dict[str, int]
    published_needing_review: int
    documents_by_review: dict[str, int]
    applications_total: int
    deadlines_next_14_days: int
