"""Authentication endpoints: register, login, logout, current user."""
from fastapi import APIRouter, HTTPException, Request, Response, status

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.core.rate_limit import login_throttle
from app.core.security import create_access_token
from app.models import User
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest, UserOut
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _issue_session(response: Response, user: User) -> AuthResponse:
    settings = get_settings()
    token = create_access_token(user.id, user.role)
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=token,
        httponly=True,      # JavaScript cannot read it -> protects against token theft via XSS
        samesite="lax",     # not sent on cross-site POSTs -> CSRF protection
        secure=settings.auth_cookie_secure,
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )
    return AuthResponse(user=UserOut.model_validate(user), access_token=token)


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, response: Response, db: DbSession) -> AuthResponse:
    """Create a STUDENT account and sign it in. Admin accounts cannot self-register."""
    try:
        user = auth_service.register_student(
            db, email=body.email, full_name=body.full_name, password=body.password
        )
    except auth_service.EmailAlreadyRegisteredError:
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.") from None
    return _issue_session(response, user)


@router.post("/login", response_model=AuthResponse)
def login(body: LoginRequest, request: Request, response: Response, db: DbSession) -> AuthResponse:
    ip = request.client.host if request.client else "unknown"
    wait = login_throttle.retry_after(body.email, ip)
    if wait:
        # Checked BEFORE the password, so a locked-out attacker learns nothing, even with the right password.
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            f"Too many failed login attempts. Try again in {max(1, round(wait / 60))} minute(s).",
                            headers={"Retry-After": str(wait)})
    try:
        user = auth_service.authenticate(db, email=body.email, password=body.password)
    except auth_service.InvalidCredentialsError:
        login_throttle.record_failure(body.email, ip)
        # One generic message: do not reveal whether the email exists
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password.") from None
    login_throttle.reset(body.email, ip)
    return _issue_session(response, user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> Response:
    settings = get_settings()
    response.delete_cookie(settings.auth_cookie_name, path="/", httponly=True, samesite="lax",
                           secure=settings.auth_cookie_secure)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)
