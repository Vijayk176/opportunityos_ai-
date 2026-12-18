"""Admin analytics response (all values computed from database rows)."""
from datetime import date

from pydantic import BaseModel


class WeekActivity(BaseModel):
    week_start: date
    new_students: int
    applications_started: int
    applications_submitted: int
    total_students: int


class StatusCount(BaseModel):
    status: str
    count: int


class CategoryCount(BaseModel):
    category: str
    open: int
    expired: int
    in_preparation: int


class WeekDeadlines(BaseModel):
    week_start: date
    closing: int


class InterestRow(BaseModel):
    id: int
    title: str
    slug: str
    saves: int
    applications: int
    rank: int


class NotificationTotals(BaseModel):
    total: int
    read: int
    deadline_reminders: int
    last_7_days: int


class PlatformAnalytics(BaseModel):
    weeks: int
    weekly: list[WeekActivity]
    application_funnel: list[StatusCount]
    listings_by_category: list[CategoryCount]
    deadlines_by_week: list[WeekDeadlines]
    most_interest: list[InterestRow]
    notifications: NotificationTotals
    sample_data_only: bool
