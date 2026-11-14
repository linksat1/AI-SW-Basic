"""비밀번호 해시와 JWT 발급/검증."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import time
import uuid

import jwt

_ALGORITHM = "pbkdf2_sha256"
_ITERATIONS = 240_000
JWT_ALGORITHM = "HS256"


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


def create_access_token(user_id: int, secret: str, expire_minutes: int) -> tuple[str, int]:
    """sub(사용자 id), jti(토큰 고유 id, 로그아웃 시 폐기용), iat, exp 를 담은 토큰과 만료 시각을 돌려준다."""
    now = int(time.time())
    exp = now + expire_minutes * 60
    payload = {"sub": str(user_id), "jti": uuid.uuid4().hex, "iat": now, "exp": exp}
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM), exp


def decode_access_token(token: str, secret: str) -> dict:
    """서명과 만료를 검사한다. 실패하면 jwt.PyJWTError 계열 예외를 올린다."""
    return jwt.decode(token, secret, algorithms=[JWT_ALGORITHM], options={"require": ["sub", "jti", "exp"]})
