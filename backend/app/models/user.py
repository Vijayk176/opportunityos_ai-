"""Users, student profiles, preferences and preference junction tables."""
from datetime import datetime
from decimal import Decimal

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Identity, Index,
    Numeric, SmallInteger, String, Text, func, text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin

EMBEDDING_DIM = 384  # verified against the chosen model in Phase 8


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('student', 'admin')", name="role_valid"),
        # Case-insensitive uniqueness: Ali@x.com and ali@x.com are the same account
        Index("uq_users_email_lower", func.lower(text("email")), unique=True),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(Text, nullable=False, server_default="student")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class StudentProfile(Base):
    __tablename__ = "student_profiles"
    __table_args__ = (
        CheckConstraint("cgpa_scale IN (4.00, 5.00, 10.00)", name="cgpa_scale_valid"),
        CheckConstraint("cgpa IS NULL OR (cgpa >= 0 AND cgpa <= cgpa_scale)", name="cgpa_in_range"),
        CheckConstraint(
            "graduation_year IS NULL OR graduation_year BETWEEN 1990 AND 2100",
            name="graduation_year_range",
        ),
    )

    # Shared primary key = enforced 1:1 with users
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    degree_level_code: Mapped[str | None] = mapped_column(ForeignKey("degree_levels.code"), index=True)
    academic_field_id: Mapped[int | None] = mapped_column(ForeignKey("academic_fields.id"), index=True)
    institution_name: Mapped[str | None] = mapped_column(String(200))
    cgpa: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))  # NULL = unknown, not zero
    cgpa_scale: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False, server_default="4.00")
    graduation_year: Mapped[int | None] = mapped_column(SmallInteger)
    nationality_code: Mapped[str | None] = mapped_column(ForeignKey("countries.code"))
    residence_country_code: Mapped[str | None] = mapped_column(ForeignKey("countries.code"))
    interests_text: Mapped[str | None] = mapped_column(Text)
    interests_embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class UserPreference(Base):
    __tablename__ = "user_preferences"
    __table_args__ = (
        CheckConstraint(
            "funding_preference IN ('any', 'fully_funded', 'partially_funded')",
            name="funding_preference_valid",
        ),
        CheckConstraint("reminder_days_before BETWEEN 0 AND 90", name="reminder_days_range"),
    )

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    funding_preference: Mapped[str] = mapped_column(Text, nullable=False, server_default="any")
    preferred_language: Mapped[str | None] = mapped_column(String(10))
    reminder_days_before: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="7")
    in_app_notifications: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    email_notifications: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class StudentPreferredCountry(Base):
    __tablename__ = "student_preferred_countries"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("student_profiles.user_id", ondelete="CASCADE"), primary_key=True
    )
    country_code: Mapped[str] = mapped_column(ForeignKey("countries.code"), primary_key=True)


class StudentPreferredCategory(Base):
    __tablename__ = "student_preferred_categories"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("student_profiles.user_id", ondelete="CASCADE"), primary_key=True
    )
    category_id: Mapped[int] = mapped_column(ForeignKey("opportunity_categories.id"), primary_key=True)
