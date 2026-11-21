"""세션(방식 A) 읽기/쓰기.

SessionMiddleware가 request.session(dict)을 itsdangerous로 서명된 쿠키에 담아 준다.
세션에는 user_id만 저장하고, 닉네임 등 나머지 정보는 매 요청마다 DB에서 다시 읽는다.
(쿠키는 서명만 되어 있고 암호화되지 않으므로 비밀번호 같은 민감정보는 넣지 않는다.)
"""

from fastapi import Request

SESSION_USER_KEY = "user_id"


def login_session(request: Request, user_id: int) -> None:
    # 세션 고정 공격 방지: 로그인 시 기존 세션 내용을 비우고 새로 쓴다.
    request.session.clear()
    request.session[SESSION_USER_KEY] = user_id


def logout_session(request: Request) -> None:
    request.session.clear()


def session_user_id(request: Request) -> int | None:
    value = request.session.get(SESSION_USER_KEY)
    return value if isinstance(value, int) else None


def flash(request: Request, message: str, category: str = "info") -> None:
    """다음 화면에서 한 번만 보여줄 안내 메시지 (리다이렉트 후 결과 확인용)."""
    # 리스트를 제자리에서 append하면 세션이 "변경됨"을 감지하지 못하므로 새 리스트를 다시 할당한다.
    request.session["_flashes"] = [*request.session.get("_flashes", []), {"message": message, "category": category}]


def pop_flashes(request: Request) -> list[dict]:
    return request.session.pop("_flashes", [])
