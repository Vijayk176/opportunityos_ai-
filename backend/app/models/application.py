"""Saved opportunities, applications, their event history and checklist tasks."""
from datetime import date, datetime

from sqlalchemy import (
    BigInteger, Boolean, CheckConstraint, Date, DateTime, ForeignKey, Identity, Index, Integer,
    String, Text, UniqueConstraint, func, text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin, TimestampMixin

APPLICATION_STATUSES = (
    "interested", "planning", "in_progress", "submitted",
    "interview", "accepted", "rejected", "withdrawn",
)
_STATUS_SQL = ", ".join(f"'{s}'" for s in APPLICATION_STATUSES)


class SavedOpportunity(Base):
    __tablename__ = "saved_opportunities"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    opportunity_id: Mapped[int] = mapped_column(
        ForeignKey("opportunities.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    saved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Application(TimestampMixin, Base):
    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("user_id", "opportunity_id"),  # one application per student per opportunity
        CheckConstraint(f"status IN ({_STATUS_SQL})", name="status_valid"),
        CheckConstraint(
            "status NOT IN ('submitted', 'interview', 'accepted', 'rejected') OR submitted_at IS NOT NULL",
            name="submitted_before_outcome",
        ),
        CheckConstraint("version >= 1", name="version_positive"),
        Index("ix_applications_user_status", "user_id", "status"),
        Index("ix_applications_user_updated", "user_id", text("updated_at DESC")),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    opportunity_id: Mapped[int] = mapped_column(
        ForeignKey("opportunities.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="interested")
    personal_deadline: Mapped[date | None] = mapped_column(Date)
    notes: Mapped[str | None] = mapped_column(Text)
    outcome_note: Mapped[str | None] = mapped_column(Text)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")


class ApplicationEvent(CreatedAtMixin, Base):
    __tablename__ = "application_events"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('created', 'status_changed', 'note_updated', 'task_added', "
            "'task_completed', 'deadline_changed')",
            name="event_type_valid",
        ),
        CheckConstraint(
            "event_type <> 'status_changed' OR (from_status IS NOT NULL AND to_status IS NOT NULL "
            "AND from_status <> to_status)",
            name="status_change_is_real",
        ),
        Index("ix_application_events_app_created", "application_id", text("created_at DESC")),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(Text, nullable=False)
    from_status: Mapped[str | None] = mapped_column(Text)
    to_status: Mapped[str | None] = mapped_column(Text)
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    message: Mapped[str | None] = mapped_column(Text)


class ApplicationTask(TimestampMixin, Base):
    __tablename__ = "application_tasks"
    __table_args__ = (
        CheckConstraint("task_type IN ('task', 'document')", name="task_type_valid"),
        CheckConstraint("is_done = (completed_at IS NOT NULL)", name="done_matches_completed_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    task_type: Mapped[str] = mapped_column(Text, nullable=False, server_default="task")
    is_required: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    due_date: Mapped[date | None] = mapped_column(Date)
    is_done: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
