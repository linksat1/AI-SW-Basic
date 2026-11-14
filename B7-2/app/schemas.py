"""요청/응답 모델과 입력 검증."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _strip_required(value: str, label: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError(f"{label}을(를) 입력해 주세요.")
    return value


# ---- auth ------------------------------------------------------------------
class SignupRequest(BaseModel):
    email: str = Field(max_length=254)
    password: str
    nickname: str = Field(max_length=20)

    @field_validator("password")
    @classmethod
    def valid_password(cls, v: str) -> str:
        if not 8 <= len(v) <= 64:
            raise ValueError("비밀번호는 8~64자여야 합니다.")
        return v

    @field_validator("email")
    @classmethod
    def valid_email(cls, v: str) -> str:
        v = v.strip().lower()
        if not EMAIL_RE.fullmatch(v):
            raise ValueError("이메일 형식이 올바르지 않습니다.")
        return v

    @field_validator("nickname")
    @classmethod
    def valid_nickname(cls, v: str) -> str:
        v = _strip_required(v, "닉네임")
        if len(v) < 2:
            raise ValueError("닉네임은 2~20자여야 합니다.")
        return v


class LoginRequest(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def normalize(cls, v: str) -> str:
        return v.strip().lower()


class UserOut(BaseModel):
    id: int
    email: str
    nickname: str
    created_at: str


class TokenOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserOut


# ---- chat ------------------------------------------------------------------
class SessionCreate(BaseModel):
    title: str | None = Field(default=None, max_length=100)

    @field_validator("title")
    @classmethod
    def strip_title(cls, v: str | None) -> str | None:
        if v is None:
            return None
        return v.strip() or None


class SessionUpdate(BaseModel):
    title: str = Field(max_length=100)

    @field_validator("title")
    @classmethod
    def required(cls, v: str) -> str:
        return _strip_required(v, "제목")


class SessionOut(BaseModel):
    id: int
    title: str
    message_count: int = 0
    created_at: str
    updated_at: str


class MessageCreate(BaseModel):
    content: str

    @field_validator("content")
    @classmethod
    def required(cls, v: str) -> str:
        return _strip_required(v, "메시지")


class MessageOut(BaseModel):
    id: int
    session_id: int
    role: Literal["user", "assistant"]
    content: str
    status: Literal["ok", "error"]
    error_code: str | None
    model: str | None
    latency_ms: int | None
    created_at: str


class ExchangeOut(BaseModel):
    user_message: MessageOut
    assistant_message: MessageOut
    session: SessionOut


# ---- posts -----------------------------------------------------------------
class PostWrite(BaseModel):
    title: str = Field(max_length=100)
    content: str = Field(max_length=10000)

    @field_validator("title")
    @classmethod
    def title_required(cls, v: str) -> str:
        return _strip_required(v, "제목")

    @field_validator("content")
    @classmethod
    def content_required(cls, v: str) -> str:
        return _strip_required(v, "내용")


class Author(BaseModel):
    id: int
    nickname: str


class PostOut(BaseModel):
    id: int
    title: str
    content: str
    author: Author
    created_at: str
    updated_at: str


class PostSummary(BaseModel):
    id: int
    title: str
    preview: str
    author: Author
    created_at: str
    updated_at: str


class PostPage(BaseModel):
    items: list[PostSummary]
    total: int
    page: int
    size: int


def post_out(row) -> PostOut:
    return PostOut(id=row["id"], title=row["title"], content=row["content"],
                   author=Author(id=row["author_id"], nickname=row["author_nickname"]),
                   created_at=row["created_at"], updated_at=row["updated_at"])


def post_summary(row) -> PostSummary:
    content = row["content"].replace("\n", " ")
    return PostSummary(id=row["id"], title=row["title"], preview=content[:80] + ("…" if len(content) > 80 else ""),
                       author=Author(id=row["author_id"], nickname=row["author_nickname"]),
                       created_at=row["created_at"], updated_at=row["updated_at"])
