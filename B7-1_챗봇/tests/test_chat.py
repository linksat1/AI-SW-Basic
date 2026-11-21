import logging

import anthropic
import httpx2

from app.ai import AIClient, AIError, build_messages
from conftest import make_settings


def test_chat_success_is_saved_and_listed(logged_in, app):
    res = logged_in.post("/api/chat", json={"message": "배포 방법 알려줘"})
    assert res.status_code == 200
    body = res.json()
    assert body["answer"] and body["saved"] is True and body["chat_id"]

    logs = logged_in.get("/api/me/chats").json()
    assert logs["total"] == 1
    item = logs["items"][0]
    assert item["question"] == "배포 방법 알려줘"
    assert item["answer"] == body["answer"]
    assert item["status"] == "success" and item["created_at"].endswith("Z")
    assert item["username"] == "alice"


def test_context_uses_previous_turn(logged_in):
    logged_in.post("/api/chat", json={"message": "배포 방법"})
    res = logged_in.post("/api/chat", json={"message": "내가 방금 뭘 물어봤지?"})
    assert "배포 방법" in res.json()["answer"]


def test_context_is_limited_to_recent_n(tmp_path):
    from fastapi.testclient import TestClient

    from app.main import create_app
    from conftest import signup

    app = create_app(make_settings(tmp_path, context_turns=2))
    captured = {}

    async def fake_generate(history, question):
        captured["history"] = history
        from app.ai import AIResult
        return AIResult(f"answer to {question}", "mock", 1)

    app.state.ai.generate = fake_generate
    with TestClient(app) as c:
        signup(c)
        for i in range(4):
            c.post("/api/chat", json={"message": f"q{i}"})
    assert [q for q, _ in captured["history"]] == ["q1", "q2"]


def test_build_messages_alternates_roles():
    msgs = build_messages([("q1", "a1"), ("q2", "a2")], "q3")
    assert [m["role"] for m in msgs] == ["user", "assistant", "user", "assistant", "user"]
    assert msgs[-1]["content"] == "q3"


def test_empty_and_too_long_questions_are_rejected(logged_in, app):
    res = logged_in.post("/api/chat", json={"message": "   "})
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "VALIDATION_ERROR"

    too_long = "가" * (app.state.settings.max_question_chars + 1)
    res = logged_in.post("/api/chat", json={"message": too_long})
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "QUESTION_TOO_LONG"
    assert logged_in.get("/api/me/chats").json()["total"] == 0


def test_ai_timeout_returns_error_and_is_logged(logged_in, app, caplog):
    caplog.set_level(logging.INFO, logger="chatbot")
    res = logged_in.post("/api/chat", json={"message": "!timeout 긴 글 요약해줘"})
    assert res.status_code == 504
    body = res.json()
    assert body["error"]["code"] == "AI_TIMEOUT"
    assert "잠시 후 다시 시도" in body["error"]["message"]

    # 서버는 계속 동작하고, 실패 기록도 남는다
    assert logged_in.get("/health").json()["status"] == "ok"
    log = logged_in.get("/api/me/chats").json()["items"][0]
    assert log["status"] == "error" and log["error_code"] == "AI_TIMEOUT" and log["answer"] is None
    assert "ai_call_failure" in caplog.text and "error_code=AI_TIMEOUT" in caplog.text


def test_failed_turns_are_not_used_as_context(logged_in):
    logged_in.post("/api/chat", json={"message": "첫 질문"})
    logged_in.post("/api/chat", json={"message": "!error 실패할 질문"})
    res = logged_in.post("/api/chat", json={"message": "직전 질문?"})
    assert "첫 질문" in res.json()["answer"]


def test_required_log_events(logged_in, caplog):
    caplog.set_level(logging.INFO, logger="chatbot")
    logged_in.post("/api/chat", json={"message": "로그 확인"})
    for event in ("request_received", "ai_call_start", "ai_call_success", "db_save_success"):
        assert event in caplog.text, event


def test_db_save_failure_still_returns_answer(logged_in, app, caplog):
    import sqlite3

    def broken_save(**_):
        raise sqlite3.OperationalError("database is locked")

    app.state.db.save_chat = broken_save
    caplog.set_level(logging.INFO, logger="chatbot")
    res = logged_in.post("/api/chat", json={"message": "저장 실패 테스트"})
    assert res.status_code == 200
    assert res.json()["saved"] is False and "warning" in res.json()
    assert "db_save_failure" in caplog.text


def test_unexpected_ai_exception_does_not_crash(logged_in, app):
    async def boom(history, question):
        raise RuntimeError("unexpected")

    app.state.ai.generate = boom
    res = logged_in.post("/api/chat", json={"message": "hi"})
    assert res.status_code == 500 and res.json()["error"]["code"] == "AI_INTERNAL"
    assert logged_in.get("/health").status_code == 200


async def test_anthropic_timeout_maps_to_ai_timeout(tmp_path, monkeypatch):
    client = AIClient(make_settings(tmp_path, ai_provider="anthropic", anthropic_api_key="sk-test"))
    sdk = client._anthropic()

    async def raise_timeout(**_):
        raise anthropic.APITimeoutError(request=httpx2.Request("POST", "https://api.anthropic.com/v1/messages"))

    monkeypatch.setattr(sdk.beta.messages, "create", raise_timeout)
    try:
        await client.generate([], "hello")
    except AIError as e:
        assert e.code == "AI_TIMEOUT" and e.status_code == 504
    else:
        raise AssertionError("AIError not raised")


async def test_missing_api_key_is_reported(tmp_path):
    client = AIClient(make_settings(tmp_path, ai_provider="anthropic", anthropic_api_key=""))
    try:
        await client.generate([], "hello")
    except AIError as e:
        assert e.code == "AI_NOT_CONFIGURED"
    else:
        raise AssertionError("AIError not raised")
