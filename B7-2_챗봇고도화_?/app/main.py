"""FastAPI 앱 생성: 라우터, 공통 오류 형식, 접근 로그, 프론트엔드(정적 파일) 제공."""
from __future__ import annotations

import logging
import secrets
import time

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from .ai import AIClient
from .config import BASE_DIR, Settings, get_settings
from .db import Database
from .errors import AppError
from .logging_conf import log_event, setup_logging
from .routers import auth, chat, posts

STATIC_DIR = BASE_DIR / "app" / "static"


def _error_response(status_code: int, code: str, message: str) -> JSONResponse:
    headers = {"WWW-Authenticate": "Bearer"} if status_code == 401 else None
    return JSONResponse(status_code=status_code, content={"error": {"code": code, "message": message}},
                        headers=headers)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    logger = setup_logging(settings.log_file, settings.log_level)

    app = FastAPI(title="AI 챗봇 서비스 API", version="2.0.0",
                  description="JWT 인증, 사용자별 대화 세션, 게시판 CRUD 를 제공하는 RESTful API")
    app.state.settings = settings
    app.state.jwt_secret = settings.jwt_secret or secrets.token_urlsafe(32)
    if not settings.jwt_secret:
        logger.warning("config_warning JWT_SECRET is not set; using a random key (tokens reset on restart)")
    app.state.db = Database(settings.database_path)
    app.state.db.init()
    app.state.ai = AIClient(settings)

    if settings.cors_origins:
        app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
                           allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                           allow_headers=["Authorization", "Content-Type"])

    @app.middleware("http")
    async def access_log(request: Request, call_next):
        started = time.perf_counter()
        response = await call_next(request)
        if request.url.path.startswith("/api") or request.url.path == "/health":
            log_event("http_request", method=request.method, path=request.url.path, status=response.status_code,
                      duration_ms=int((time.perf_counter() - started) * 1000))
        return response

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError):
        return _error_response(exc.status_code, exc.code, exc.message)

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(request: Request, exc: StarletteHTTPException):
        codes = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}
        return _error_response(exc.status_code, codes.get(exc.status_code, "HTTP_ERROR"), str(exc.detail))

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError):
        errors = exc.errors()
        first = errors[0] if errors else {}
        field = ".".join(str(p) for p in first.get("loc", [])[1:]) or None
        message = str(first.get("msg", "입력값이 올바르지 않습니다.")).removeprefix("Value error, ")
        log_event("validation_failed", logging.WARNING, path=request.url.path, field=field or "-", reason=message)
        body = {"error": {"code": "VALIDATION_ERROR", "message": message, "field": field}}
        return JSONResponse(status_code=422, content=body)

    @app.exception_handler(Exception)
    async def unhandled_handler(request: Request, exc: Exception):
        logger.exception("unhandled_error path=%s", request.url.path)
        return _error_response(500, "INTERNAL_ERROR", "서버 오류가 발생했어요.")

    @app.get("/health", tags=["system"])
    def health():
        try:
            with app.state.db.connect() as conn:
                conn.execute("SELECT 1")
            db_status = "ok"
        except Exception:
            db_status = "error"
        return {"status": "ok" if db_status == "ok" else "degraded", "db": db_status,
                "ai_provider": settings.ai_provider, "ai_model": app.state.ai.model}

    app.include_router(auth.router)
    app.include_router(chat.router)
    app.include_router(posts.router)

    # 프론트엔드: 한 페이지(index.html)가 해시 라우팅(#/chat, #/posts ...)으로 화면을 바꾼다.
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC_DIR / "index.html")

    log_event("app_started", ai_provider=settings.ai_provider, ai_model=app.state.ai.model,
              timeout_s=settings.ai_timeout_seconds, db=settings.database_path)
    return app


app = create_app()
