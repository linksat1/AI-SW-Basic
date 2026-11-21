"""앱 조립: 미들웨어, 라우터, 전역 예외 처리기.

실행: uvicorn app.main:app --reload
"""

from contextlib import asynccontextmanager
from urllib.parse import quote

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

from app import config
from app.auth.session import session_user_id
from app.database import Base, make_session_factory
from app.exceptions import AppError, LoginRequiredError
from app.models import User
from app.routers import items, members, public, rentals
from app.seed import seed_demo
from app.templating import render


def create_app(database_url: str | None = None, *, seed: bool | None = None, secret_key: str | None = None) -> FastAPI:
    session_factory = make_session_factory(database_url or config.DATABASE_URL)
    do_seed = config.SEED_DEMO if seed is None else seed

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        Base.metadata.create_all(session_factory.kw["bind"])
        if do_seed:
            with session_factory() as db:
                seed_demo(db)
        yield

    app = FastAPI(title="이웃 물품 대여소", lifespan=lifespan)
    app.state.session_factory = session_factory

    # 방식 A(세션): 서명된 쿠키에 세션 dict를 저장. SameSite=Lax로 타 사이트의 POST 요청에 쿠키가 실리지 않는다.
    app.add_middleware(
        SessionMiddleware,
        secret_key=secret_key or config.SECRET_KEY,
        session_cookie="rental_session",
        max_age=60 * 60 * 8,
        same_site="lax",
        https_only=config.SESSION_HTTPS_ONLY,
    )

    app.mount("/static", StaticFiles(directory=str(config.BASE_DIR / "app" / "static")), name="static")

    app.include_router(public.router)   # 공개
    app.include_router(members.router)  # 보호 (/app, /app/members, /app/me)
    app.include_router(items.router)    # 보호 (/app/items)
    app.include_router(rentals.router)  # 보호 (/app/rentals)

    _register_exception_handlers(app)
    return app


def _user_for_error_page(request: Request) -> User | None:
    """오류 화면에서도 상단 메뉴가 로그인 상태를 유지하도록 사용자 조회."""
    user_id = session_user_id(request)
    if user_id is None:
        return None
    with request.app.state.session_factory() as db:
        return db.get(User, user_id)


def _register_exception_handlers(app: FastAPI) -> None:
    """보너스: 전역 예외 처리. 실패 상황을 한 곳에서 같은 error.html 화면으로 안내한다."""

    @app.exception_handler(LoginRequiredError)
    async def login_required(request: Request, exc: LoginRequiredError):
        # 비로그인 사용자의 보호 경로 접근 → 로그인 화면으로 이동 (로그인 후 원래 경로로 복귀)
        return RedirectResponse(f"/login?next={quote(exc.next_path, safe='')}", status_code=303)

    @app.exception_handler(AppError)
    async def app_error(request: Request, exc: AppError):
        return render(
            request,
            "error.html",
            {"status_code": exc.status_code, "title": exc.title, "message": exc.message},
            user=_user_for_error_page(request),
            status_code=exc.status_code,
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        titles = {404: "페이지를 찾을 수 없습니다", 405: "허용되지 않은 요청 방식입니다"}
        return render(
            request,
            "error.html",
            {
                "status_code": exc.status_code,
                "title": titles.get(exc.status_code, "요청을 처리할 수 없습니다"),
                "message": "주소를 다시 확인하거나 아래 버튼으로 이동해 주세요.",
            },
            user=_user_for_error_page(request),
            status_code=exc.status_code,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        return render(
            request,
            "error.html",
            {"status_code": 422, "title": "입력값을 확인해 주세요", "message": "필수 항목이 비었거나 형식이 올바르지 않습니다."},
            user=_user_for_error_page(request),
            status_code=422,
        )


app = create_app()
