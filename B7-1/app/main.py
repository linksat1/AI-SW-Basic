"""FastAPI 앱 생성: 미들웨어, 오류 처리, 라우터 연결."""
from __future__ import annotations

import logging
import secrets
import time

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from .ai import AIClient
from .config import BASE_DIR, Settings, get_settings
from .db import Database
from .errors import AppError
from .logging_conf import log_event, setup_logging
from .routes import api, pages

APP_DIR = BASE_DIR / "app"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    logger = setup_logging(settings.log_file, settings.log_level)

    secret_key = settings.secret_key
    if not secret_key:
        secret_key = secrets.token_urlsafe(32)
        logger.warning("config_warning SECRET_KEY is not set; using a random key (sessions reset on restart)")

    app = FastAPI(title="AI 챗봇 서비스", version="1.0.0")
    app.state.settings = settings
    app.state.db = Database(settings.database_path)
    app.state.db.init()
    app.state.ai = AIClient(settings)
    app.state.templates = Jinja2Templates(directory=str(APP_DIR / "templates"))

    app.add_middleware(
        SessionMiddleware,
        secret_key=secret_key,
        session_cookie="chatbot_session",
        max_age=7 * 24 * 3600,
        same_site="lax",
        https_only=settings.cookie_secure,
    )

    @app.middleware("http")
    async def access_log(request: Request, call_next):
        started = time.perf_counter()
        response = await call_next(request)
        if not request.url.path.startswith("/static"):
            log_event("http_request", method=request.method, path=request.url.path, status=response.status_code,
                      duration_ms=int((time.perf_counter() - started) * 1000))
        return response

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content={"error": {"code": exc.code, "message": exc.message}})

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError):
        first = exc.errors()[0] if exc.errors() else {}
        message = str(first.get("msg", "입력값이 올바르지 않습니다.")).removeprefix("Value error, ")
        log_event("validation_failed", logging.WARNING, path=request.url.path, reason=message)
        return JSONResponse(status_code=422, content={"error": {"code": "VALIDATION_ERROR", "message": message}})

    @app.exception_handler(Exception)
    async def unhandled_handler(request: Request, exc: Exception):
        logger.exception("unhandled_error path=%s", request.url.path)
        return JSONResponse(status_code=500, content={"error": {"code": "INTERNAL_ERROR",
                                                                "message": "서버 오류가 발생했어요."}})

    @app.get("/health")
    def health(request: Request):
        try:
            with request.app.state.db.connect() as conn:
                conn.execute("SELECT 1")
            db_status = "ok"
        except Exception:
            db_status = "error"
        return {"status": "ok" if db_status == "ok" else "degraded", "db": db_status,
                "ai_provider": settings.ai_provider, "ai_model": request.app.state.ai.model}

    app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")
    app.include_router(pages.router)
    app.include_router(api.router)

    log_event("app_started", ai_provider=settings.ai_provider, ai_model=app.state.ai.model,
              timeout_s=settings.ai_timeout_seconds, context_turns=settings.context_turns,
              db=settings.database_path)
    return app


app = create_app()
