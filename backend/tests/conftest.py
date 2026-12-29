import os
from collections.abc import Generator
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.database import Base, get_db
from app.main import app
from app.services.gmail_storage import GmailStorage


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    url = os.environ.get("TEST_DATABASE_URL", "sqlite://")
    options = (
        {"connect_args": {"check_same_thread": False}, "poolclass": StaticPool}
        if url == "sqlite://"
        else {}
    )
    engine = create_engine(url, **options)
    if url == "sqlite://":
        event.listen(
            engine, "connect", lambda connection, _: connection.execute("PRAGMA foreign_keys=ON")
        )
    Base.metadata.create_all(engine)

    def override() -> Generator[Session, None, None]:
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = override
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def session(client: TestClient) -> Generator[Session, None, None]:
    sessions = app.dependency_overrides[get_db]()
    db = next(sessions)
    try:
        yield db
    finally:
        sessions.close()


@pytest.fixture
def configured(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> GmailStorage:
    monkeypatch.setattr(settings, "gmail_enabled", True)
    monkeypatch.setattr(settings, "gmail_client_id", "fixture-client")
    monkeypatch.setattr(settings, "gmail_client_secret", "fixture-only-not-a-real-secret")
    monkeypatch.setattr(settings, "gmail_token_key", Fernet.generate_key().decode())
    monkeypatch.setattr(settings, "gmail_storage_path", str(tmp_path / "gmail.enc"))
    return GmailStorage()
