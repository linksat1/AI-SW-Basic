"""HTML 화면과 폼 기반 회원가입/로그인/로그아웃."""
from __future__ import annotations

import logging
import sqlite3

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from ..auth import current_user, hash_password, verify_password
from ..logging_conf import log_event
from ..schemas import validate_credentials

router = APIRouter()


def _render(request: Request, name: str, status_code: int = 200, **context) -> HTMLResponse:
    templates = request.app.state.templates
    context.setdefault("user", current_user(request))
    return templates.TemplateResponse(request, name, context, status_code=status_code)


def _redirect(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)


@router.get("/")
def index(request: Request):
    return _redirect("/chat" if current_user(request) else "/login")


# ---- 회원가입 --------------------------------------------------------------
@router.get("/signup")
def signup_page(request: Request):
    if current_user(request):
        return _redirect("/chat")
    return _render(request, "signup.html")


@router.post("/signup")
def signup(
    request: Request,
    username: str = Form(""),
    password: str = Form(""),
    password_confirm: str = Form(""),
):
    username = username.strip()
    problem = validate_credentials(username, password)
    if problem is None and password != password_confirm:
        problem = "비밀번호 확인이 일치하지 않습니다."
    if problem:
        log_event("signup_failed", logging.WARNING, username=username or "-", reason=problem)
        return _render(request, "signup.html", 400, error=problem, username=username)

    db = request.app.state.db
    is_admin = username in request.app.state.settings.admin_usernames
    try:
        user_id = db.create_user(username, hash_password(password), is_admin)
    except sqlite3.IntegrityError:
        log_event("signup_failed", logging.WARNING, username=username, reason="duplicate")
        return _render(request, "signup.html", 409, error="이미 사용 중인 아이디입니다.", username=username)

    request.session.clear()
    request.session["user_id"] = user_id
    log_event("signup_success", user_id=user_id, username=username, is_admin=is_admin)
    return _redirect("/chat")


# ---- 로그인/로그아웃 -------------------------------------------------------
@router.get("/login")
def login_page(request: Request):
    if current_user(request):
        return _redirect("/chat")
    return _render(request, "login.html", notice=request.query_params.get("notice"))


@router.post("/login")
def login(request: Request, username: str = Form(""), password: str = Form("")):
    username = username.strip()
    user = request.app.state.db.get_user_by_username(username) if username else None
    if user is None or not verify_password(password, user["password_hash"]):
        log_event("login_failed", logging.WARNING, username=username or "-")
        return _render(request, "login.html", 401, error="아이디 또는 비밀번호가 올바르지 않습니다.", username=username)

    request.session.clear()
    request.session["user_id"] = user["id"]
    log_event("login_success", user_id=user["id"])
    return _redirect("/chat")


@router.post("/logout")
def logout(request: Request):
    user_id = request.session.get("user_id")
    request.session.clear()
    if user_id is not None:
        log_event("logout", user_id=user_id)
    return _redirect("/login?notice=logged_out")


# ---- 로그인 필요 화면 ------------------------------------------------------
@router.get("/chat")
def chat_page(request: Request):
    user = current_user(request)
    if user is None:
        return _redirect("/login?notice=login_required")
    settings = request.app.state.settings
    return _render(request, "chat.html", user=user, max_chars=settings.max_question_chars,
                   ai_model=request.app.state.ai.model)


@router.get("/admin")
def admin_page(request: Request):
    user = current_user(request)
    if user is None:
        return _redirect("/login?notice=login_required")
    if not user["is_admin"]:
        return _render(request, "forbidden.html", 403, user=user)

    db = request.app.state.db
    params = request.query_params
    user_id = int(params["user_id"]) if params.get("user_id", "").isdigit() else None
    status = params.get("status") if params.get("status") in ("success", "error") else None
    rows, total = db.list_chats(user_id=user_id, status=status, limit=100)
    return _render(request, "admin.html", user=user, users=db.user_stats(), logs=rows, total=total,
                   selected_user_id=user_id, selected_status=status)
