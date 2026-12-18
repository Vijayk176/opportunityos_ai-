"""Database access for users (no business rules here)."""
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import StudentProfile, User, UserPreference


def get_by_id(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)


def get_by_email(db: Session, email: str) -> User | None:
    # Uses the unique index on lower(email)
    return db.scalar(select(User).where(func.lower(User.email) == email.lower()))


def create_student(db: Session, *, email: str, full_name: str, password_hash: str) -> User:
    user = User(email=email, full_name=full_name, password_hash=password_hash, role="student")
    db.add(user)
    db.flush()  # assigns user.id without committing
    db.add_all([StudentProfile(user_id=user.id), UserPreference(user_id=user.id)])
    return user


def mark_logged_in(db: Session, user: User) -> None:
    user.last_login_at = datetime.now(UTC)


def count_by_role(db: Session) -> dict[str, int]:
    rows = db.execute(select(User.role, func.count()).group_by(User.role)).all()
    return {role: count for role, count in rows}
