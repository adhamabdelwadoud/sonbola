import os
import sys
import tempfile
from pathlib import Path

_tmp = tempfile.mkdtemp(prefix="sanbula_test_")
# never hit a real cloud DB from .env: tests use SQLite unless DATABASE_URL is set explicitly (CI runs them on Postgres too)
os.environ.setdefault("DATABASE_URL", "")
os.environ.update(DATA_DIR=_tmp, LLM_PROVIDER="mock", ADMIN_USER="admin", ADMIN_PASSWORD="secret123", SECRET_KEY="test")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

SAMPLES = Path(__file__).resolve().parents[2] / "sample_data"


@pytest.fixture(scope="session")
def client():
    from app.main import app
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def admin_headers(client):
    r = client.post("/api/auth/login", json={"username": "admin", "password": "secret123"})
    assert r.status_code == 200
    return {"Authorization": "Bearer " + r.json()["token"]}
