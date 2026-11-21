"""인증 API: 회원가입, 로그인(JWT 발급), 로그아웃(토큰 폐기), 내 정보."""
from __future__ import annotations

import logging
import sqlite3
import time

from fastapi import APIRouter, Depends, Request, Response, status

from ..deps import CurrentUser, get_current_user
from ..errors import AppError
from ..logging_conf import log_event
from ..schemas import LoginRequest, SignupRequest, TokenOut, UserOut
from ..security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api", tags=["auth"])


def _user_out(row) -> UserOut:
    return UserOut(id=row["id"], email=row["email"], nickname=row["nickname"], created_at=row["created_at"])


@router.post("/auth/signup", status_code=status.HTTP_201_CREATED, response_model=UserOut)
def signup(body: SignupRequest, request: Request, response: Response):
    db = request.app.state.db
    try:
        user = db.create_user(body.email, hash_password(body.password), body.nickname)
    except sqlite3.IntegrityError:
        log_event("signup_failed", logging.WARNING, email=body.email, reason="duplicate")
        raise AppError(409, "EMAIL_TAKEN", "이미 가입된 이메일입니다.")
    log_event("signup_success", user_id=user["id"])
    response.headers["Location"] = "/api/users/me"
    return _user_out(user)


@router.post("/auth/login", response_model=TokenOut)
def login(body: LoginRequest, request: Request):
    db = request.app.state.db
    user = db.get_user_by_email(body.email)
    if user is None or not verify_password(body.password, user["password_hash"]):
        log_event("login_failed", logging.WARNING, email=body.email or "-")
        raise AppError(401, "INVALID_CREDENTIALS", "이메일 또는 비밀번호가 올바르지 않습니다.")
    settings = request.app.state.settings
    token, exp = create_access_token(user["id"], request.app.state.jwt_secret, settings.jwt_expire_minutes)
    log_event("login_success", user_id=user["id"])
    return TokenOut(access_token=token, expires_in=exp - int(time.time()), user=_user_out(user))


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, user: CurrentUser = Depends(get_current_user)):
    """JWT 는 서버가 따로 보관하지 않으므로, 토큰 id(jti)를 폐기 목록에 넣어 남은 유효 시간 동안 쓰지 못하게 한다."""
    request.app.state.db.revoke_token(user.jti, user.exp, int(time.time()))
    log_event("logout", user_id=user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/users/me", response_model=UserOut)
def me(user: CurrentUser = Depends(get_current_user)):
    return UserOut(id=user.id, email=user.email, nickname=user.nickname, created_at=user.created_at)
