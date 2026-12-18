"""Schemas for the application command center."""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

ApplicationStatus = Literal[
    "interested", "planning", "in_progress", "submitted", "interview", "accepted", "rejected", "withdrawn",
]
TaskType = Literal["task", "document"]


def _strip_or_none(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


class ApplicationCreate(BaseModel):
    opportunity_id: int
    status: Literal["interested", "planning", "in_progress"] = "interested"


class StatusChange(BaseModel):
    to_status: ApplicationStatus
    version: int = Field(ge=1, description="The version you last saw (optimistic concurrency control).")
    message: str | None = Field(default=None, max_length=500)

    _strip = field_validator("message")(_strip_or_none)


class ApplicationUpdate(BaseModel):
    """Only the fields that are sent are changed."""
    version: int = Field(ge=1)
    notes: str | None = Field(default=None, max_length=5000)
    personal_deadline: date | None = None
    outcome_note: str | None = Field(default=None, max_length=2000)


class OpportunityBrief(BaseModel):
    id: int
    slug: str
    title: str
    organization_name: str
    category_name: str
    deadline_at: datetime | None
    is_rolling: bool
    is_expired: bool
    days_left: int | None
    is_sample_data: bool


class ApplicationSummary(BaseModel):
    id: int
    status: ApplicationStatus
    personal_deadline: date | None
    submitted_at: datetime | None
    created_at: datetime
    updated_at: datetime
    version: int
    tasks_total: int
    tasks_done: int
    opportunity: OpportunityBrief


class ApplicationEventOut(BaseModel):
    id: int
    event_type: str
    from_status: str | None
    to_status: str | None
    message: str | None
    created_at: datetime


class TaskOut(BaseModel):
    id: int
    title: str
    task_type: TaskType
    is_required: bool
    due_date: date | None
    is_done: bool
    completed_at: datetime | None


class ApplicationDetail(ApplicationSummary):
    notes: str | None
    outcome_note: str | None
    allowed_next_statuses: list[ApplicationStatus]
    events: list[ApplicationEventOut]
    tasks: list[TaskOut]


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    task_type: TaskType = "task"
    is_required: bool = True
    due_date: date | None = None

    @field_validator("title")
    @classmethod
    def _title(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("Title cannot be empty.")
        return value


class TaskUpdate(BaseModel):
    is_done: bool | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    due_date: date | None = None


class StatusCount(BaseModel):
    status: ApplicationStatus
    count: int


class UpcomingDeadline(BaseModel):
    application_id: int
    opportunity_title: str
    kind: Literal["official", "personal", "task"]
    label: str
    due: date
    days_left: int


class ApplicationStats(BaseModel):
    total: int
    active: int
    by_status: list[StatusCount]
    open_tasks: int
    upcoming: list[UpcomingDeadline]
