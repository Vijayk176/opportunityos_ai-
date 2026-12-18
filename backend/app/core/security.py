"""Password hashing (Argon2id) and signed access tokens (JWT)."""
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core.config import get_settings

_password_hash = PasswordHash.recommended()  # Argon2id with safe default parameters

# A real hash of a random value. Used to spend the same time verifying a password when the
# email does not exist, so attackers cannot discover registered emails by measuring timing.
_DUMMY_HASH = _password_hash.hash("timing-attack-protection-dummy-password")


def hash_password(plain_password: str) -> str:
    """Return a salted Argon2 hash. The plain password is never stored."""
    return _password_hash.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str | None) -> bool:
    if hashed_password is None:
        _password_hash.verify(plain_password, _DUMMY_HASH)
        return False
    return _password_hash.verify(plain_password, hashed_password)


def create_access_token(user_id: int, role: str) -> str:
    """Sign a short-lived token that says who the user is and which role they have."""
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "role": role,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret_key.get_secret_value(), algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    """Verify signature and expiry. Raises jwt.PyJWTError if the token is invalid."""
    settings = get_settings()
    return jwt.decode(
        token,
        settings.jwt_secret_key.get_secret_value(),
        algorithms=[settings.jwt_algorithm],  # never accept an algorithm chosen by the token
        options={"require": ["sub", "exp", "iat"]},
    )
