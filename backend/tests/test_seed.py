"""Seed data tests: repeatable (idempotent) and clearly labelled as sample data.

Runs inside a rolled-back transaction, so it works whether or not you already ran
`python -m app.seed` on your database.
"""
from sqlalchemy import Connection, text

from app.core.config import get_settings
from app.core.security import verify_password
from app.seed import data
from app.seed.runner import seed_database


def test_seed_is_idempotent(db_conn: Connection) -> None:
    seed_database(db_conn)
    second = seed_database(db_conn)
    assert sum(second.inserted.values()) == 0  # nothing duplicated on a re-run


def test_every_seeded_opportunity_is_labelled_sample_and_unverified(db_conn: Connection) -> None:
    seed_database(db_conn)
    slugs = [o["slug"] for o in data.OPPORTUNITIES]
    rows = db_conn.execute(
        text(
            "SELECT is_sample_data, verification_status, application_url "
            "FROM opportunities WHERE slug = ANY(:slugs)"
        ),
        {"slugs": slugs},
    ).all()
    assert len(rows) == len(slugs)
    for is_sample, verification, url in rows:
        assert is_sample is True
        assert verification == "unverified"
        assert url.startswith("https://example.org/")


def test_seed_contains_an_expired_and_upcoming_opportunities(db_conn: Connection) -> None:
    seed_database(db_conn)
    expired = db_conn.execute(
        text("SELECT is_expired FROM v_opportunities_public WHERE slug = 'sample-programming-contest-expired'")
    ).scalar_one()
    upcoming = db_conn.execute(
        text("SELECT count(*) FROM v_opportunities_public WHERE is_sample_data AND NOT is_expired")
    ).scalar_one()
    assert expired is True
    assert upcoming >= 10


def test_nationality_rule_lists_its_countries(db_conn: Connection) -> None:
    seed_database(db_conn)
    countries = db_conn.execute(
        text(
            "SELECT rc.country_code FROM eligibility_rule_countries rc "
            "JOIN opportunity_eligibility_rules r ON r.id = rc.rule_id "
            "JOIN opportunities o ON o.id = r.opportunity_id "
            "WHERE o.slug = 'sample-south-asia-phd-fellowship' AND r.rule_type = 'nationality'"
        )
    ).scalars().all()
    assert set(countries) == {"PK", "BD", "NP", "LK"}


def test_demo_accounts_have_roles_profile_and_hashed_passwords(db_conn: Connection) -> None:
    seed_database(db_conn)
    settings = get_settings()
    admin_role = db_conn.execute(
        text("SELECT role FROM users WHERE lower(email) = lower(:e)"), {"e": settings.demo_admin_email}
    ).scalar_one()
    student_id, password_hash = db_conn.execute(
        text("SELECT id, password_hash FROM users WHERE lower(email) = lower(:e)"),
        {"e": settings.demo_student_email},
    ).one()

    assert admin_role == "admin"
    assert password_hash.startswith("$argon2")  # never stored in plain text
    assert password_hash != settings.demo_student_password.get_secret_value()
    has_profile = db_conn.execute(
        text("SELECT count(*) FROM student_profiles WHERE user_id = :u"), {"u": student_id}
    ).scalar_one()
    assert has_profile == 1
