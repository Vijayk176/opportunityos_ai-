"""Opportunity discovery (public) and saved opportunities (logged-in students)."""
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, status

from app.api.deps import CurrentUser, DbSession, OptionalUser
from app.repositories.opportunity_repository import PAGE_SIZE_MAX, SearchFilters
from app.schemas.opportunity import (
    FilterOptions, FundingType, OpportunityDetail, Page, SavedOpportunity, SaveResult, SortOption,
)
from app.services import opportunity_service
from app.services.opportunity_service import OpportunityNotFoundError

router = APIRouter(tags=["opportunities"])

_NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Opportunity not found.")


@router.get("/opportunities", response_model=Page)
def search_opportunities(
    db: DbSession,
    user: OptionalUser,
    q: Annotated[str | None, Query(max_length=200, description="Keywords, e.g. 'machine learning germany'")] = None,
    category: Annotated[str | None, Query(max_length=100)] = None,
    country: Annotated[str | None, Query(pattern=r"^[A-Za-z]{2}$")] = None,
    funding: FundingType | None = None,
    degree: Annotated[str | None, Query(max_length=30)] = None,
    field: Annotated[str | None, Query(max_length=140)] = None,
    remote: bool | None = None,
    include_expired: bool = False,
    sort: SortOption = "relevance",
    page: Annotated[int, Query(ge=1, le=10_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=PAGE_SIZE_MAX)] = 12,
) -> Page:
    filters = SearchFilters(
        q=(q or "").strip() or None, category=category or None, country=country or None,
        funding=funding, degree=degree or None, field=field or None, remote=remote,
        include_expired=include_expired,
    )
    return opportunity_service.search(db, filters, sort, page, page_size, user.id if user else None)


@router.get("/opportunities/filters", response_model=FilterOptions)
def filter_options(db: DbSession) -> FilterOptions:
    """Options + counts for the filter bar, computed from real published listings."""
    return opportunity_service.get_filter_options(db)


@router.get("/opportunities/{slug}", response_model=OpportunityDetail)
def opportunity_detail(slug: str, db: DbSession, user: OptionalUser) -> OpportunityDetail:
    try:
        return opportunity_service.get_detail(db, slug, user.id if user else None)
    except OpportunityNotFoundError:
        raise _NOT_FOUND from None


@router.get("/me/saved", response_model=list[SavedOpportunity])
def my_saved(db: DbSession, user: CurrentUser) -> list[SavedOpportunity]:
    return opportunity_service.list_saved(db, user.id)


@router.put("/me/saved/{opportunity_id}", response_model=SaveResult)
def save_opportunity(opportunity_id: int, db: DbSession, user: CurrentUser) -> SaveResult:
    """PUT is idempotent: saving the same item twice leaves exactly one saved row."""
    try:
        opportunity_service.save(db, user.id, opportunity_id)
    except OpportunityNotFoundError:
        raise _NOT_FOUND from None
    return SaveResult(opportunity_id=opportunity_id, saved=True)


@router.delete("/me/saved/{opportunity_id}", status_code=status.HTTP_204_NO_CONTENT)
def unsave_opportunity(opportunity_id: int, db: DbSession, user: CurrentUser) -> Response:
    opportunity_service.unsave(db, user.id, opportunity_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
