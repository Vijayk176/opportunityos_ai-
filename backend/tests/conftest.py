"""Shared pytest fixtures."""
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection
from sqlalchemy.orm import Session

from app.db.session import engine, get_db
from app.main import app


@pytest.fixture
def db_conn() -> Generator[Connection, None, None]:
    """A connection inside a transaction that is ALWAYS rolled back.

    Tests can insert anything they like; the database is left exactly as it was.
    """
    with engine.connect() as conn:
        trans = conn.begin()
        try:
            yield conn
        finally:
            trans.rollback()


@pytest.fixture
def client(db_conn: Connection) -> Generator[TestClient, None, None]:
    """API client whose requests run inside the test's rolled-back transaction.

    join_transaction_mode="create_savepoint": when the app calls session.commit(), only a
    SAVEPOINT is released; the outer transaction is still rolled back after the test.
    """

    def override_get_db() -> Generator[Session, None, None]:
        session = Session(bind=db_conn, join_transaction_mode="create_savepoint")
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture(autouse=True)
def _fresh_login_throttle() -> Generator[None, None, None]:
    """Every test starts with an empty failed-login counter (it lives in memory)."""
    from app.core.rate_limit import login_throttle

    login_throttle.reset()
    yield
    login_throttle.reset()
