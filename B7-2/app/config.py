"""환경 변수 기반 설정. 민감정보(JWT 비밀키, API 키)는 코드에 쓰지 않고 .env 에서만 읽는다."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=False)


def _int(name: str, default: int) -> int:
    raw = os.getenv(name)
    return default if raw is None or raw.strip() == "" else int(raw)


def _float(name: str, default: float) -> float:
    raw = os.getenv(name)
    return default if raw is None or raw.strip() == "" else float(raw)


def _path(name: str, default: str) -> Path:
    """상대 경로는 실행 위치가 아니라 프로젝트 루트 기준으로 해석한다."""
    path = Path(os.getenv(name) or default)
    return path if path.is_absolute() else BASE_DIR / path


@dataclass(frozen=True)
class Settings:
    # JWT 서명 키. 운영에서는 반드시 32자 이상의 임의 문자열로 설정한다.
    jwt_secret: str = field(default_factory=lambda: os.getenv("JWT_SECRET", ""))
    jwt_expire_minutes: int = field(default_factory=lambda: _int("JWT_EXPIRE_MINUTES", 60))

    database_path: Path = field(default_factory=lambda: _path("DATABASE_PATH", "data/app.db"))
    log_file: Path = field(default_factory=lambda: _path("LOG_FILE", "logs/app.log"))
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))

    # AI 설정 (B7-1 과 같은 이름)
    ai_provider: str = field(default_factory=lambda: os.getenv("AI_PROVIDER", "anthropic").lower())
    anthropic_api_key: str = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", ""))
    ai_model: str = field(default_factory=lambda: os.getenv("AI_MODEL", "claude-opus-5-5"))
    ai_effort: str = field(default_factory=lambda: os.getenv("AI_EFFORT", "low"))
    ai_max_tokens: int = field(default_factory=lambda: _int("AI_MAX_TOKENS", 16000))
    ai_timeout_seconds: float = field(default_factory=lambda: _float("AI_TIMEOUT_SECONDS", 30.0))
    ai_max_retries: int = field(default_factory=lambda: _int("AI_MAX_RETRIES", 1))

    # 문맥 유지: 같은 대화 세션의 최근 N개 Q/A 를 함께 보낸다.
    context_turns: int = field(default_factory=lambda: _int("CONTEXT_TURNS", 10))
    max_message_chars: int = field(default_factory=lambda: _int("MAX_MESSAGE_CHARS", 2000))

    # 프론트엔드를 다른 도메인에서 띄울 때만 설정 (쉼표 구분). 같은 서버에서 제공하면 비워 둔다.
    cors_origins: list[str] = field(
        default_factory=lambda: [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
    )


def get_settings() -> Settings:
    return Settings()
