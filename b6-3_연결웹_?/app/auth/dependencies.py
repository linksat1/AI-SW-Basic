"""인증/인가 의존성 (FastAPI Depends).

  get_current_user  : "누구인가?"(인증) — 로그인 안 했으면 None. 공개 페이지에서 UI 분기용.
  require_user      : "들어올 수 있나?"(인가) — 로그인 안 했으면 LoginRequiredError.
                      routers/의 보호 라우터(/app/**)에 router 단위로 걸려 있어
                      핸들러 코드가 실행되기 전에 요청이 차단된다.

LoginRequiredError는 main.py의 전역 처리기가 받아 /login?next=... 로 303 리다이렉트한다.
"""

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.auth.session import logout_session, session_user_id
from app.database import get_db
from app.exceptions import LoginRequiredError
from app.models import User
from app.repositories import user_repository


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    user_id = session_user_id(request)
    if user_id is None:
        return None
    user = user_repository.get(db, user_id)
    if user is None:
        # 세션에는 있지만 DB에서 삭제된 회원(탈퇴 등) → 세션 정리
        logout_session(request)
    return user


def require_user(request: Request, user: User | None = Depends(get_current_user)) -> User:
    if user is None:
        next_path = request.url.path
        if request.url.query:
            next_path += "?" + request.url.query
        raise LoginRequiredError(next_path)
    return user
