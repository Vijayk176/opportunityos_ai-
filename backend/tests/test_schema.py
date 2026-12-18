"""Integration tests for the database schema created by the Alembic migration.

Requires: docker compose up -d   and   alembic upgrade head
Each test runs inside a transaction that is rolled back (see conftest.py).
"""
import uuid

import pytest
from sqlalchemy import Connection, text
from sqlalchemy.exc import DBAPIError, IntegrityError

EXPECTED_TABLES = {
    "users", "student_profiles", "user_preferences", "student_preferred_countries",
    "student_preferred_categories", "countries", "degree_levels", "academic_fields",
    "opportunity_categories", "organizations", "opportunities", "opportunity_degree_levels",
    "opportunity_fields", "opportunity_eligibility_rules", "eligibility_rule_countries",
    "official_sources", "verification_events", "knowledge_documents", "document_chunks",
    "saved_opportunities", "applications", "application_events", "application_tasks",
    "reminders", "notifications", "ai_recommendations", "audit_logs",
}


# ---------- helpers that insert the minimum rows needed ----------

def make_user(conn: Connection, email: str | None = None) -> int:
    # Unique address per call, so tests never clash with seeded demo accounts
    email = email or f"test-{uuid.uuid4().hex[:12]}@example.com"
    return conn.execute(
        text(
            "INSERT INTO users (email, password_hash, full_name) "
            "VALUES (:e, 'not-a-real-hash', 'Test Student') RETURNING id"
        ),
        {"e": email},
    ).scalar_one()


def make_opportunity(conn: Connection, **overrides: object) -> int:
    suffix = uuid.uuid4().hex[:12]  # unique names/slugs: no clash with seed data
    category_id = conn.execute(
        text("INSERT INTO opportunity_categories (name, slug) VALUES (:n, :s) RETURNING id"),
        {"n": f"Test Category {suffix}", "s": f"test-category-{suffix}"},
    ).scalar_one()
    org_id = conn.execute(
        text("INSERT INTO organizations (name, org_type) VALUES (:n, 'foundation') RETURNING id"),
        {"n": f"Test Foundation {suffix}"},
    ).scalar_one()
    values = {
        "title": "Test Data Science Scholarship",
        "slug": f"test-data-science-scholarship-{suffix}",
        "description": "Fully funded masters scholarship for machine learning students.",
        "deadline_at": None,
        **overrides,
    }
    return conn.execute(
        text(
            "INSERT INTO opportunities (title, slug, description, category_id, organization_id, "
            "application_url, deadline_at, status, published_at, is_sample_data) "
            "VALUES (:title, :slug, :description, :cat, :org, 'https://example.org/apply', "
            ":deadline_at, 'published', now(), true) RETURNING id"
        ),
        {**values, "cat": category_id, "org": org_id},
    ).scalar_one()


# ---------- structure ----------

def test_all_27_tables_exist(db_conn: Connection) -> None:
    rows = db_conn.execute(
        text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
    ).scalars()
    assert EXPECTED_TABLES <= set(rows)


def test_pgvector_extension_installed(db_conn: Connection) -> None:
    version = db_conn.execute(
        text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
    ).scalar_one_or_none()
    assert version is not None


# ---------- constraints ----------

def test_email_is_unique_case_insensitively(db_conn: Connection) -> None:
    name = uuid.uuid4().hex[:12]
    make_user(db_conn, f"Ali.{name}@Example.com")
    with pytest.raises(IntegrityError):
        with db_conn.begin_nested():  # SAVEPOINT: only this part rolls back
            make_user(db_conn, f"ali.{name}@example.com")


def test_invalid_role_rejected_by_check_constraint(db_conn: Connection) -> None:
    with pytest.raises(IntegrityError):
        with db_conn.begin_nested():
            db_conn.execute(
                text(
                    "INSERT INTO users (email, password_hash, full_name, role) "
                    "VALUES ('x@example.com', 'h', 'X', 'superuser')"
                )
            )


def test_one_application_per_student_per_opportunity(db_conn: Connection) -> None:
    user_id = make_user(db_conn)
    opp_id = make_opportunity(db_conn)
    insert = text("INSERT INTO applications (user_id, opportunity_id) VALUES (:u, :o)")
    db_conn.execute(insert, {"u": user_id, "o": opp_id})
    with pytest.raises(IntegrityError):
        with db_conn.begin_nested():
            db_conn.execute(insert, {"u": user_id, "o": opp_id})


def test_accepted_requires_submitted_at(db_conn: Connection) -> None:
    user_id = make_user(db_conn)
    opp_id = make_opportunity(db_conn)
    with pytest.raises(IntegrityError):
        with db_conn.begin_nested():
            db_conn.execute(
                text("INSERT INTO applications (user_id, opportunity_id, status) VALUES (:u, :o, 'accepted')"),
                {"u": user_id, "o": opp_id},
            )


def test_cannot_delete_opportunity_that_has_applications(db_conn: Connection) -> None:
    user_id = make_user(db_conn)
    opp_id = make_opportunity(db_conn)
    db_conn.execute(
        text("INSERT INTO applications (user_id, opportunity_id) VALUES (:u, :o)"),
        {"u": user_id, "o": opp_id},
    )
    with pytest.raises(IntegrityError):  # ON DELETE RESTRICT
        with db_conn.begin_nested():
            db_conn.execute(text("DELETE FROM opportunities WHERE id = :o"), {"o": opp_id})


# ---------- triggers ----------

def test_audit_logs_are_append_only(db_conn: Connection) -> None:
    log_id = db_conn.execute(
        text(
            "INSERT INTO audit_logs (action, entity_type, entity_id) "
            "VALUES ('create', 'application', 1) RETURNING id"
        )
    ).scalar_one()
    with pytest.raises(DBAPIError, match="append-only"):
        with db_conn.begin_nested():
            db_conn.execute(text("DELETE FROM audit_logs WHERE id = :i"), {"i": log_id})
    with pytest.raises(DBAPIError, match="append-only"):
        with db_conn.begin_nested():
            db_conn.execute(text("UPDATE audit_logs SET action = 'x' WHERE id = :i"), {"i": log_id})


def test_updated_at_trigger_sets_new_timestamp(db_conn: Connection) -> None:
    user_id = make_user(db_conn)
    # Force an old timestamp, then update another column; the trigger must overwrite it
    db_conn.execute(
        text("ALTER TABLE users DISABLE TRIGGER trg_users_set_updated_at")
    )
    db_conn.execute(
        text("UPDATE users SET updated_at = '2000-01-01' WHERE id = :i"), {"i": user_id}
    )
    db_conn.execute(text("ALTER TABLE users ENABLE TRIGGER trg_users_set_updated_at"))
    db_conn.execute(text("UPDATE users SET full_name = 'Renamed' WHERE id = :i"), {"i": user_id})
    year = db_conn.execute(
        text("SELECT extract(year FROM updated_at) FROM users WHERE id = :i"), {"i": user_id}
    ).scalar_one()
    assert year > 2000


# ---------- generated columns, view, vectors ----------

def test_full_text_search_vector_is_generated(db_conn: Connection) -> None:
    opp_id = make_opportunity(db_conn)
    found = db_conn.execute(
        text(
            "SELECT id FROM opportunities "
            "WHERE search_vector @@ websearch_to_tsquery('english', 'machine learning')"
        )
    ).scalars().all()
    assert opp_id in found


def test_view_derives_is_expired_from_deadline(db_conn: Connection) -> None:
    opp_id = make_opportunity(db_conn, deadline_at="2020-01-01T00:00:00Z")
    is_expired = db_conn.execute(
        text("SELECT is_expired FROM v_opportunities_public WHERE id = :i"), {"i": opp_id}
    ).scalar_one()
    assert is_expired is True


def test_vector_similarity_query_orders_by_cosine_distance(db_conn: Connection) -> None:
    opp_id = make_opportunity(db_conn)
    vec = "[" + ",".join(["0.1"] * 384) + "]"
    db_conn.execute(
        text("UPDATE opportunities SET embedding = CAST(:v AS vector) WHERE id = :i"),
        {"v": vec, "i": opp_id},
    )
    distance = db_conn.execute(
        text("SELECT embedding <=> CAST(:v AS vector) FROM opportunities WHERE id = :i"),
        {"v": vec, "i": opp_id},
    ).scalar_one()
    assert distance == pytest.approx(0.0, abs=1e-6)  # identical vectors -> distance 0
