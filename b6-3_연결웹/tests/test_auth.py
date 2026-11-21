import pytest

from tests.conftest import login

PROTECTED = ["/app", "/app/items", "/app/items/new", "/app/items/1", "/app/rentals", "/app/rentals/1", "/app/members", "/app/members/1"]


@pytest.mark.parametrize("path", PROTECTED)
def test_protected_paths_redirect_to_login(client, path):
    r = client.get(path, follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"].startswith("/login?next=")


def test_protected_post_is_blocked_without_login(client):
    r = client.post("/app/rentals/2/approve", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith("/login")


@pytest.mark.parametrize("path", ["/", "/login", "/signup"])
def test_public_paths_are_open(client, path):
    assert client.get(path).status_code == 200


def test_ui_changes_with_login_state(client):
    before = client.get("/").text
    assert "로그인</a>" in before and "환영합니다" not in before and 'href="/app/items"' not in before.split("<main")[0]

    login(client, "alice", "alice1234")
    after = client.get("/").text
    assert "앨리스</b>님 환영합니다" in after and "로그아웃" in after and 'href="/app/items"' in after


def test_login_failure_shows_message(client):
    r = login(client, "alice", "wrong-password")
    assert r.status_code == 401
    assert "로그인 실패" in r.text
    assert client.get("/app", follow_redirects=False).status_code == 303


def test_login_success_and_next_redirect(client):
    r = client.post("/login", data={"username": "bob", "password": "bob12345", "next": "/app/items"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/app/items"
    page = client.get("/app/items").text
    assert "로그인 성공" in page


def test_open_redirect_is_blocked(client):
    r = client.post("/login", data={"username": "bob", "password": "bob12345", "next": "https://evil.example"}, follow_redirects=False)
    assert r.headers["location"] == "/app"


def test_logout(client):
    login(client, "alice", "alice1234")
    client.post("/logout")
    assert client.get("/app", follow_redirects=False).status_code == 303


def test_signup_hashes_password_and_logs_in(client):
    r = client.post("/signup", data={"username": "dave", "nickname": "데이브", "password": "dave12345", "password_confirm": "dave12345"}, follow_redirects=False)
    assert r.status_code == 303
    assert "데이브</b>님 환영합니다" in client.get("/app").text

    from app.models import User
    with client.app.state.session_factory() as db:
        user = db.query(User).filter_by(username="dave").one()
        assert user.password_hash != "dave12345" and user.password_hash.startswith("$2")


def test_signup_validation(client):
    r = client.post("/signup", data={"username": "alice", "nickname": "x", "password": "12345678", "password_confirm": "12345678"})
    assert r.status_code == 400 and "이미 사용 중인 아이디" in r.text
