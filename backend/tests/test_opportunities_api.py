"""Opportunity discovery + saved items API tests.

These run against the seeded SAMPLE data (python -m app.seed). Anything a test writes is rolled back.
"""
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import Connection, text

GERMANY_SLUG = "sample-masters-scholarship-ai-germany"
EXPIRED_SLUG = "sample-programming-contest-expired"


def _all_slugs(client: TestClient, query: str = "") -> list[str]:
    body = client.get(f"/api/opportunities?page_size=50{query}").json()
    return [item["slug"] for item in body["items"]]


def _login_new_student(client: TestClient) -> None:
    email = f"saver-{uuid.uuid4().hex[:10]}@example.com"
    response = client.post(
        "/api/auth/register", json={"full_name": "Saver Student", "email": email, "password": "Secret123"}
    )
    assert response.status_code == 201  # the TestClient keeps the auth cookie


def _id_of(db_conn: Connection, slug: str) -> int:
    return db_conn.execute(text("SELECT id FROM opportunities WHERE slug = :s"), {"s": slug}).scalar_one()


def test_list_hides_expired_by_default_and_counts_match(client: TestClient, db_conn: Connection) -> None:
    body = client.get("/api/opportunities?page_size=50").json()
    open_in_db = db_conn.execute(
        text("SELECT count(*) FROM v_opportunities_public WHERE NOT is_expired")
    ).scalar_one()
    assert body["total"] == open_in_db == len(body["items"])
    assert all(not item["is_expired"] for item in body["items"])
    assert EXPIRED_SLUG not in [i["slug"] for i in body["items"]]


def test_include_expired_shows_expired_listing(client: TestClient) -> None:
    assert EXPIRED_SLUG in _all_slugs(client, "&include_expired=true")


def test_only_published_listings_are_visible(client: TestClient, db_conn: Connection) -> None:
    db_conn.execute(text("UPDATE opportunities SET status = 'draft', published_at = NULL WHERE slug = :s"),
                    {"s": GERMANY_SLUG})
    assert GERMANY_SLUG not in _all_slugs(client, "&include_expired=true")
    assert client.get(f"/api/opportunities/{GERMANY_SLUG}").status_code == 404


def test_full_text_search_finds_by_meaning_words(client: TestClient) -> None:
    slugs = _all_slugs(client, "&q=machine%20learning")
    assert GERMANY_SLUG in slugs
    assert all("machine" in s or "ai" in s or "research" in s for s in slugs)


def test_search_with_like_wildcards_is_safe(client: TestClient) -> None:
    response = client.get("/api/opportunities?q=%25%25__'%3B--")
    assert response.status_code == 200  # no SQL error, wildcards treated literally


def test_filters_combine_with_and(client: TestClient) -> None:
    # Checked against the rules, not a fixed list, so listings an admin adds later do not break the test.
    body = client.get("/api/opportunities?country=DE&funding=fully_funded&degree=master").json()
    assert GERMANY_SLUG in [i["slug"] for i in body["items"]]
    assert all(i["country_code"] == "DE" and i["funding_type"] == "fully_funded" for i in body["items"])
    unfunded = client.get("/api/opportunities?country=DE&funding=unfunded&page_size=50").json()["items"]
    assert GERMANY_SLUG not in [i["slug"] for i in unfunded]
    assert all(i["country_code"] == "DE" and i["funding_type"] == "unfunded" for i in unfunded)


def test_parent_category_includes_subcategories(client: TestClient) -> None:
    items = client.get("/api/opportunities?category=scholarships&page_size=50").json()["items"]
    assert items, "seed has scholarship listings"
    assert {i["category"]["slug"] for i in items} <= {
        "scholarships", "undergraduate-scholarships", "postgraduate-scholarships"
    }


def test_deadline_sort_is_ascending_with_no_deadline_last(client: TestClient) -> None:
    items = client.get("/api/opportunities?sort=deadline&page_size=50").json()["items"]
    deadlines = [i["deadline_at"] for i in items if i["deadline_at"] is not None]
    assert deadlines == sorted(deadlines)
    first_none = next((n for n, i in enumerate(items) if i["deadline_at"] is None), len(items))
    assert all(i["deadline_at"] is None for i in items[first_none:])


def test_pagination_has_no_overlap_and_reports_pages(client: TestClient) -> None:
    first = client.get("/api/opportunities?page_size=4&page=1").json()
    second = client.get("/api/opportunities?page_size=4&page=2").json()
    assert first["pages"] == -(-first["total"] // 4)
    assert not {i["id"] for i in first["items"]} & {i["id"] for i in second["items"]}
    beyond = client.get("/api/opportunities?page_size=4&page=999").json()
    assert beyond["items"] == [] and beyond["total"] == first["total"]


def test_invalid_query_params_are_rejected(client: TestClient) -> None:
    assert client.get("/api/opportunities?sort=random").status_code == 422
    assert client.get("/api/opportunities?page_size=500").status_code == 422
    assert client.get("/api/opportunities?country=PAK").status_code == 422


def test_filter_options_counts_come_from_data(client: TestClient, db_conn: Connection) -> None:
    body = client.get("/api/opportunities/filters").json()
    funded_db = db_conn.execute(text(
        "SELECT count(*) FROM v_opportunities_public WHERE NOT is_expired AND funding_type = 'fully_funded'"
    )).scalar_one()
    funded_api = next(o["count"] for o in body["funding_types"] if o["value"] == "fully_funded")
    assert funded_api == funded_db
    assert {"categories", "countries", "funding_types", "degree_levels"} <= body.keys()


def test_detail_includes_rules_sources_and_degrees(client: TestClient) -> None:
    body = client.get("/api/opportunities/sample-south-asia-phd-fellowship").json()
    assert body["is_sample_data"] is True
    assert body["degree_levels"] == ["PhD"]
    nationality = next(r for r in body["eligibility_rules"] if r["rule_type"] == "nationality")
    assert "Pakistan" in nationality["countries"]
    assert any(s["is_primary"] for s in body["sources"])


def test_save_requires_login(client: TestClient, db_conn: Connection) -> None:
    assert client.put(f"/api/me/saved/{_id_of(db_conn, GERMANY_SLUG)}").status_code == 401
    assert client.get("/api/me/saved").status_code == 401


def test_save_is_idempotent_and_shows_in_list(client: TestClient, db_conn: Connection) -> None:
    _login_new_student(client)
    oid = _id_of(db_conn, GERMANY_SLUG)
    assert client.put(f"/api/me/saved/{oid}").status_code == 200
    assert client.put(f"/api/me/saved/{oid}").status_code == 200  # second save: no error, no duplicate

    saved = client.get("/api/me/saved").json()
    assert [s["slug"] for s in saved] == [GERMANY_SLUG]
    assert client.get(f"/api/opportunities/{GERMANY_SLUG}").json()["is_saved"] is True
    listed = next(i for i in client.get("/api/opportunities?page_size=50").json()["items"] if i["id"] == oid)
    assert listed["is_saved"] is True

    assert client.delete(f"/api/me/saved/{oid}").status_code == 204
    assert client.get("/api/me/saved").json() == []


def test_cannot_save_unpublished_or_missing(client: TestClient, db_conn: Connection) -> None:
    _login_new_student(client)
    assert client.put("/api/me/saved/999999999").status_code == 404
    oid = _id_of(db_conn, GERMANY_SLUG)
    db_conn.execute(text("UPDATE opportunities SET status = 'archived' WHERE id = :i"), {"i": oid})
    assert client.put(f"/api/me/saved/{oid}").status_code == 404
