"""인증 의존성: Authorization: Bearer <JWT> 를 검사해 현재 사용자를 돌려준다."""
from __future__ import annotations

from dataclasses import dataclass

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .errors import AppError
from .security import decode_access_token

_bearer = HTTPBearer(auto_error=False)


@dataclass
class CurrentUser:
    id: int
    email: str
    nickname: str
    created_at: str
    jti: str
    exp: int


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> CurrentUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppError(401, "NOT_AUTHENTICATED", "로그인이 필요합니다.")
    try:
        payload = decode_access_token(credentials.credentials, request.app.state.jwt_secret)
    except jwt.ExpiredSignatureError:
        raise AppError(401, "TOKEN_EXPIRED", "로그인이 만료되었습니다. 다시 로그인해 주세요.")
    except jwt.PyJWTError:
        raise AppError(401, "INVALID_TOKEN", "인증 정보가 올바르지 않습니다. 다시 로그인해 주세요.")

    db = request.app.state.db
    if db.is_token_revoked(payload["jti"]):
        raise AppError(401, "TOKEN_REVOKED", "로그아웃된 토큰입니다. 다시 로그인해 주세요.")
    user = db.get_user(int(payload["sub"]))
    if user is None:
        raise AppError(401, "INVALID_TOKEN", "인증 정보가 올바르지 않습니다. 다시 로그인해 주세요.")
    return CurrentUser(id=user["id"], email=user["email"], nickname=user["nickname"],
                       created_at=user["created_at"], jti=payload["jti"], exp=int(payload["exp"]))
