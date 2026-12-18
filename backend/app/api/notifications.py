"""The signed-in user's notifications and reminder preferences."""
from fastapi import APIRouter, HTTPException, Query, Response, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.notification import (
    MarkedCount,
    NotificationFeed,
    NotificationPreferences,
    UnreadCount,
)
from app.services import notification_service as service

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=NotificationFeed)
def list_notifications(db: DbSession, user: CurrentUser, unread_only: bool = False,
                       limit: int = Query(50, ge=1, le=100)) -> dict:
    """Creates any reminders that are now due for this user, then returns the newest first."""
    return service.feed(db, user.id, unread_only=unread_only, limit=limit)


@router.get("/unread-count", response_model=UnreadCount)
def unread_count(db: DbSession, user: CurrentUser) -> dict:
    return {"unread_count": service.unread_count(db, user.id)}


@router.post("/read-all", response_model=MarkedCount)
def read_all(db: DbSession, user: CurrentUser) -> dict:
    return {"marked": service.mark_all_read(db, user.id)}


@router.post("/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
def read_one(notification_id: int, db: DbSession, user: CurrentUser) -> Response:
    # Another user's notification answers 404, the same as a missing one, so ids cannot be probed.
    if not service.mark_read(db, user.id, notification_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/preferences", response_model=NotificationPreferences)
def get_preferences(db: DbSession, user: CurrentUser) -> dict:
    return service.get_preferences(db, user.id)


@router.put("/preferences", response_model=NotificationPreferences)
def put_preferences(body: NotificationPreferences, db: DbSession, user: CurrentUser) -> dict:
    return service.save_preferences(db, user.id, body.reminder_days_before, body.in_app_notifications)
