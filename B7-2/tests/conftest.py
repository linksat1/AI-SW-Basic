import os
import tempfile
from pathlib import Path

import pytest

# app.main 을 import 하기 전에 실제 DB/로그/외부 API 를 쓰지 않도록 환경을 고정한다.
_TMP = Path(tempfile.mkdtemp(prefix="chatbot2-test-"))
os.environ.update({
    "AI_PROVIDER": "mock",
    "DATABASE_PATH": str(_TMP / "import.db"),
    "LOG_FILE": str(_TMP / "import.log"),
    "JWT_SECRET": "test-secret-test-secret-test-secret",
    "ANTHROPIC_API_KEY": "",
})

from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402


def make_settings(tmp_path: Path, **overrides) -> Settings:
    values = dict(jwt_secret="test-secret-test-secret-test-secret", database_path=tmp_path / "test.db",
                  log_file=tmp_path / "test.log", ai_provider="mock", anthropic_api_key="")
    values.update(overrides)
    return Settings(**values)


@pytest.fixture
def app(tmp_path):
    return create_app(make_settings(tmp_path))


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c


def register(client, email="alice@example.com", nickname="앨리스", password="password123") -> dict:
    """회원가입 + 로그인 후 Authorization 헤더를 돌려준다."""
    res = client.post("/api/auth/signup", json={"email": email, "nickname": nickname, "password": password})
    assert res.status_code == 201, res.text
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.fixture
def alice(client):
    return register(client)


@pytest.fixture
def bob(client):
    return register(client, "bob@example.com", "밥밥")
