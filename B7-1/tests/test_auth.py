from fastapi.testclient import TestClient

from conftest import signup


def test_signup_logs_in_and_redirects_to_chat(client):
    res = signup(client)
    assert res.status_code == 303
    assert res.headers["location"] == "/chat"
    assert client.get("/chat").status_code == 200


def test_password_is_stored_hashed(client, app):
    signup(client, "bob", "secretpass1")
    row = app.state.db.get_user_by_username("bob")
    assert row["password_hash"] != "secretpass1"
    assert row["password_hash"].startswith("pbkdf2_sha256$")


def test_duplicate_username_rejected(client):
    signup(client, "carol")
    client.post("/logout")
    res = signup(client, "carol")
    assert res.status_code == 409
    assert "이미 사용 중인 아이디" in res.text


def test_signup_validation(client):
    res = client.post("/signup", data={"username": "a", "password": "password123", "password_confirm": "password123"})
    assert res.status_code == 400
    res = client.post("/signup", data={"username": "dave", "password": "short", "password_confirm": "short"})
    assert res.status_code == 400
    res = client.post("/signup", data={"username": "dave", "password": "password123", "password_confirm": "different1"})
    assert res.status_code == 400 and "일치하지 않습니다" in res.text


def test_login_logout(client, app):
    signup(client, "erin", "password123")
    client.post("/logout")
    assert client.get("/chat", follow_redirects=False).status_code == 303

    bad = client.post("/login", data={"username": "erin", "password": "wrongpass"})
    assert bad.status_code == 401

    ok = client.post("/login", data={"username": "erin", "password": "password123"}, follow_redirects=False)
    assert ok.status_code == 303 and ok.headers["location"] == "/chat"
    assert client.get("/chat").status_code == 200


def test_anonymous_cannot_use_chat(client):
    page = client.get("/chat", follow_redirects=False)
    assert page.status_code == 303
    assert page.headers["location"].startswith("/login")

    res = client.post("/api/chat", json={"message": "안녕"})
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "NOT_AUTHENTICATED"
    assert client.get("/api/me/chats").status_code == 401


def test_admin_access_control(app):
    with TestClient(app) as user_client, TestClient(app) as admin_client:
        signup(user_client, "frank")
        user_client.post("/api/chat", json={"message": "hello"})
        assert user_client.get("/api/admin/chats").status_code == 403
        assert user_client.get("/admin").status_code == 403

        signup(admin_client, "admin")  # ADMIN_USERNAMES 에 포함된 아이디
        res = admin_client.get("/api/admin/chats", params={"username": "frank"})
        assert res.status_code == 200
        body = res.json()
        assert body["total"] == 1 and body["items"][0]["username"] == "frank"
        assert admin_client.get("/admin").status_code == 200
        users = admin_client.get("/api/admin/users").json()["items"]
        assert {u["username"] for u in users} == {"frank", "admin"}
