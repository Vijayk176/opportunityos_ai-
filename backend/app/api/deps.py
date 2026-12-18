"""Reusable FastAPI dependencies: current user and role checks."""
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import User
from app.repositories import user_repository

DbSession = Annotated[Session, Depends(get_db)]

_UNAUTHENTICATED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Not authenticated.",
    headers={"WWW-Authenticate": "Bearer"},
)


def _token_from_request(request: Request) -> str | None:
    """Browser: httpOnly cookie. API clients / Swagger: 'Authorization: Bearer <token>'."""
    cookie = request.cookies.get(get_settings().auth_cookie_name)
    if cookie:
        return cookie
    header = request.headers.get("Authorization", "")
    scheme, _, token = header.partition(" ")
    return token if scheme.lower() == "bearer" and token else None


def get_current_user(request: Request, db: DbSession) -> User:
    token = _token_from_request(request)
    if token is None:
        raise _UNAUTHENTICATED
    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise _UNAUTHENTICATED from None
    user = user_repository.get_by_id(db, user_id)
    if user is None or not user.is_active:
        raise _UNAUTHENTICATED
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_optional_user(request: Request, db: DbSession) -> User | None:
    """For public pages that show extra info when logged in (e.g. the 'Saved' state)."""
    try:
        return get_current_user(request, db)
    except HTTPException:
        return None


OptionalUser = Annotated[User | None, Depends(get_optional_user)]


def require_admin(user: CurrentUser) -> User:
    # Role is read from the DATABASE, not trusted from the token, so a demoted admin loses access immediately.
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator access required.")
    return user


AdminUser = Annotated[User, Depends(require_admin)]
