"""비밀번호 해시와 로그인 상태 확인."""
from __future__ import annotations

import hashlib
import hmac
import secrets

from fastapi import Request

from .errors import AppError

_ALGORITHM = "pbkdf2_sha256"
_ITERATIONS = 240_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), _ITERATIONS)
    return f"{_ALGORITHM}${_ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt, expected = stored.split("$")
    except ValueError:
        return False
    if algorithm != _ALGORITHM:
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(iterations))
    return hmac.compare_digest(digest.hex(), expected)


def current_user(request: Request):
    """세션의 user_id 로 사용자를 찾는다. 없으면 None."""
    user_id = request.session.get("user_id")
    if user_id is None:
        return None
    user = request.app.state.db.get_user(int(user_id))
    if user is None:
        request.session.clear()
    return user


def require_user(request: Request):
    """API 용 의존성: 로그인하지 않았으면 401."""
    user = current_user(request)
    if user is None:
        raise AppError(401, "NOT_AUTHENTICATED", "로그인이 필요합니다.")
    return user


def require_admin(request: Request):
    user = require_user(request)
    if not user["is_admin"]:
        raise AppError(403, "FORBIDDEN", "관리자만 접근할 수 있습니다.")
    return user
