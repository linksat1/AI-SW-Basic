"""환경 변수 기반 설정.

민감정보(API 키, 세션 비밀키)는 코드에 쓰지 않고 환경 변수 또는 .env 파일에서만 읽는다.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# .env 가 있으면 읽는다. 이미 설정된 환경 변수가 우선한다.
load_dotenv(BASE_DIR / ".env", override=False)


def _int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return int(raw)


def _float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return float(raw)


def _path(name: str, default: str) -> Path:
    """상대 경로는 실행 위치가 아니라 프로젝트 루트 기준으로 해석한다."""
    path = Path(os.getenv(name) or default)
    return path if path.is_absolute() else BASE_DIR / path


def _list(name: str) -> list[str]:
    raw = os.getenv(name, "")
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    # 세션 쿠키 서명용 비밀키. 운영에서는 반드시 긴 임의 문자열로 설정한다.
    secret_key: str = field(default_factory=lambda: os.getenv("SECRET_KEY", ""))
    database_path: Path = field(default_factory=lambda: _path("DATABASE_PATH", "data/app.db"))
    log_file: Path = field(default_factory=lambda: _path("LOG_FILE", "logs/app.log"))
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))

    # AI 설정
    ai_provider: str = field(default_factory=lambda: os.getenv("AI_PROVIDER", "anthropic").lower())
    anthropic_api_key: str = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", ""))
    ai_model: str = field(default_factory=lambda: os.getenv("AI_MODEL", "claude-opus-5-5"))
    ai_effort: str = field(default_factory=lambda: os.getenv("AI_EFFORT", "low"))
    ai_max_tokens: int = field(default_factory=lambda: _int("AI_MAX_TOKENS", 16000))
    ai_timeout_seconds: float = field(default_factory=lambda: _float("AI_TIMEOUT_SECONDS", 30.0))
    ai_max_retries: int = field(default_factory=lambda: _int("AI_MAX_RETRIES", 1))

    # 문맥 유지: 같은 사용자의 최근 N개 Q/A 를 함께 보낸다.
    context_turns: int = field(default_factory=lambda: _int("CONTEXT_TURNS", 5))
    max_question_chars: int = field(default_factory=lambda: _int("MAX_QUESTION_CHARS", 2000))

    # 이 목록의 아이디로 가입하면 관리자 권한을 받는다. 예: ADMIN_USERNAMES=admin,leader
    admin_usernames: list[str] = field(default_factory=lambda: _list("ADMIN_USERNAMES"))

    # HTTPS 로 배포할 때 true 로 두면 세션 쿠키에 Secure 속성이 붙는다.
    cookie_secure: bool = field(
        default_factory=lambda: os.getenv("COOKIE_SECURE", "false").lower() in ("1", "true", "yes")
    )


def get_settings() -> Settings:
    return Settings()
