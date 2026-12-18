"""Student profile and personal eligibility checks."""
from fastapi import APIRouter, HTTPException, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.profile import EligibilityOut, ProfileOptions, ProfileOut, ProfileUpdate
from app.services import profile_service
from app.services.profile_service import OpportunityNotFoundError, ProfileValidationError

router = APIRouter(tags=["profile"])


@router.get("/me/profile", response_model=ProfileOut)
def my_profile(db: DbSession, user: CurrentUser) -> ProfileOut:
    return profile_service.get_profile(db, user.id)


@router.put("/me/profile", response_model=ProfileOut)
def update_my_profile(body: ProfileUpdate, db: DbSession, user: CurrentUser) -> ProfileOut:
    try:
        return profile_service.update_profile(db, user.id, body)
    except ProfileValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=exc.message) from None


@router.get("/reference/profile-options", response_model=ProfileOptions)
def profile_options(db: DbSession) -> ProfileOptions:
    """Choices for the profile form (degree levels, fields, countries, categories)."""
    return profile_service.get_options(db)


@router.get("/opportunities/{slug}/eligibility", response_model=EligibilityOut)
def my_eligibility(slug: str, db: DbSession, user: CurrentUser) -> EligibilityOut:
    """Rule-by-rule check of the logged-in student's profile. Satisfied, failed and unknown are kept separate."""
    try:
        return profile_service.check_eligibility(db, user.id, slug)
    except OpportunityNotFoundError:
        raise HTTPException(status_code=404, detail="Opportunity not found.") from None
