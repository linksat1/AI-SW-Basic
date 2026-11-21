"""요청/응답 모델과 입력 검증 규칙."""
from __future__ import annotations

import re

from pydantic import BaseModel, field_validator

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")
PASSWORD_MIN, PASSWORD_MAX = 8, 64
QUESTION_MAX = 2000  # 기본값. 실제 한도는 MAX_QUESTION_CHARS 설정으로 라우터에서 한 번 더 확인한다.


class ChatRequest(BaseModel):
    message: str

    @field_validator("message")
    @classmethod
    def not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("질문을 입력해 주세요.")
        return value


class ChatLog(BaseModel):
    id: int
    user_id: int
    username: str
    request_id: str
    question: str
    answer: str | None
    status: str
    error_code: str | None
    model: str | None
    latency_ms: int | None
    created_at: str


class ChatLogPage(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[ChatLog]


def validate_credentials(username: str, password: str) -> str | None:
    """회원가입 입력을 검사한다. 문제가 있으면 안내 문구를, 없으면 None 을 돌려준다."""
    if not USERNAME_RE.fullmatch(username):
        return "아이디는 영문, 숫자, 밑줄(_)로 3~20자여야 합니다."
    if not (PASSWORD_MIN <= len(password) <= PASSWORD_MAX):
        return f"비밀번호는 {PASSWORD_MIN}~{PASSWORD_MAX}자여야 합니다."
    return None
