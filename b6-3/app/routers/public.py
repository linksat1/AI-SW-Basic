"""공개 경로. 로그인 없이 접근 가능하며, get_current_user로 로그인 여부만 확인해 UI를 바꾼다."""

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.auth import get_current_user, login_session, logout_session
from app.auth.session import flash
from app.database import get_db
from app.exceptions import ValidationError
from app.models import User
from app.services import auth_service
from app.templating import render

router = APIRouter(tags=["public"])


def safe_next(next_path: str | None) -> str:
    """오픈 리다이렉트 방지: 우리 서비스의 /app 경로로만 돌려보낸다."""
    if next_path and next_path.startswith("/app") and not next_path.startswith("//"):
        return next_path
    return "/app"


@router.get("/")
def home(request: Request, user: User | None = Depends(get_current_user)):
    return render(request, "index.html", user=user)


@router.get("/login")
def login_form(request: Request, next: str | None = None, user: User | None = Depends(get_current_user)):
    if user:
        return RedirectResponse(safe_next(next), status_code=303)
    return render(request, "login.html", {"next": next or ""}, user=None)


@router.post("/login")
def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    next: str = Form(""),
    db: Session = Depends(get_db),
):
    user = auth_service.authenticate(db, username, password)
    if user is None:
        # 실패: 같은 화면을 401로 다시 그리고 오류 문구를 보여준다.
        return render(
            request,
            "login.html",
            {"error": "아이디 또는 비밀번호가 올바르지 않습니다.", "username": username, "next": next},
            status_code=401,
        )
    login_session(request, user.id)
    flash(request, f"로그인 성공! {user.nickname}님 환영합니다.", "success")
    return RedirectResponse(safe_next(next), status_code=303)


@router.post("/logout")
def logout(request: Request):
    logout_session(request)
    flash(request, "로그아웃되었습니다.", "info")
    return RedirectResponse("/", status_code=303)


@router.get("/signup")
def signup_form(request: Request, user: User | None = Depends(get_current_user)):
    if user:
        return RedirectResponse("/app", status_code=303)
    return render(request, "signup.html")


@router.post("/signup")
def signup(
    request: Request,
    username: str = Form(...),
    nickname: str = Form(...),
    password: str = Form(...),
    password_confirm: str = Form(...),
    db: Session = Depends(get_db),
):
    try:
        user = auth_service.signup(db, username, nickname, password, password_confirm)
    except ValidationError as e:
        return render(
            request,
            "signup.html",
            {"error": e.message, "username": username, "nickname": nickname},
            status_code=400,
        )
    login_session(request, user.id)
    flash(request, f"가입을 환영합니다, {user.nickname}님!", "success")
    return RedirectResponse("/app", status_code=303)
