import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client(tmp_path):
    """매 테스트마다 임시 SQLite 파일 + 시드 데이터로 새 앱을 만든다."""
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", seed=True, secret_key="test-secret")
    with TestClient(app) as c:
        yield c


def login(client, username, password):
    return client.post("/login", data={"username": username, "password": password}, follow_redirects=False)
