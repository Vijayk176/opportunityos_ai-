"""Notification API shapes."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

NotificationType = Literal["deadline_upcoming", "reminder", "status_changed", "system"]


class NotificationOut(BaseModel):
    id: int
    type: NotificationType
    title: str
    body: str | None
    link_path: str | None
    is_read: bool
    read_at: datetime | None
    created_at: datetime


class NotificationFeed(BaseModel):
    items: list[NotificationOut]
    unread_count: int


class UnreadCount(BaseModel):
    unread_count: int


class MarkedCount(BaseModel):
    marked: int


class GeneratedCount(BaseModel):
    created: int


class NotificationPreferences(BaseModel):
    reminder_days_before: int = Field(ge=0, le=90)  # mirrors CHECK reminder_days_before BETWEEN 0 AND 90
    in_app_notifications: bool
