"""FastAPI application entry point."""
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.admin import router as admin_router
from app.api.applications import router as applications_router
from app.api.assistant import router as assistant_router
from app.api.auth import router as auth_router
from app.api.health import router as health_router
from app.api.notifications import router as notifications_router
from app.api.opportunities import router as opportunities_router
from app.api.profile import router as profile_router
from app.api.public import router as public_router
from app.api.recommendations import router as recommendations_router
from app.core.config import Settings, get_settings

# Sent with every API response. The API returns JSON and PDFs only, so it never needs to be framed or sniffed.
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",  # the browser must trust Content-Type (no "this JSON is really HTML")
    "X-Frame-Options": "DENY",  # no clickjacking through an <iframe>
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-site",
}


def create_app(settings: Settings) -> FastAPI:
    production = settings.is_production
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="AI-powered opportunity discovery and application management API.",
        # The interactive docs help during development but advertise every endpoint, so production hides them.
        docs_url=None if production else "/docs",
        redoc_url=None if production else "/redoc",
        openapi_url=None if production else "/openapi.json",
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next) -> Response:
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        if request.url.path.startswith("/api/") and request.method == "GET":
            # Personal data (profile, applications, notifications) must not be kept by shared caches or proxies.
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    # CORS: lets the browser (Next.js on localhost:3000) call this API on localhost:8000.
    # Only the listed origins may send the login cookie (allow_credentials needs an explicit list, never "*").
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "Authorization", "Accept"],
    )

    for router in (health_router, public_router, auth_router, admin_router, opportunities_router,
                   applications_router, profile_router, recommendations_router, assistant_router,
                   notifications_router):
        app.include_router(router, prefix="/api")
    return app


app = create_app(get_settings())
