import logging

from app.ai import AIResult


def new_session(client, headers, title=None):
    res = client.post("/api/chat/sessions", json={"title": title} if title else {}, headers=headers)
    assert res.status_code == 201, res.text
    return res.json()


def test_chat_requires_login(client):
    assert client.get("/api/chat/sessions").status_code == 401
    assert client.post("/api/chat/sessions", json={}).status_code == 401
    assert client.post("/api/chat/sessions/1/messages", json={"content": "hi"}).status_code == 401


def test_session_lifecycle(client, alice):
    s = new_session(client, alice)
    assert s["title"] == "새 대화" and s["message_count"] == 0
    assert client.get("/api/chat/sessions", headers=alice).json()[0]["id"] == s["id"]

    res = client.post(f"/api/chat/sessions/{s['id']}/messages", json={"content": "배포 방법 알려줘"}, headers=alice)
    assert res.status_code == 201
    body = res.json()
    assert body["user_message"]["role"] == "user" and body["assistant_message"]["role"] == "assistant"
    assert body["session"]["title"] == "배포 방법 알려줘"  # 첫 메시지로 제목 자동 설정
    assert body["session"]["message_count"] == 2

    msgs = client.get(f"/api/chat/sessions/{s['id']}/messages", headers=alice).json()
    assert [m["role"] for m in msgs] == ["user", "assistant"]

    res = client.patch(f"/api/chat/sessions/{s['id']}", json={"title": "배포 정리"}, headers=alice)
    assert res.status_code == 200 and res.json()["title"] == "배포 정리"

    assert client.delete(f"/api/chat/sessions/{s['id']}", headers=alice).status_code == 204
    assert client.get(f"/api/chat/sessions/{s['id']}", headers=alice).status_code == 404


def test_other_users_session_is_hidden(client, alice, bob):
    s = new_session(client, alice, "앨리스의 대화")
    client.post(f"/api/chat/sessions/{s['id']}/messages", json={"content": "비밀 질문"}, headers=alice)

    assert client.get("/api/chat/sessions", headers=bob).json() == []
    for method, path, body in [
        ("GET", f"/api/chat/sessions/{s['id']}", None),
        ("GET", f"/api/chat/sessions/{s['id']}/messages", None),
        ("POST", f"/api/chat/sessions/{s['id']}/messages", {"content": "끼어들기"}),
        ("PATCH", f"/api/chat/sessions/{s['id']}", {"title": "탈취"}),
        ("DELETE", f"/api/chat/sessions/{s['id']}", None),
    ]:
        res = client.request(method, path, json=body, headers=bob)
        assert res.status_code == 404, (method, path)
        assert res.json()["error"]["code"] == "SESSION_NOT_FOUND"

    # 앨리스의 데이터는 그대로
    assert len(client.get(f"/api/chat/sessions/{s['id']}/messages", headers=alice).json()) == 2
    assert client.get(f"/api/chat/sessions/{s['id']}", headers=alice).json()["title"] == "앨리스의 대화"


def test_context_is_per_session(client, alice):
    s1, s2 = new_session(client, alice), new_session(client, alice)
    client.post(f"/api/chat/sessions/{s1['id']}/messages", json={"content": "배포 방법"}, headers=alice)
    same = client.post(f"/api/chat/sessions/{s1['id']}/messages", json={"content": "내가 방금 뭘 물어봤지?"}, headers=alice)
    assert "배포 방법" in same.json()["assistant_message"]["content"]
    other = client.post(f"/api/chat/sessions/{s2['id']}/messages", json={"content": "내가 방금 뭘 물어봤지?"}, headers=alice)
    assert "배포 방법" not in other.json()["assistant_message"]["content"]


def test_context_limit(tmp_path):
    from fastapi.testclient import TestClient

    from app.main import create_app
    from conftest import make_settings, register

    app = create_app(make_settings(tmp_path, context_turns=2))
    seen = {}

    async def fake(history, question):
        seen["history"] = history
        return AIResult(f"a-{question}", "mock", 1)

    app.state.ai.generate = fake
    with TestClient(app) as c:
        h = register(c)
        sid = c.post("/api/chat/sessions", json={}, headers=h).json()["id"]
        for i in range(4):
            c.post(f"/api/chat/sessions/{sid}/messages", json={"content": f"q{i}"}, headers=h)
    assert seen["history"] == [("q1", "a-q1"), ("q2", "a-q2")]


def test_message_validation(client, alice, app):
    s = new_session(client, alice)
    res = client.post(f"/api/chat/sessions/{s['id']}/messages", json={"content": "  "}, headers=alice)
    assert res.status_code == 422 and res.json()["error"]["field"] == "content"
    long = "가" * (app.state.settings.max_message_chars + 1)
    res = client.post(f"/api/chat/sessions/{s['id']}/messages", json={"content": long}, headers=alice)
    assert res.status_code == 422 and res.json()["error"]["code"] == "MESSAGE_TOO_LONG"


def test_ai_failure_is_reported_and_recorded(client, alice, caplog):
    caplog.set_level(logging.INFO, logger="chatbot")
    s = new_session(client, alice)
    client.post(f"/api/chat/sessions/{s['id']}/messages", json={"content": "첫 질문"}, headers=alice)
    res = client.post(f"/api/chat/sessions/{s['id']}/messages", json={"content": "!timeout 요약해줘"}, headers=alice)
    assert res.status_code == 504 and res.json()["error"]["code"] == "AI_TIMEOUT"

    msgs = client.get(f"/api/chat/sessions/{s['id']}/messages", headers=alice).json()
    assert msgs[-1]["role"] == "user" and msgs[-1]["status"] == "error" and msgs[-1]["error_code"] == "AI_TIMEOUT"
    # 실패한 질문은 문맥에서 빠진다
    res = client.post(f"/api/chat/sessions/{s['id']}/messages", json={"content": "직전 질문?"}, headers=alice)
    assert "첫 질문" in res.json()["assistant_message"]["content"]
    for event in ("request_received", "ai_call_start", "ai_call_failure", "ai_call_success", "db_save_success"):
        assert event in caplog.text, event


def test_unknown_session_and_bad_id(client, alice):
    assert client.get("/api/chat/sessions/999", headers=alice).status_code == 404
    assert client.get("/api/chat/sessions/abc", headers=alice).status_code == 422
