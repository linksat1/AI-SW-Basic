import os
import tempfile
from pathlib import Path

import pytest

# app.main 을 import 하기 전에 실제 DB/로그/외부 API 를 쓰지 않도록 환경을 고정한다.
_TMP = Path(tempfile.mkdtemp(prefix="chatbot-test-"))
os.environ.update(
    {
        "AI_PROVIDER": "mock",
        "DATABASE_PATH": str(_TMP / "import.db"),
        "LOG_FILE": str(_TMP / "import.log"),
        "SECRET_KEY": "test-secret",
        "ANTHROPIC_API_KEY": "",
    }
)

from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402


def make_settings(tmp_path: Path, **overrides) -> Settings:
    values = dict(
        secret_key="test-secret",
        database_path=tmp_path / "test.db",
        log_file=tmp_path / "test.log",
        ai_provider="mock",
        anthropic_api_key="",
        admin_usernames=["admin"],
    )
    values.update(overrides)
    return Settings(**values)


@pytest.fixture
def settings(tmp_path):
    return make_settings(tmp_path)


@pytest.fixture
def app(settings):
    return create_app(settings)


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c


def signup(client, username="alice", password="password123"):
    return client.post(
        "/signup",
        data={"username": username, "password": password, "password_confirm": password},
        follow_redirects=False,
    )


@pytest.fixture
def logged_in(client):
    assert signup(client).status_code == 303
    return client
