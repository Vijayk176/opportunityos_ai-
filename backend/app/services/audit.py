"""Write audit records. Always called INSIDE the caller's transaction."""
from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditLog


def record(
    db: Session,
    *,
    actor_user_id: int | None,
    action: str,
    entity_type: str,
    entity_id: int,
    old_data: dict[str, Any] | None = None,
    new_data: dict[str, Any] | None = None,
) -> None:
    # Never pass passwords, hashes or tokens in old_data/new_data.
    db.add(
        AuditLog(
            actor_user_id=actor_user_id, action=action, entity_type=entity_type,
            entity_id=entity_id, old_data=old_data, new_data=new_data,
        )
    )
