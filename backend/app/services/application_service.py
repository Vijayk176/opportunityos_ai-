"""Application command center: business rules + transaction boundaries.

ACID in practice: every write below follows the same pattern

    try:
        change the application row
        insert an application_events row (history the student sees)
        insert an audit_logs row (tamper-proof record)
        db.commit()            <- all three become permanent together
    except:
        db.rollback()          <- or none of them happen
        raise
"""
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.repositories import application_repository as repo
from app.repositories import opportunity_repository
from app.schemas.application import (
    ApplicationDetail, ApplicationStats, ApplicationSummary, ApplicationUpdate, StatusChange, TaskCreate, TaskUpdate,
)
from app.services import audit

# Allowed status moves (a small state machine). Final states have no way out.
TRANSITIONS: dict[str, tuple[str, ...]] = {
    "interested": ("planning", "in_progress", "submitted", "withdrawn"),
    "planning": ("interested", "in_progress", "submitted", "withdrawn"),
    "in_progress": ("planning", "submitted", "withdrawn"),
    "submitted": ("interview", "accepted", "rejected", "withdrawn"),
    "interview": ("accepted", "rejected", "withdrawn"),
    "accepted": (),
    "rejected": (),
    "withdrawn": ("interested", "planning"),
}
ACTIVE_STATUSES = ("interested", "planning", "in_progress", "submitted", "interview")


class ApplicationNotFoundError(Exception):
    pass


class OpportunityUnavailableError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class AlreadyTrackingError(Exception):
    def __init__(self, application_id: int) -> None:
        super().__init__(application_id)
        self.application_id = application_id


class InvalidTransitionError(Exception):
    def __init__(self, from_status: str, to_status: str) -> None:
        super().__init__(f"Cannot move an application from '{from_status}' to '{to_status}'.")
        self.message = str(self)


class StaleVersionError(Exception):
    """Optimistic concurrency conflict: the row changed after the client read it."""


def _transaction(db: Session, work: Any) -> Any:
    try:
        result = work()
        db.commit()
        return result
    except Exception:
        db.rollback()
        raise


# ---------- reads ----------

def list_applications(db: Session, user_id: int, status: str | None) -> list[ApplicationSummary]:
    return [ApplicationSummary.model_validate(r) for r in repo.list_for_user(db, user_id, status)]


def get_detail(db: Session, user_id: int, application_id: int) -> ApplicationDetail:
    row = repo.get_for_user(db, user_id, application_id)
    if row is None:
        raise ApplicationNotFoundError
    row["allowed_next_statuses"] = list(TRANSITIONS[row["status"]])
    row["events"] = repo.events(db, application_id)
    row["tasks"] = repo.tasks(db, application_id)
    return ApplicationDetail.model_validate(row)


def get_stats(db: Session, user_id: int) -> ApplicationStats:
    data = repo.stats(db, user_id)
    total = sum(s["count"] for s in data["by_status"])
    active = sum(s["count"] for s in data["by_status"] if s["status"] in ACTIVE_STATUSES)
    return ApplicationStats.model_validate({**data, "total": total, "active": active})


# ---------- writes (each one is a single transaction) ----------

def create(db: Session, user_id: int, opportunity_id: int, status: str) -> int:
    opportunity = opportunity_repository.get_public_brief(db, opportunity_id)
    if opportunity is None:
        raise OpportunityUnavailableError("Opportunity not found.")
    if opportunity["is_expired"]:
        raise OpportunityUnavailableError("This opportunity has closed, so a new application cannot be started.")
    existing = repo.find_existing(db, user_id, opportunity_id)
    if existing is not None:
        raise AlreadyTrackingError(existing)

    def work() -> int:
        app_id = repo.insert(db, user_id, opportunity_id, status)
        repo.add_event(db, app_id, user_id, "created", to_status=status, message="Started tracking this opportunity.")
        audit.record(db, actor_user_id=user_id, action="application_created", entity_type="application",
                     entity_id=app_id, new_data={"opportunity_id": opportunity_id, "status": status})
        return app_id

    try:
        return _transaction(db, work)
    except IntegrityError:
        # Two clicks at the same moment: the UNIQUE (user_id, opportunity_id) constraint stops the second insert.
        existing = repo.find_existing(db, user_id, opportunity_id)
        if existing is None:
            raise
        raise AlreadyTrackingError(existing) from None


def change_status(db: Session, user_id: int, application_id: int, change: StatusChange) -> None:
    current = repo.get_status_and_version(db, user_id, application_id)
    if current is None:
        raise ApplicationNotFoundError
    if change.to_status not in TRANSITIONS[current["status"]]:
        raise InvalidTransitionError(current["status"], change.to_status)

    def work() -> None:
        updated = repo.update_status(db, user_id, application_id, change.to_status, change.version)
        if updated is None:
            raise StaleVersionError
        repo.add_event(db, application_id, user_id, "status_changed",
                       from_status=current["status"], to_status=change.to_status, message=change.message)
        audit.record(db, actor_user_id=user_id, action="application_status_changed", entity_type="application",
                     entity_id=application_id,
                     old_data={"status": current["status"], "version": change.version},
                     new_data={"status": change.to_status, "version": updated["version"]})

    _transaction(db, work)


def update(db: Session, user_id: int, application_id: int, data: ApplicationUpdate) -> None:
    current = repo.get_status_and_version(db, user_id, application_id)
    if current is None:
        raise ApplicationNotFoundError
    fields = data.model_fields_set & {"notes", "personal_deadline", "outcome_note"}
    changes = {f: getattr(data, f) for f in fields}
    for key in ("notes", "outcome_note"):
        if key in changes and isinstance(changes[key], str):
            changes[key] = changes[key].strip() or None
    changes = {k: v for k, v in changes.items() if v != current[k]}
    if not changes:
        return

    def work() -> None:
        if repo.update_fields(db, user_id, application_id, data.version, changes) is None:
            raise StaleVersionError
        if "personal_deadline" in changes:
            new = changes["personal_deadline"]
            repo.add_event(db, application_id, user_id, "deadline_changed",
                           message=f"Target date set to {new.isoformat()}." if new else "Target date removed.")
        if "notes" in changes or "outcome_note" in changes:
            repo.add_event(db, application_id, user_id, "note_updated", message="Notes updated.")
        audit.record(db, actor_user_id=user_id, action="application_updated", entity_type="application",
                     entity_id=application_id,
                     old_data={k: (str(current[k]) if current[k] is not None else None) for k in changes},
                     new_data={k: (str(v) if v is not None else None) for k, v in changes.items()})

    _transaction(db, work)


def delete(db: Session, user_id: int, application_id: int) -> None:
    def work() -> None:
        removed = repo.delete(db, user_id, application_id)  # events and tasks go too (ON DELETE CASCADE)
        if removed is None:
            raise ApplicationNotFoundError
        audit.record(db, actor_user_id=user_id, action="application_deleted", entity_type="application",
                     entity_id=application_id,
                     old_data={"opportunity_id": removed["opportunity_id"], "status": removed["status"]})

    _transaction(db, work)


def add_task(db: Session, user_id: int, application_id: int, data: TaskCreate) -> int:
    if repo.get_status_and_version(db, user_id, application_id) is None:
        raise ApplicationNotFoundError

    def work() -> int:
        task_id = repo.insert_task(db, application_id, data.title, data.task_type, data.is_required, data.due_date)
        repo.add_event(db, application_id, user_id, "task_added", message=data.title)
        return task_id

    return _transaction(db, work)


def update_task(db: Session, user_id: int, application_id: int, task_id: int, data: TaskUpdate) -> None:
    task = repo.get_task(db, user_id, application_id, task_id)
    if task is None:
        raise ApplicationNotFoundError
    changes = {f: getattr(data, f) for f in data.model_fields_set & {"is_done", "title", "due_date"}}
    if "is_done" in changes and changes["is_done"] is None:
        del changes["is_done"]
    if "title" in changes:
        if changes["title"] is None or not changes["title"].strip():
            del changes["title"]
        else:
            changes["title"] = " ".join(changes["title"].split())

    def work() -> None:
        repo.update_task(db, task_id, changes)
        if changes.get("is_done") and not task["is_done"]:
            repo.add_event(db, application_id, user_id, "task_completed", message=task["title"])

    _transaction(db, work)


def delete_task(db: Session, user_id: int, application_id: int, task_id: int) -> None:
    if repo.get_task(db, user_id, application_id, task_id) is None:
        raise ApplicationNotFoundError
    _transaction(db, lambda: repo.delete_task(db, task_id))
