"""Idempotent seed routine: safe to run many times (existing rows are left unchanged)."""
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from sqlalchemy import Connection, func, literal_column, select
from sqlalchemy.dialects.postgresql import insert

from app.core.config import get_settings
from app.core.security import hash_password
from app.models import (
    AcademicField, Country, DegreeLevel, EligibilityRuleCountry, OfficialSource, Opportunity,
    OpportunityCategory, OpportunityDegreeLevel, OpportunityEligibilityRule, OpportunityField,
    Organization, StudentPreferredCategory, StudentPreferredCountry, StudentProfile, User,
    UserPreference,
)
from app.seed import data

logger = logging.getLogger(__name__)


@dataclass
class SeedReport:
    """How many NEW rows were inserted per table (0 on a repeated run)."""
    inserted: dict[str, int] = field(default_factory=dict)

    def add(self, table: str, count: int) -> None:
        self.inserted[table] = self.inserted.get(table, 0) + count


def _insert_ignore(conn: Connection, model: type, rows: list[dict], report: SeedReport) -> None:
    """INSERT ... ON CONFLICT DO NOTHING: duplicates are skipped by the database itself."""
    if not rows:
        return
    # RETURNING gives one row per row actually inserted (skipped duplicates return nothing)
    result = conn.execute(insert(model).values(rows).on_conflict_do_nothing().returning(literal_column("1")))
    report.add(model.__tablename__, len(result.all()))


def _seed_reference_data(conn: Connection, report: SeedReport) -> None:
    _insert_ignore(conn, Country, [{"code": c, "name": n} for c, n in data.COUNTRIES], report)
    _insert_ignore(
        conn, DegreeLevel, [{"code": c, "name": n, "rank": r} for c, n, r in data.DEGREE_LEVELS], report
    )
    _insert_ignore(conn, AcademicField, [{"name": n, "slug": s} for n, s in data.ACADEMIC_FIELDS], report)
    _insert_ignore(
        conn, OpportunityCategory,
        [{"name": n, "slug": s, "description": d} for n, s, d in data.CATEGORIES], report,
    )
    parents = _id_map(conn, OpportunityCategory)
    _insert_ignore(
        conn, OpportunityCategory,
        [{"parent_id": parents[p], "name": n, "slug": s} for p, n, s in data.SUBCATEGORIES], report,
    )
    _insert_ignore(
        conn, Organization,
        [{"name": n, "org_type": t, "country_code": c} for n, t, c in data.ORGANIZATIONS], report,
    )


def _id_map(conn: Connection, model: type, key: str = "slug") -> dict[str, int]:
    return {k: i for k, i in conn.execute(select(getattr(model, key), model.id))}


def _seed_opportunities(conn: Connection, report: SeedReport, now: datetime) -> None:
    categories = _id_map(conn, OpportunityCategory)
    organizations = _id_map(conn, Organization, key="name")
    fields = _id_map(conn, AcademicField)

    for item in data.OPPORTUNITIES:
        deadline = None if item["deadline_days"] is None else now + timedelta(days=item["deadline_days"])
        opp_id = conn.execute(
            insert(Opportunity)
            .values(
                slug=item["slug"], title=item["title"], summary=item["summary"],
                description=item["description"], category_id=categories[item["category"]],
                organization_id=organizations[item["organization"]], country_code=item["country"],
                location_text=item["location"], is_remote=item.get("remote", False),
                funding_type=item["funding"], benefits_text=item["benefits"], deadline_at=deadline,
                deadline_timezone=item["timezone"], is_rolling=item.get("rolling", False),
                application_url=f"https://example.org/apply/{item['slug']}",
                status="published", published_at=now,
                verification_status="unverified",  # sample data is never marked verified
                is_sample_data=True,
            )
            .on_conflict_do_nothing(index_elements=["slug"])
            .returning(Opportunity.id)
        ).scalar_one_or_none()

        if opp_id is None:  # already seeded earlier: leave it (and its children) untouched
            continue
        report.add("opportunities", 1)

        source_id = conn.execute(
            insert(OfficialSource)
            .values(
                opportunity_id=opp_id, url=f"https://example.org/opportunities/{item['slug']}",
                source_type="official_webpage", title=f"{item['title']} (sample source page)",
                is_primary=True,
            )
            .returning(OfficialSource.id)
        ).scalar_one()
        report.add("official_sources", 1)

        _insert_ignore(
            conn, OpportunityDegreeLevel,
            [{"opportunity_id": opp_id, "degree_level_code": d} for d in item["degrees"]], report,
        )
        _insert_ignore(
            conn, OpportunityField,
            [{"opportunity_id": opp_id, "field_id": fields[f]} for f in item["fields"]], report,
        )

        for rule in item["rules"]:
            countries = rule.get("countries", [])
            values = {k: v for k, v in rule.items() if k != "countries"}
            rule_id = conn.execute(
                insert(OpportunityEligibilityRule)
                .values(opportunity_id=opp_id, source_id=source_id, **values)
                .returning(OpportunityEligibilityRule.id)
            ).scalar_one()
            report.add("opportunity_eligibility_rules", 1)
            _insert_ignore(
                conn, EligibilityRuleCountry,
                [{"rule_id": rule_id, "country_code": c} for c in countries], report,
            )


def _get_or_create_user(
    conn: Connection, report: SeedReport, email: str, password: str, full_name: str, role: str
) -> int:
    existing = conn.execute(
        select(User.id).where(func.lower(User.email) == email.lower())
    ).scalar_one_or_none()
    if existing is not None:
        return existing  # never overwrite an existing password
    user_id = conn.execute(
        insert(User)
        .values(email=email, password_hash=hash_password(password), full_name=full_name, role=role)
        .returning(User.id)
    ).scalar_one()
    report.add("users", 1)
    return user_id


def _seed_demo_accounts(conn: Connection, report: SeedReport) -> None:
    settings = get_settings()
    admin_id = _get_or_create_user(
        conn, report, settings.demo_admin_email,
        settings.demo_admin_password.get_secret_value(), "Demo Administrator", "admin",
    )
    student_id = _get_or_create_user(
        conn, report, settings.demo_student_email,
        settings.demo_student_password.get_secret_value(), "Demo Student", "student",
    )
    _insert_ignore(conn, UserPreference, [{"user_id": admin_id}], report)

    p = data.DEMO_STUDENT_PROFILE
    field_id = _id_map(conn, AcademicField)[p["field_slug"]]
    _insert_ignore(
        conn, StudentProfile,
        [{
            "user_id": student_id, "degree_level_code": p["degree_level_code"],
            "academic_field_id": field_id, "institution_name": p["institution_name"],
            "cgpa": p["cgpa"], "cgpa_scale": p["cgpa_scale"], "graduation_year": p["graduation_year"],
            "nationality_code": p["nationality_code"],
            "residence_country_code": p["residence_country_code"],
            "interests_text": p["interests_text"],
        }],
        report,
    )
    _insert_ignore(
        conn, UserPreference,
        [{"user_id": student_id, "funding_preference": "fully_funded", "reminder_days_before": 7}],
        report,
    )
    _insert_ignore(
        conn, StudentPreferredCountry,
        [{"user_id": student_id, "country_code": c} for c in p["preferred_countries"]], report,
    )
    categories = _id_map(conn, OpportunityCategory)
    _insert_ignore(
        conn, StudentPreferredCategory,
        [{"user_id": student_id, "category_id": categories[c]} for c in p["preferred_categories"]],
        report,
    )


def seed_database(conn: Connection, now: datetime | None = None) -> SeedReport:
    """Insert all seed data using the given connection (caller controls the transaction)."""
    now = now or datetime.now(UTC)
    report = SeedReport()
    _seed_reference_data(conn, report)
    _seed_opportunities(conn, report, now)
    _seed_demo_accounts(conn, report)
    return report
