"""Discovery use-cases: turns repository rows into API schemas and enforces business rules."""
import math
from typing import Any

from sqlalchemy.orm import Session

from app.repositories import opportunity_repository as repo
from app.repositories.opportunity_repository import SearchFilters
from app.schemas.opportunity import (
    FilterOptions, OpportunityDetail, OpportunitySummary, Page, SavedOpportunity,
)

FUNDING_LABELS = {
    "fully_funded": "Fully funded",
    "partially_funded": "Partially funded",
    "unfunded": "Unfunded",
    "unknown": "Funding not stated",
}


class OpportunityNotFoundError(Exception):
    """The opportunity does not exist or is not published."""


def _with_category(row: dict[str, Any]) -> dict[str, Any]:
    row["category"] = {"name": row["category_name"], "slug": row["category_slug"]}
    return row


def search(
    db: Session, filters: SearchFilters, sort: str, page: int, page_size: int, user_id: int | None
) -> Page:
    rows, total = repo.search(db, filters, sort, page, page_size, user_id)
    return Page(
        items=[OpportunitySummary.model_validate(_with_category(r)) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
        pages=math.ceil(total / page_size) if total else 0,
    )


def get_detail(db: Session, slug: str, user_id: int | None) -> OpportunityDetail:
    row = repo.get_by_slug(db, slug, user_id)
    if row is None:
        raise OpportunityNotFoundError(slug)
    return OpportunityDetail.model_validate(_with_category(row))


def get_filter_options(db: Session) -> FilterOptions:
    options = repo.filter_options(db)
    for item in options["funding_types"]:
        item["label"] = FUNDING_LABELS.get(item["value"], item["value"])
    return FilterOptions.model_validate(options)


def save(db: Session, user_id: int, opportunity_id: int) -> None:
    # Only published listings can be saved (drafts must stay invisible to students).
    if not repo.is_published(db, opportunity_id):
        raise OpportunityNotFoundError(str(opportunity_id))
    repo.save(db, user_id, opportunity_id)
    db.commit()


def unsave(db: Session, user_id: int, opportunity_id: int) -> None:
    repo.unsave(db, user_id, opportunity_id)  # removing something not saved is not an error
    db.commit()


def list_saved(db: Session, user_id: int) -> list[SavedOpportunity]:
    return [SavedOpportunity.model_validate(_with_category(r)) for r in repo.list_saved(db, user_id)]
