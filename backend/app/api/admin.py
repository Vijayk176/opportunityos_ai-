"""Administrator-only endpoints (role-based access control: students get 403 from require_admin)."""
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.ai.embeddings import EmbeddingProvider, get_provider
from app.api.deps import AdminUser, DbSession
from app.rag import storage
from app.repositories import admin_opportunity_repository as repo
from app.schemas.admin_opportunity import (
    AdminDocumentRow,
    AdminOpportunityDetail,
    AdminOpportunityRow,
    AdminOverviewOut,
    AdminReference,
    DocumentReviewIn,
    ListingStatus,
    OpportunityIn,
    OpportunityUpdate,
    SourceIn,
    StatusChangeIn,
    VerificationIn,
)
from app.repositories.analytics_repository import platform_analytics
from app.schemas.analytics import PlatformAnalytics
from app.schemas.notification import GeneratedCount
from app.services import admin_opportunity_service as svc
from app.services import notification_service

router = APIRouter(prefix="/admin", tags=["admin"])


def optional_provider() -> EmbeddingProvider | None:
    """Saving a listing must never fail just because the AI model is unavailable: then re-embedding waits."""
    try:
        return get_provider()
    except Exception:  # noqa: BLE001
        return None


Provider = Annotated[EmbeddingProvider | None, Depends(optional_provider)]


def _call(fn: Any, *args: Any) -> Any:
    """Map service errors to HTTP status codes in one place."""
    try:
        return fn(*args)
    except svc.NotFoundError:
        raise HTTPException(status_code=404, detail="Not found.") from None
    except svc.ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.message) from None
    except svc.StaleVersionError as exc:
        raise HTTPException(status_code=409, detail={
            "message": "Someone else saved this listing after you opened it. Your changes were NOT saved. "
                       "Reload to see the latest version, then apply your changes again.",
            "current_version": exc.current_version,
            "updated_at": exc.updated_at.isoformat() if exc.updated_at else None,
            "updated_by": exc.updated_by,
        }) from None


@router.get("/overview", response_model=AdminOverviewOut)
def overview(_admin: AdminUser, db: DbSession) -> dict:
    """Counts computed live from the database."""
    return svc.overview(db)


@router.get("/analytics", response_model=PlatformAnalytics)
def analytics(_admin: AdminUser, db: DbSession) -> dict:
    """Charts for the admin analytics page. Nothing here is hardcoded: every value is a SQL aggregate."""
    return platform_analytics(db)


@router.post("/notifications/run", response_model=GeneratedCount)
def run_notifications(admin: AdminUser, db: DbSession) -> dict:
    """Create every deadline reminder that is due for all students. Safe to press repeatedly."""
    return {"created": notification_service.run_for_everyone(db, admin.id)}


@router.get("/reference", response_model=AdminReference)
def reference(_admin: AdminUser, db: DbSession) -> dict:
    return repo.reference(db)


@router.get("/opportunities", response_model=list[AdminOpportunityRow])
def list_opportunities(_admin: AdminUser, db: DbSession, status_filter: Annotated[ListingStatus | None,
                       Query(alias="status")] = None, q: Annotated[str | None, Query(max_length=100)] = None) -> list:
    return repo.list_rows(db, status_filter, q.strip() if q and q.strip() else None)


@router.post("/opportunities", response_model=AdminOpportunityDetail, status_code=status.HTTP_201_CREATED)
def create_opportunity(admin: AdminUser, db: DbSession, provider: Provider, body: OpportunityIn) -> dict:
    """New listings always start as an unverified draft."""
    return _call(svc.create, db, provider, admin.id, body)


@router.get("/opportunities/{opportunity_id}", response_model=AdminOpportunityDetail)
def get_opportunity(_admin: AdminUser, db: DbSession, opportunity_id: int) -> dict:
    return _call(svc.detail, db, opportunity_id)


@router.put("/opportunities/{opportunity_id}", response_model=AdminOpportunityDetail)
def update_opportunity(admin: AdminUser, db: DbSession, provider: Provider, opportunity_id: int,
                       body: OpportunityUpdate) -> dict:
    """Send the version you loaded. 409 if someone saved in between (optimistic concurrency control)."""
    return _call(svc.update, db, provider, admin.id, opportunity_id, body)


@router.post("/opportunities/{opportunity_id}/status", response_model=AdminOpportunityDetail)
def change_status(admin: AdminUser, db: DbSession, opportunity_id: int, body: StatusChangeIn) -> dict:
    return _call(svc.change_status, db, admin.id, opportunity_id, body.to_status, body.version)


@router.post("/opportunities/{opportunity_id}/verification", response_model=AdminOpportunityDetail)
def verification(admin: AdminUser, db: DbSession, opportunity_id: int, body: VerificationIn) -> dict:
    """Only a person can verify a listing, against a named official source. Sample data can never be verified."""
    return _call(svc.verify, db, admin.id, opportunity_id, body)


@router.post("/opportunities/{opportunity_id}/sources", response_model=AdminOpportunityDetail,
             status_code=status.HTTP_201_CREATED)
def add_source(admin: AdminUser, db: DbSession, opportunity_id: int, body: SourceIn) -> dict:
    return _call(svc.add_source, db, admin.id, opportunity_id, body)


@router.delete("/opportunities/{opportunity_id}/sources/{source_id}", response_model=AdminOpportunityDetail)
def delete_source(admin: AdminUser, db: DbSession, opportunity_id: int, source_id: int) -> dict:
    return _call(svc.delete_source, db, admin.id, opportunity_id, source_id)


@router.get("/documents", response_model=list[AdminDocumentRow])
def list_documents(_admin: AdminUser, db: DbSession) -> list:
    return svc.list_documents(db)


@router.patch("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def review_document(admin: AdminUser, db: DbSession, document_id: int, body: DocumentReviewIn) -> Response:
    """Rejected documents disappear from the assistant and from download at once."""
    _call(svc.review_document, db, admin.id, document_id, body.review_status)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(admin: AdminUser, db: DbSession, document_id: int) -> Response:
    """Removes the document and its chunks (one transaction), then the file. This cannot be undone."""
    storage_name = _call(svc.delete_document, db, admin.id, document_id)
    storage.path_for(storage_name).unlink(missing_ok=True)  # only after COMMIT succeeded
    return Response(status_code=status.HTTP_204_NO_CONTENT)
