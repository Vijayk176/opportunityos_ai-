"""Student profile use-cases and the eligibility check for one opportunity."""
from sqlalchemy.orm import Session

from app.repositories import opportunity_repository, profile_repository as repo
from app.schemas.profile import EligibilityOut, ProfileOptions, ProfileOut, ProfileUpdate
from app.services import audit
from app.services.eligibility import evaluate

# The profile facts the eligibility engine and recommendations use
_COMPLETENESS_FIELDS = {
    "degree_level_code": "degree level",
    "academic_field_slug": "field of study",
    "cgpa": "CGPA",
    "nationality_code": "nationality",
    "residence_country_code": "country of residence",
    "interests_text": "interests",
}


class ProfileValidationError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class OpportunityNotFoundError(Exception):
    pass


def get_profile(db: Session, user_id: int) -> ProfileOut:
    row = repo.get_profile(db, user_id) or {}
    row["cgpa_scale"] = row.get("cgpa_scale") or "4.00"
    missing = [label for key, label in _COMPLETENESS_FIELDS.items() if not row.get(key)]
    done = len(_COMPLETENESS_FIELDS) - len(missing)
    return ProfileOut.model_validate({
        **row, "completeness": round(100 * done / len(_COMPLETENESS_FIELDS)), "missing_fields": missing,
    })


def update_profile(db: Session, user_id: int, data: ProfileUpdate) -> ProfileOut:
    # Validate every reference BEFORE writing, so the error message can name the bad value.
    if data.degree_level_code and not repo.degree_exists(db, data.degree_level_code):
        raise ProfileValidationError(f"Unknown degree level '{data.degree_level_code}'.")
    field_id = None
    if data.academic_field_slug:
        field_id = repo.resolve_field_id(db, data.academic_field_slug)
        if field_id is None:
            raise ProfileValidationError(f"Unknown field of study '{data.academic_field_slug}'.")
    codes = [c for c in (data.nationality_code, data.residence_country_code) if c] + data.preferred_countries
    unknown = set(codes) - repo.existing_countries(db, codes)
    if unknown:
        raise ProfileValidationError(f"Unknown country code(s): {', '.join(sorted(unknown))}.")
    cats = repo.category_ids(db, data.preferred_categories)
    if len(cats) != len(data.preferred_categories):
        bad = sorted(set(data.preferred_categories) - set(cats))
        raise ProfileValidationError(f"Unknown categor{'ies' if len(bad) > 1 else 'y'}: {', '.join(bad)}.")

    before = repo.get_profile(db, user_id) or {}
    try:
        repo.save_profile(db, user_id, data.model_dump(), field_id, list(cats.values()))
        # Audit WHICH fields changed, not their values (CGPA and nationality are personal data).
        changed = sorted(k for k, v in data.model_dump().items() if str(before.get(k)) != str(v))
        audit.record(db, actor_user_id=user_id, action="profile_updated", entity_type="user", entity_id=user_id,
                     new_data={"changed_fields": changed})
        db.commit()
    except Exception:
        db.rollback()
        raise
    return get_profile(db, user_id)


def get_options(db: Session) -> ProfileOptions:
    return ProfileOptions.model_validate(repo.options(db))


def check_eligibility(db: Session, user_id: int, slug: str) -> EligibilityOut:
    brief = opportunity_repository.get_by_slug(db, slug, user_id)
    if brief is None:
        raise OpportunityNotFoundError(slug)
    req = repo.opportunity_requirements(db, brief["id"])
    result = evaluate(repo.student_facts(db, user_id), req["rules"], req["degree_levels"],
                      req["field_slugs"], req["field_names"], is_expired=brief["is_expired"])
    return EligibilityOut(
        opportunity_id=brief["id"], verdict=result.verdict, summary=result.summary, counts=result.counts,
        checks=[c.__dict__ for c in result.checks], missing_profile_fields=result.missing_profile_fields,
    )
