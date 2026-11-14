import time

import jwt

from conftest import register


def test_signup_returns_201_without_password(client, app):
    res = client.post("/api/auth/signup", json={"email": "New@Example.com", "nickname": "새사람", "password": "password123"})
    assert res.status_code == 201
    assert res.headers["location"] == "/api/users/me"
    body = res.json()
    assert body["email"] == "new@example.com"  # 소문자로 정규화
    assert "password" not in body and "password_hash" not in body
    stored = app.state.db.get_user_by_email("new@example.com")["password_hash"]
    assert stored.startswith("pbkdf2_sha256$") and "password123" not in stored


def test_signup_validation_and_duplicate(client):
    bad = [
        {"email": "not-an-email", "nickname": "닉네임", "password": "password123"},
        {"email": "a@b.com", "nickname": "닉", "password": "short"},
        {"email": "a@b.com", "nickname": " ", "password": "password123"},
    ]
    for payload in bad:
        res = client.post("/api/auth/signup", json=payload)
        assert res.status_code == 422, payload
        assert res.json()["error"]["code"] == "VALIDATION_ERROR"

    register(client, "dup@example.com")
    res = client.post("/api/auth/signup", json={"email": "DUP@example.com", "nickname": "또다른", "password": "password123"})
    assert res.status_code == 409 and res.json()["error"]["code"] == "EMAIL_TAKEN"


def test_login_issues_jwt(client, app):
    register(client)
    res = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "password123"})
    body = res.json()
    assert body["token_type"] == "bearer" and body["expires_in"] > 0
    payload = jwt.decode(body["access_token"], app.state.jwt_secret, algorithms=["HS256"])
    assert payload["sub"] == str(body["user"]["id"]) and payload["jti"]

    wrong = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "wrongpass1"})
    assert wrong.status_code == 401 and wrong.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_me_requires_valid_token(client, alice):
    assert client.get("/api/users/me", headers=alice).json()["nickname"] == "앨리스"
    res = client.get("/api/users/me")
    assert res.status_code == 401 and res.headers["www-authenticate"] == "Bearer"
    res = client.get("/api/users/me", headers={"Authorization": "Bearer garbage"})
    assert res.status_code == 401 and res.json()["error"]["code"] == "INVALID_TOKEN"


def test_expired_and_forged_tokens_rejected(client, app, alice):
    me = client.get("/api/users/me", headers=alice).json()
    now = int(time.time())
    expired = jwt.encode({"sub": str(me["id"]), "jti": "x", "iat": now - 7200, "exp": now - 3600},
                         app.state.jwt_secret, algorithm="HS256")
    res = client.get("/api/users/me", headers={"Authorization": f"Bearer {expired}"})
    assert res.json()["error"]["code"] == "TOKEN_EXPIRED"

    forged = jwt.encode({"sub": str(me["id"]), "jti": "y", "exp": now + 3600}, "other-secret-other-secret-123456",
                        algorithm="HS256")
    assert client.get("/api/users/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_logout_revokes_token(client, alice):
    assert client.post("/api/auth/logout", headers=alice).status_code == 204
    res = client.get("/api/users/me", headers=alice)
    assert res.status_code == 401 and res.json()["error"]["code"] == "TOKEN_REVOKED"
    assert client.post("/api/chat/sessions", json={}, headers=alice).status_code == 401
