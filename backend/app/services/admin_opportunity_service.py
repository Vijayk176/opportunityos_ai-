"""Admin listing management: business rules, transactions and optimistic concurrency.

Every write:   BEGIN -> versioned UPDATE (0 rows = someone saved first = 409) -> child rows -> history/audit -> COMMIT
No row lock is held while an admin is looking at the form; the version number detects conflicts at save time.
"""
import re
import unicodedata
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai.embed_service import embed_opportunities
from app.ai.embeddings import EmbeddingProvider
from app.repositories import admin_opportunity_repository as repo
from app.repositories import notification_repository
from app.schemas.admin_opportunity import OpportunityIn, OpportunityUpdate, SourceIn, VerificationIn
from app.services import audit

# Listing life cycle. A published listing is never deleted (students may have applications): it is archived.
TRANSITIONS: dict[str, tuple[str, ...]] = {
    "draft": ("under_review", "published", "archived"),
    "under_review": ("draft", "published", "archived"),
    "published": ("under_review", "archived"),
    "archived": ("draft",),
}
VERIFICATION_RESULT = {"verified": "verified", "marked_needs_review": "needs_review", "unverified": "unverified"}
# Changing any of these on a VERIFIED listing sends it back to "needs review": the facts were checked, not the edit.
KEY_FACTS = {"deadline_at", "is_rolling", "funding_type", "application_url", "country_code", "organization_id",
             "degree_levels", "field_slugs", "rules"}
# Changing any of these changes what the AI model reads, so the stored vector is rebuilt.
EMBEDDED_TEXT = {"title", "summary", "description", "category_id", "degree_levels", "field_slugs"}


class NotFoundError(Exception):
    pass


class ValidationError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class StaleVersionError(Exception):
    def __init__(self, current: dict[str, Any] | None, editor: dict[str, Any] | None) -> None:
        super().__init__("This listing was changed by someone else after you opened it.")
        self.current_version = current["version"] if current else None
        self.updated_at = current["updated_at"] if current else None
        self.updated_by = editor["full_name"] if editor else None


def _commit_or_rollback(db: Session, work: Any) -> Any:
    try:
        result = work()
        db.commit()
        return result
    except Exception:
        db.rollback()
        raise


def _slugify(title: str) -> str:
    ascii_title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_title.lower()).strip("-")[:240] or "opportunity"


def _resolve(db: Session, body: OpportunityIn) -> tuple[dict[str, Any], list[int]]:
    """Check every reference and return the column values + academic field ids. Raises ValidationError."""
    category_id = repo.category_id(db, body.category_slug)
    if category_id is None:
        raise ValidationError("Unknown category.")
    if not repo.exists(db, "organizations", "id", [body.organization_id]):
        raise ValidationError("Unknown organization.")
    countries = {body.country_code} if body.country_code else set()
    countries |= {c for r in body.rules for c in r.countries}
    if missing := countries - repo.exists(db, "countries", "code", sorted(countries)):
        raise ValidationError(f"Unknown country code: {', '.join(sorted(missing))}.")
    if missing := set(body.degree_levels) - repo.exists(db, "degree_levels", "code", body.degree_levels):
        raise ValidationError(f"Unknown degree level: {', '.join(sorted(missing))}.")
    field_rows = dict(db.execute(text("SELECT slug, id FROM academic_fields WHERE slug = ANY(:s)"),
                                 {"s": body.field_slugs}).all()) if body.field_slugs else {}
    if missing := set(body.field_slugs) - set(field_rows):
        raise ValidationError(f"Unknown field of study: {', '.join(sorted(missing))}.")
    values = body.model_dump(include=set(repo.SCALAR_FIELDS) - {"category_id"})
    values["category_id"] = category_id
    return values, [field_rows[s] for s in sorted(set(body.field_slugs))]


def _rules(body: OpportunityIn) -> list[dict[str, Any]]:
    return [r.model_dump() for r in body.rules]


def _num(v: Any) -> str | None:
    return None if v is None else format(Decimal(v).normalize(), "f")  # 3.00 and 3.0 compare equal


def _comparable_rules(rules: list[dict[str, Any]]) -> list[tuple]:
    return sorted((r["rule_type"], r["operator"], _num(r["value_numeric"]), _num(r["value_scale"]),
                   r["value_text"] or None, r["is_mandatory"], r["description"], tuple(sorted(r["countries"])))
                  for r in rules)


def _reembed(db: Session, provider: EmbeddingProvider | None, opportunity_id: int) -> None:
    """Best effort, AFTER the commit: if it fails, the vector is rebuilt on the next recommendation request."""
    if provider is None:
        return
    try:
        if embed_opportunities(db, provider, only_id=opportunity_id):
            db.commit()
    except Exception:  # noqa: BLE001 (the edit itself is already saved)
        db.rollback()


# ---------------------------------------------------------------- reads

def detail(db: Session, opportunity_id: int) -> dict[str, Any]:
    row = repo.get_row(db, opportunity_id)
    if row is None:
        raise NotFoundError
    return {**row, **repo.children(db, opportunity_id), "allowed_status_changes": list(TRANSITIONS[row["status"]])}


# ---------------------------------------------------------------- writes

def create(db: Session, provider: EmbeddingProvider | None, admin_id: int, body: OpportunityIn) -> dict[str, Any]:
    values, field_ids = _resolve(db, body)
    base = _slugify(body.title)
    slug, n = base, 2
    while repo.slug_taken(db, slug):
        slug, n = f"{base}-{n}", n + 1

    def work() -> int:
        new_id = repo.insert(db, values, slug, admin_id)
        repo.replace_children(db, new_id, body.degree_levels, field_ids, _rules(body))
        audit.record(db, actor_user_id=admin_id, action="opportunity_created", entity_type="opportunity",
                     entity_id=new_id, new_data={"title": body.title, "slug": slug, "status": "draft"})
        return new_id

    try:
        new_id = _commit_or_rollback(db, work)
    except IntegrityError as exc:  # e.g. two admins created the same title at the same instant
        raise ValidationError("Could not save: another listing with the same address was created at the same "
                              "moment. Please save again.") from exc
    _reembed(db, provider, new_id)
    return detail(db, new_id)


def update(db: Session, provider: EmbeddingProvider | None, admin_id: int, opportunity_id: int,
           body: OpportunityUpdate) -> dict[str, Any]:
    before = detail(db, opportunity_id)
    values, field_ids = _resolve(db, body)
    new_children = {"degree_levels": sorted(set(body.degree_levels)), "field_slugs": sorted(set(body.field_slugs)),
                    "rules": _comparable_rules(_rules(body))}
    old_children = {"degree_levels": before["degree_levels"], "field_slugs": before["field_slugs"],
                    "rules": _comparable_rules(before["rules"])}
    changed = {k for k in repo.SCALAR_FIELDS if values[k] != before[k]}
    changed |= {k for k in new_children if new_children[k] != old_children[k]}
    demote = before["verification_status"] == "verified" and bool(changed & KEY_FACTS)

    def work() -> None:
        new_version = repo.update_versioned(db, opportunity_id, body.version, values,
                                            clear_embedding=bool(changed & EMBEDDED_TEXT), demote_verification=demote)
        if new_version is None:  # 0 rows matched: the version moved on since the admin loaded the form
            raise StaleVersionError(repo.get_row(db, opportunity_id), repo.last_editor(db, opportunity_id))
        repo.replace_children(db, opportunity_id, body.degree_levels, field_ids, _rules(body))
        if demote:
            repo.add_verification_event(db, opportunity_id, admin_id, "marked_needs_review",
                                        "Key facts were edited after verification: "
                                        + ", ".join(sorted(changed & KEY_FACTS)))
        audit.record(db, actor_user_id=admin_id, action="opportunity_updated", entity_type="opportunity",
                     entity_id=opportunity_id, old_data={"version": body.version},
                     new_data={"version": new_version, "changed_fields": sorted(changed)})
        if before["status"] == "published" and changed & {"deadline_at", "is_rolling"}:
            # Same transaction as the edit: if the save fails or conflicts, no student is told about it.
            _notify_deadline_changed(db, opportunity_id, values, before["slug"])

    _commit_or_rollback(db, work)
    if changed & EMBEDDED_TEXT:
        _reembed(db, provider, opportunity_id)
    return detail(db, opportunity_id)


def _notify_deadline_changed(db: Session, opportunity_id: int, values: dict[str, Any], slug: str) -> None:
    """Tell students who saved or track a PUBLISHED listing that its deadline moved."""
    deadline = values["deadline_at"]
    if values["is_rolling"] or deadline is None:
        when, key = "now accepts applications on a rolling basis", "rolling"
    else:
        tz = values.get("deadline_timezone") or "UTC"
        when = f"now closes {deadline.astimezone(ZoneInfo(tz)):%d %b %Y, %H:%M} ({tz})"
        key = str(int(deadline.timestamp()))
    notification_repository.notify_watchers(
        db, opportunity_id, type_="system", title=f"Deadline changed: {values['title']}",
        body=f"An administrator updated this listing. It {when}.",
        link=f"/opportunities/{slug}",
        dedupe_key=f"deadline-changed:{opportunity_id}:{key}")


def change_status(db: Session, admin_id: int, opportunity_id: int, to_status: str, version: int) -> dict[str, Any]:
    row = repo.get_row(db, opportunity_id)
    if row is None:
        raise NotFoundError
    if to_status not in TRANSITIONS[row["status"]]:
        raise ValidationError(f"A listing cannot move from '{row['status']}' to '{to_status}'.")
    if to_status == "published" and row["deadline_at"] is not None and row["deadline_at"] < datetime.now(UTC):
        raise ValidationError("The deadline has already passed. Update the deadline before publishing.")

    def work() -> None:
        if repo.set_status(db, opportunity_id, version, to_status) is None:
            raise StaleVersionError(repo.get_row(db, opportunity_id), repo.last_editor(db, opportunity_id))
        audit.record(db, actor_user_id=admin_id, action="opportunity_status_changed", entity_type="opportunity",
                     entity_id=opportunity_id, old_data={"status": row["status"]}, new_data={"status": to_status})
        if row["status"] == "published" and to_status != "published":
            notification_repository.notify_watchers(
                db, opportunity_id, type_="status_changed", title=f"No longer listed: {row['title']}",
                body="An administrator removed this listing from the public catalogue. Your saved item and "
                     "application notes are kept.",
                link="/applications", dedupe_key=f"unlisted:{opportunity_id}:{version}")

    _commit_or_rollback(db, work)
    return detail(db, opportunity_id)


def verify(db: Session, admin_id: int, opportunity_id: int, body: VerificationIn) -> dict[str, Any]:
    row = repo.get_row(db, opportunity_id)
    if row is None:
        raise NotFoundError
    new_status = VERIFICATION_RESULT[body.action]
    source_ids = {s["id"] for s in repo.children(db, opportunity_id)["sources"]}
    if body.source_id is not None and body.source_id not in source_ids:
        raise ValidationError("That source does not belong to this listing.")
    if body.action == "verified":
        if row["is_sample_data"]:
            raise ValidationError("Sample listings are fictional and can never be marked as verified.")
        if body.source_id is None:
            raise ValidationError("Choose the official source you checked. A listing is verified against a source.")

    def work() -> None:
        if repo.set_verification(db, opportunity_id, body.version, new_status) is None:
            raise StaleVersionError(repo.get_row(db, opportunity_id), repo.last_editor(db, opportunity_id))
        if body.source_id is not None:
            db.execute(text("UPDATE official_sources SET last_checked_at = now() WHERE id = :s"), {"s": body.source_id})
        repo.add_verification_event(db, opportunity_id, admin_id, body.action, body.note, body.source_id,
                                    "verification_status", row["verification_status"], new_status)
        audit.record(db, actor_user_id=admin_id, action="opportunity_verification", entity_type="opportunity",
                     entity_id=opportunity_id, old_data={"verification_status": row["verification_status"]},
                     new_data={"verification_status": new_status, "source_id": body.source_id})

    _commit_or_rollback(db, work)
    return detail(db, opportunity_id)


def add_source(db: Session, admin_id: int, opportunity_id: int, body: SourceIn) -> dict[str, Any]:
    if repo.get_row(db, opportunity_id) is None:
        raise NotFoundError

    def work() -> None:
        if body.is_primary:  # the partial UNIQUE index allows ONE primary source per listing: demote the old one first
            db.execute(text("UPDATE official_sources SET is_primary = false WHERE opportunity_id = :o AND is_primary"),
                       {"o": opportunity_id})
        source_id = db.execute(text("""
            INSERT INTO official_sources (opportunity_id, url, source_type, title, is_primary)
            VALUES (:o, :url, :type, :title, :primary) RETURNING id
        """), {"o": opportunity_id, "url": body.url, "type": body.source_type, "title": body.title,
               "primary": body.is_primary}).scalar_one()
        audit.record(db, actor_user_id=admin_id, action="source_added", entity_type="opportunity",
                     entity_id=opportunity_id, new_data={"source_id": source_id, "url": body.url})

    try:
        _commit_or_rollback(db, work)
    except IntegrityError as exc:
        raise ValidationError("This source URL is already listed for this opportunity.") from exc
    return detail(db, opportunity_id)


def delete_source(db: Session, admin_id: int, opportunity_id: int, source_id: int) -> dict[str, Any]:
    def work() -> None:
        url = db.execute(text("DELETE FROM official_sources WHERE id = :s AND opportunity_id = :o RETURNING url"),
                         {"s": source_id, "o": opportunity_id}).scalar()
        if url is None:
            raise NotFoundError
        audit.record(db, actor_user_id=admin_id, action="source_removed", entity_type="opportunity",
                     entity_id=opportunity_id, old_data={"source_id": source_id, "url": url})

    _commit_or_rollback(db, work)
    return detail(db, opportunity_id)


# ---------------------------------------------------------------- documents

def list_documents(db: Session) -> list[dict[str, Any]]:
    return [dict(r) for r in db.execute(text("""
        SELECT d.id, d.original_filename, d.opportunity_id, o.title AS opportunity_title, d.page_count,
               d.file_size_bytes, d.processing_status, d.review_status, u.full_name AS uploaded_by_name, d.created_at,
               (SELECT count(*) FROM document_chunks c WHERE c.document_id = d.id) AS chunk_count
        FROM knowledge_documents d
        JOIN users u ON u.id = d.uploaded_by
        LEFT JOIN opportunities o ON o.id = d.opportunity_id
        ORDER BY d.created_at DESC, d.id DESC
    """)).mappings()]


def review_document(db: Session, admin_id: int, document_id: int, review_status: str) -> None:
    def work() -> None:
        old = db.execute(text("SELECT review_status FROM knowledge_documents WHERE id = :d FOR UPDATE"),
                         {"d": document_id}).scalar()
        if old is None:
            raise NotFoundError
        db.execute(text("UPDATE knowledge_documents SET review_status = :s, reviewed_by = :a, reviewed_at = now() "
                        "WHERE id = :d"), {"s": review_status, "a": admin_id, "d": document_id})
        audit.record(db, actor_user_id=admin_id, action="document_reviewed", entity_type="knowledge_document",
                     entity_id=document_id, old_data={"review_status": old}, new_data={"review_status": review_status})

    _commit_or_rollback(db, work)


def delete_document(db: Session, admin_id: int, document_id: int) -> str:
    """Deletes the row (chunks go with it: ON DELETE CASCADE). Returns the stored file name to remove after COMMIT."""
    def work() -> str:
        row = db.execute(text("DELETE FROM knowledge_documents WHERE id = :d RETURNING storage_path, "
                              "original_filename, opportunity_id"), {"d": document_id}).first()
        if row is None:
            raise NotFoundError
        audit.record(db, actor_user_id=admin_id, action="document_deleted", entity_type="knowledge_document",
                     entity_id=document_id, old_data={"filename": row.original_filename,
                                                      "opportunity_id": row.opportunity_id})
        return row.storage_path

    return _commit_or_rollback(db, work)


def overview(db: Session) -> dict[str, Any]:
    def grouped(sql: str) -> dict[str, int]:
        return {k: v for k, v in db.execute(text(sql)).all()}

    return {
        "users_by_role": grouped("SELECT role, count(*) FROM users GROUP BY role"),
        "listings_by_status": grouped("SELECT status, count(*) FROM opportunities GROUP BY status"),
        "listings_by_verification": grouped(
            "SELECT verification_status, count(*) FROM opportunities GROUP BY verification_status"),
        "published_needing_review": db.execute(text(
            "SELECT count(*) FROM opportunities WHERE status = 'published' AND verification_status = 'needs_review'"
        )).scalar_one(),
        "documents_by_review": grouped("SELECT review_status, count(*) FROM knowledge_documents GROUP BY 1"),
        "applications_total": db.execute(text("SELECT count(*) FROM applications")).scalar_one(),
        "deadlines_next_14_days": db.execute(text(
            "SELECT count(*) FROM v_opportunities_public WHERE NOT is_rolling AND deadline_at "
            "BETWEEN now() AND now() + interval '14 days'")).scalar_one(),
    }
