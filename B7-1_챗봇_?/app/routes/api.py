"""JSON API: 챗봇 질문/응답, 내 대화 로그, 관리자 로그 조회."""
from __future__ import annotations

import logging
import sqlite3
import time
import uuid

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..ai import AIError
from ..auth import require_admin, require_user
from ..errors import AppError
from ..logging_conf import log_event
from ..schemas import ChatLog, ChatLogPage, ChatRequest

router = APIRouter(prefix="/api")


def _error(status: int, code: str, message: str, request_id: str | None = None) -> JSONResponse:
    body: dict = {"error": {"code": code, "message": message}}
    if request_id:
        body["request_id"] = request_id
    return JSONResponse(status_code=status, content=body)


def _save(db, **fields) -> int | None:
    """대화 로그 저장. 실패해도 예외를 올리지 않고 로그만 남긴다."""
    try:
        row = db.save_chat(**fields)
    except sqlite3.Error as e:
        log_event("db_save_failure", logging.ERROR, user_id=fields["user_id"], request_id=fields["request_id"],
                  status=fields["status"], error=type(e).__name__, detail=str(e))
        return None
    log_event("db_save_success", user_id=fields["user_id"], chat_id=row["id"], request_id=fields["request_id"],
              status=fields["status"])
    return int(row["id"])


@router.post("/chat")
async def chat(body: ChatRequest, request: Request, user=Depends(require_user)):
    settings = request.app.state.settings
    db = request.app.state.db
    ai = request.app.state.ai
    user_id = user["id"]
    request_id = uuid.uuid4().hex[:12]
    question = body.message

    log_event("request_received", user_id=user_id, path=request.url.path, request_id=request_id,
              question_chars=len(question))

    if len(question) > settings.max_question_chars:
        log_event("validation_failed", logging.WARNING, user_id=user_id, request_id=request_id,
                  reason="QUESTION_TOO_LONG", question_chars=len(question))
        return _error(422, "QUESTION_TOO_LONG",
                      f"질문은 {settings.max_question_chars}자 이하로 입력해 주세요. (현재 {len(question)}자)", request_id)

    # 문맥: 같은 사용자의 최근 성공 Q/A N개
    try:
        history = [(r["question"], r["answer"]) for r in db.recent_successful_turns(user_id, settings.context_turns)]
    except sqlite3.Error as e:
        log_event("db_read_failure", logging.ERROR, user_id=user_id, request_id=request_id, detail=str(e))
        history = []

    log_event("ai_call_start", user_id=user_id, request_id=request_id, model=ai.model, context_turns=len(history))
    started = time.perf_counter()
    try:
        result = await ai.generate(history, question)
    except AIError as e:
        latency_ms = int((time.perf_counter() - started) * 1000)
        log_event("ai_call_failure", logging.WARNING, user_id=user_id, request_id=request_id, error_code=e.code,
                  latency_ms=latency_ms, detail=e.detail)
        _save(db, user_id=user_id, request_id=request_id, question=question, answer=None, status="error",
              error_code=e.code, model=ai.model, latency_ms=latency_ms)
        return _error(e.status_code, e.code, e.user_message, request_id)
    except Exception as e:  # 예상하지 못한 오류도 서버가 죽지 않게 막는다
        latency_ms = int((time.perf_counter() - started) * 1000)
        logging.getLogger("chatbot").exception("ai_call_failure request_id=%s error_code=AI_INTERNAL", request_id)
        _save(db, user_id=user_id, request_id=request_id, question=question, answer=None, status="error",
              error_code="AI_INTERNAL", model=ai.model, latency_ms=latency_ms)
        return _error(500, "AI_INTERNAL", "응답을 만드는 중 오류가 발생했어요. 잠시 후 다시 시도해 주세요.", request_id)

    log_event("ai_call_success", user_id=user_id, request_id=request_id, model=result.model,
              latency_ms=result.latency_ms, answer_chars=len(result.answer), truncated=result.truncated)

    chat_id = _save(db, user_id=user_id, request_id=request_id, question=question, answer=result.answer,
                    status="success", model=result.model, latency_ms=result.latency_ms)
    return {
        "chat_id": chat_id,
        "saved": chat_id is not None,
        "request_id": request_id,
        "question": question,
        "answer": result.answer,
        "model": result.model,
        "latency_ms": result.latency_ms,
        **({} if chat_id is not None else {"warning": "응답은 생성됐지만 대화 기록 저장에 실패했어요."}),
    }


def _page(db, *, user_id, status, limit, offset) -> ChatLogPage:
    rows, total = db.list_chats(user_id=user_id, status=status, limit=limit, offset=offset)
    return ChatLogPage(total=total, limit=limit, offset=offset, items=[ChatLog(**dict(r)) for r in rows])


@router.get("/me/chats", response_model=ChatLogPage)
def my_chats(
    request: Request,
    user=Depends(require_user),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    status: str | None = Query(None, pattern="^(success|error)$"),
):
    """로그인한 사용자 본인의 대화 로그(최신순)."""
    return _page(request.app.state.db, user_id=user["id"], status=status, limit=limit, offset=offset)


@router.get("/admin/chats", response_model=ChatLogPage)
def admin_chats(
    request: Request,
    admin=Depends(require_admin),
    user_id: int | None = Query(None, ge=1),
    username: str | None = Query(None, max_length=20),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    status: str | None = Query(None, pattern="^(success|error)$"),
):
    """관리자용: 전체 또는 특정 사용자의 대화 로그(최신순)."""
    db = request.app.state.db
    if username and user_id is None:
        target = db.get_user_by_username(username)
        if target is None:
            raise AppError(404, "USER_NOT_FOUND", f"'{username}' 사용자를 찾을 수 없습니다.")
        user_id = target["id"]
    return _page(db, user_id=user_id, status=status, limit=limit, offset=offset)


@router.get("/admin/users")
def admin_users(request: Request, admin=Depends(require_admin)):
    """관리자용: 사용자별 대화 수, 오류 수, 마지막 대화 시각."""
    return {"items": [dict(r) for r in request.app.state.db.user_stats()]}
