"""Business rules for registration and login."""
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models import User
from app.repositories import user_repository
from app.services import audit


class EmailAlreadyRegisteredError(Exception):
    pass


class InvalidCredentialsError(Exception):
    pass


def register_student(db: Session, *, email: str, full_name: str, password: str) -> User:
    """Create user + empty profile + preferences + audit record in ONE transaction."""
    email = email.strip().lower()
    if user_repository.get_by_email(db, email) is not None:
        raise EmailAlreadyRegisteredError
    try:
        user = user_repository.create_student(
            db, email=email, full_name=full_name, password_hash=hash_password(password)
        )
        audit.record(
            db, actor_user_id=user.id, action="register", entity_type="user", entity_id=user.id,
            new_data={"email": email, "role": "student"},
        )
        db.commit()
    except IntegrityError as exc:  # two sign-ups with the same email at the same moment
        db.rollback()
        raise EmailAlreadyRegisteredError from exc
    db.refresh(user)
    return user


def authenticate(db: Session, *, email: str, password: str) -> User:
    """Return the user if the credentials are valid. Same error for every failure reason."""
    user = user_repository.get_by_email(db, email)
    password_ok = verify_password(password, user.password_hash if user else None)
    if user is None or not password_ok or not user.is_active:
        raise InvalidCredentialsError
    user_repository.mark_logged_in(db, user)
    audit.record(db, actor_user_id=user.id, action="login", entity_type="user", entity_id=user.id)
    db.commit()
    db.refresh(user)
    return user
