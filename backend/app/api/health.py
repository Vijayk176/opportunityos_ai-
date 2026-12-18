"""Health-check endpoint: proves the API is running AND can talk to PostgreSQL."""
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
def health(db: Session = Depends(get_db)) -> JSONResponse:
    try:
        pg_version = db.execute(text("SHOW server_version")).scalar_one()
        pgvector_version = db.execute(
            text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
        ).scalar_one_or_none()
    except SQLAlchemyError:
        # Do not leak connection details or passwords in the response
        return JSONResponse(
            status_code=503,
            content={"status": "error", "database": "unreachable"},
        )

    return JSONResponse(
        content={
            "status": "ok",
            "database": "connected",
            "postgres_version": pg_version,
            "pgvector_version": pgvector_version,  # null until the extension is created
        }
    )
