"""Application command center: track, move through stages, checklist tasks, history."""
from fastapi import APIRouter, HTTPException, Response, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.application import (
    ApplicationCreate, ApplicationDetail, ApplicationStats, ApplicationStatus, ApplicationSummary,
    ApplicationUpdate, StatusChange, TaskCreate, TaskUpdate,
)
from app.services import application_service as service
from app.services.application_service import (
    AlreadyTrackingError, ApplicationNotFoundError, InvalidTransitionError, OpportunityUnavailableError,
    StaleVersionError,
)

router = APIRouter(prefix="/applications", tags=["applications"])

# Another student's application answers 404 (not 403), so ids cannot be probed.
_NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
_STALE = HTTPException(
    status_code=status.HTTP_409_CONFLICT,
    detail="This application was changed somewhere else (another tab or device). Reload and try again.",
)


@router.get("", response_model=list[ApplicationSummary])
def list_applications(db: DbSession, user: CurrentUser, status: ApplicationStatus | None = None) -> list[ApplicationSummary]:
    return service.list_applications(db, user.id, status)


@router.get("/stats", response_model=ApplicationStats)
def application_stats(db: DbSession, user: CurrentUser) -> ApplicationStats:
    """Dashboard numbers, calculated from the student's own rows."""
    return service.get_stats(db, user.id)


@router.post("", response_model=ApplicationDetail, status_code=status.HTTP_201_CREATED)
def create_application(body: ApplicationCreate, db: DbSession, user: CurrentUser) -> ApplicationDetail:
    try:
        app_id = service.create(db, user.id, body.opportunity_id, body.status)
    except OpportunityUnavailableError as exc:
        raise HTTPException(status_code=422, detail=exc.message) from None
    except AlreadyTrackingError as exc:
        raise HTTPException(
            status_code=409,
            detail={"message": "You are already tracking this opportunity.", "application_id": exc.application_id},
        ) from None
    return service.get_detail(db, user.id, app_id)


@router.get("/{application_id}", response_model=ApplicationDetail)
def get_application(application_id: int, db: DbSession, user: CurrentUser) -> ApplicationDetail:
    try:
        return service.get_detail(db, user.id, application_id)
    except ApplicationNotFoundError:
        raise _NOT_FOUND from None


@router.post("/{application_id}/status", response_model=ApplicationDetail)
def change_status(application_id: int, body: StatusChange, db: DbSession, user: CurrentUser) -> ApplicationDetail:
    try:
        service.change_status(db, user.id, application_id, body)
    except ApplicationNotFoundError:
        raise _NOT_FOUND from None
    except InvalidTransitionError as exc:
        raise HTTPException(status_code=422, detail=exc.message) from None
    except StaleVersionError:
        raise _STALE from None
    return service.get_detail(db, user.id, application_id)


@router.patch("/{application_id}", response_model=ApplicationDetail)
def update_application(application_id: int, body: ApplicationUpdate, db: DbSession, user: CurrentUser) -> ApplicationDetail:
    try:
        service.update(db, user.id, application_id, body)
    except ApplicationNotFoundError:
        raise _NOT_FOUND from None
    except StaleVersionError:
        raise _STALE from None
    return service.get_detail(db, user.id, application_id)


@router.delete("/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(application_id: int, db: DbSession, user: CurrentUser) -> Response:
    try:
        service.delete(db, user.id, application_id)
    except ApplicationNotFoundError:
        raise _NOT_FOUND from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{application_id}/tasks", response_model=ApplicationDetail, status_code=status.HTTP_201_CREATED)
def add_task(application_id: int, body: TaskCreate, db: DbSession, user: CurrentUser) -> ApplicationDetail:
    try:
        service.add_task(db, user.id, application_id, body)
    except ApplicationNotFoundError:
        raise _NOT_FOUND from None
    return service.get_detail(db, user.id, application_id)


@router.patch("/{application_id}/tasks/{task_id}", response_model=ApplicationDetail)
def update_task(application_id: int, task_id: int, body: TaskUpdate, db: DbSession, user: CurrentUser) -> ApplicationDetail:
    try:
        service.update_task(db, user.id, application_id, task_id, body)
    except ApplicationNotFoundError:
        raise _NOT_FOUND from None
    return service.get_detail(db, user.id, application_id)


@router.delete("/{application_id}/tasks/{task_id}", response_model=ApplicationDetail)
def delete_task(application_id: int, task_id: int, db: DbSession, user: CurrentUser) -> ApplicationDetail:
    try:
        service.delete_task(db, user.id, application_id, task_id)
    except ApplicationNotFoundError:
        raise _NOT_FOUND from None
    return service.get_detail(db, user.id, application_id)
