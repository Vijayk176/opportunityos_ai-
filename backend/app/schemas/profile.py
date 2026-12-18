"""Student profile + eligibility schemas."""
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

CountryCode = Field(pattern=r"^[A-Z]{2}$")


class ProfileBase(BaseModel):
    degree_level_code: str | None = Field(default=None, max_length=30)
    academic_field_slug: str | None = Field(default=None, max_length=140)
    institution_name: str | None = Field(default=None, max_length=200)
    cgpa: Decimal | None = Field(default=None, ge=0, max_digits=4, decimal_places=2)
    cgpa_scale: Literal["4.00", "5.00", "10.00"] = "4.00"
    graduation_year: int | None = Field(default=None, ge=1990, le=2100)
    nationality_code: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    residence_country_code: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    interests_text: str | None = Field(default=None, max_length=2000)
    preferred_countries: list[str] = Field(default_factory=list, max_length=15)
    preferred_categories: list[str] = Field(default_factory=list, max_length=12)
    funding_preference: Literal["any", "fully_funded", "partially_funded"] = "any"


class ProfileUpdate(ProfileBase):
    """PUT = the whole profile is replaced by what is sent (empty value = clear it)."""

    @field_validator("institution_name", "interests_text", "degree_level_code", "academic_field_slug")
    @classmethod
    def _blank_to_none(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = " ".join(value.split()) if "\n" not in value else value.strip()
        return value or None

    @field_validator("nationality_code", "residence_country_code", mode="before")
    @classmethod
    def _upper_or_none(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper() or None
        return value

    @field_validator("preferred_countries")
    @classmethod
    def _countries(cls, value: list[str]) -> list[str]:
        cleaned = sorted({v.strip().upper() for v in value if v.strip()})
        for code in cleaned:
            if len(code) != 2 or not code.isalpha():
                raise ValueError(f"'{code}' is not a 2-letter country code.")
        return cleaned

    @field_validator("preferred_categories")
    @classmethod
    def _categories(cls, value: list[str]) -> list[str]:
        return sorted({v.strip() for v in value if v.strip()})

    @model_validator(mode="after")
    def _cgpa_within_scale(self) -> "ProfileUpdate":
        if self.cgpa is not None and self.cgpa > Decimal(self.cgpa_scale):
            raise ValueError(f"CGPA cannot be higher than the scale ({self.cgpa_scale}).")
        return self


class ProfileOut(ProfileBase):
    full_name: str
    email: str
    completeness: int  # 0-100, from the fields the eligibility engine uses
    missing_fields: list[str]


class Option(BaseModel):
    value: str
    label: str


class ProfileOptions(BaseModel):
    degree_levels: list[Option]
    fields: list[Option]
    countries: list[Option]
    categories: list[Option]


class EligibilityCheckOut(BaseModel):
    key: str
    label: str
    status: Literal["satisfied", "failed", "unknown"]
    is_mandatory: bool
    requirement: str
    explanation: str
    source_url: str | None


class EligibilityOut(BaseModel):
    opportunity_id: int
    verdict: Literal["eligible", "possibly_eligible", "not_eligible"]
    summary: str
    counts: dict[str, int]
    checks: list[EligibilityCheckOut]
    missing_profile_fields: list[str]
