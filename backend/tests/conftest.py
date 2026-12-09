"""Test fixtures. Environment is configured before app modules are imported."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

_TMP = Path(tempfile.mkdtemp(prefix="edc-tests-"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP / 'test.db').as_posix()}"
os.environ["JWT_SECRET"] = "test-secret-key-for-pytest-only-0123456789abcdef"
os.environ["SEED_PASSWORD"] = "TestPass123!"
os.environ["DATA_DIR"] = str(_TMP / "data")
os.environ["EVIDENCE_DIR"] = str(_TMP / "evidence")
os.environ["FERNET_KEY"] = ""
os.environ["INGEST_ENABLED"] = "false"
os.environ["DETECTION_ENABLED"] = "false"
os.environ["MIGRATIONS_ENABLED"] = "false"
os.environ["DEBUG"] = "true"

from app.db import session as db_session  # noqa: E402
from app.db.models import Base  # noqa: E402
from app.db.seed import seed_database  # noqa: E402
from app.main import app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from tests.support import auth_headers, login  # noqa: E402


@pytest.fixture()
def client() -> TestClient:
    Base.metadata.drop_all(bind=db_session.engine)
    Base.metadata.create_all(bind=db_session.engine)
    seed_database()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def admin_headers(client: TestClient) -> dict:
    return auth_headers(login(client, "admin@demo.local")["access_token"])


@pytest.fixture()
def operator_headers(client: TestClient) -> dict:
    return auth_headers(login(client, "operator@demo.local")["access_token"])


@pytest.fixture()
def responder_headers(client: TestClient) -> dict:
    return auth_headers(login(client, "responder@demo.local")["access_token"])
