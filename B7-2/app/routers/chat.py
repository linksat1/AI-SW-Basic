"""대화 세션 API. 모든 조회에 user_id 조건을 걸어 본인 세션만 다룬다.

다른 사용자의 세션 id 로 접근하면 404 를 돌려준다. 403 을 쓰면 "그 id 의 세션이 존재한다"는 사실이 드러나므로,
존재 여부까지 숨기는 404 를 선택했다.
"""
from __future__ import annotations

import logging
import sqlite3
import time
import uuid

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import JSONResponse

from ..ai import AIError
from ..deps import CurrentUser, get_current_user
from ..errors import AppError
from ..logging_conf import log_event
from ..schemas import ExchangeOut, MessageCreate, MessageOut, SessionCreate, SessionOut, SessionUpdate

router = APIRouter(prefix="/api/chat/sessions", tags=["chat"])

DEFAULT_TITLE = "새 대화"


def _session_out(row, message_count: int | None = None) -> SessionOut:
    count = message_count if message_count is not None else (row["message_count"] if "message_count" in row.keys() else 0)
    return SessionOut(id=row["id"], title=row["title"], message_count=count,
                      created_at=row["created_at"], updated_at=row["updated_at"])


def _message_out(row) -> MessageOut:
    return MessageOut(**{k: row[k] for k in MessageOut.model_fields})


def _own_session(request: Request, session_id: int, user: CurrentUser):
    session = request.app.state.db.get_session(session_id, user.id)
    if session is None:
        log_event("session_not_found", logging.WARNING, user_id=user.id, session_id=session_id)
        raise AppError(404, "SESSION_NOT_FOUND", "대화 세션을 찾을 수 없습니다.")
    return session


@router.get("", response_model=list[SessionOut])
def list_sessions(request: Request, user: CurrentUser = Depends(get_current_user)):
    return [_session_out(r) for r in request.app.state.db.list_sessions(user.id)]


@router.post("", status_code=status.HTTP_201_CREATED, response_model=SessionOut)
def create_session(body: SessionCreate, request: Request, response: Response,
                   user: CurrentUser = Depends(get_current_user)):
    row = request.app.state.db.create_session(user.id, body.title or DEFAULT_TITLE)
    log_event("session_created", user_id=user.id, session_id=row["id"])
    response.headers["Location"] = f"/api/chat/sessions/{row['id']}"
    return _session_out(row, 0)


@router.get("/{session_id}", response_model=SessionOut)
def get_session(session_id: int, request: Request, user: CurrentUser = Depends(get_current_user)):
    row = _own_session(request, session_id, user)
    return _session_out(row, len(request.app.state.db.list_messages(session_id)))


@router.patch("/{session_id}", response_model=SessionOut)
def rename_session(session_id: int, body: SessionUpdate, request: Request,
                   user: CurrentUser = Depends(get_current_user)):
    _own_session(request, session_id, user)
    db = request.app.state.db
    return _session_out(db.update_session_title(session_id, body.title), len(db.list_messages(session_id)))


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(session_id: int, request: Request, user: CurrentUser = Depends(get_current_user)):
    _own_session(request, session_id, user)
    request.app.state.db.delete_session(session_id)
    log_event("session_deleted", user_id=user.id, session_id=session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{session_id}/messages", response_model=list[MessageOut])
def list_messages(session_id: int, request: Request, user: CurrentUser = Depends(get_current_user)):
    _own_session(request, session_id, user)
    return [_message_out(r) for r in request.app.state.db.list_messages(session_id)]


@router.post("/{session_id}/messages", status_code=status.HTTP_201_CREATED, response_model=ExchangeOut)
async def send_message(session_id: int, body: MessageCreate, request: Request,
                       user: CurrentUser = Depends(get_current_user)):
    """메시지 전송 → 같은 세션의 최근 Q/A 로 문맥 구성 → AI 호출 → 질문과 응답을 함께 저장."""
    settings = request.app.state.settings
    db = request.app.state.db
    ai = request.app.state.ai
    session = _own_session(request, session_id, user)
    request_id = uuid.uuid4().hex[:12]
    question = body.content

    log_event("request_received", user_id=user.id, session_id=session_id, request_id=request_id,
              question_chars=len(question))
    if len(question) > settings.max_message_chars:
        raise AppError(422, "MESSAGE_TOO_LONG",
                       f"메시지는 {settings.max_message_chars}자 이하로 입력해 주세요. (현재 {len(question)}자)")

    history = db.recent_turns(session_id, settings.context_turns)
    new_title = None
    if session["title"] == DEFAULT_TITLE and not history:
        new_title = question[:30] + ("…" if len(question) > 30 else "")

    log_event("ai_call_start", user_id=user.id, request_id=request_id, model=ai.model, context_turns=len(history))
    started = time.perf_counter()
    error: AIError | None = None
    try:
        result = await ai.generate(history, question)
    except AIError as e:
        error = e
    except Exception as e:  # 예상하지 못한 오류도 서버가 죽지 않게 막는다
        logging.getLogger("chatbot").exception("ai_call_failure request_id=%s error_code=AI_INTERNAL", request_id)
        error = AIError("AI_INTERNAL", 500, "응답을 만드는 중 오류가 발생했어요. 잠시 후 다시 시도해 주세요.", str(e))

    if error is not None:
        latency_ms = int((time.perf_counter() - started) * 1000)
        log_event("ai_call_failure", logging.WARNING, user_id=user.id, request_id=request_id,
                  error_code=error.code, latency_ms=latency_ms, detail=error.detail)
        try:
            db.save_exchange(session_id, question, None, error_code=error.code, new_title=new_title)
            log_event("db_save_success", user_id=user.id, session_id=session_id, request_id=request_id, status="error")
        except sqlite3.Error as e:
            log_event("db_save_failure", logging.ERROR, user_id=user.id, request_id=request_id, detail=str(e))
        return JSONResponse(status_code=error.status_code, content={
            "error": {"code": error.code, "message": error.user_message}, "request_id": request_id})

    log_event("ai_call_success", user_id=user.id, request_id=request_id, model=result.model,
              latency_ms=result.latency_ms, answer_chars=len(result.answer))
    try:
        user_msg, bot_msg = db.save_exchange(session_id, question, result.answer, model=result.model,
                                             latency_ms=result.latency_ms, new_title=new_title)
    except sqlite3.Error as e:
        log_event("db_save_failure", logging.ERROR, user_id=user.id, request_id=request_id, detail=str(e))
        raise AppError(500, "DB_SAVE_FAILED", "응답은 생성됐지만 저장에 실패했어요. 다시 시도해 주세요.")
    log_event("db_save_success", user_id=user.id, session_id=session_id, request_id=request_id,
              message_id=bot_msg["id"])

    session = db.get_session(session_id, user.id)
    return ExchangeOut(user_message=_message_out(user_msg), assistant_message=_message_out(bot_msg),
                       session=_session_out(session, len(db.list_messages(session_id))))
