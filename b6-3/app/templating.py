"""Jinja2 SSR 렌더링 헬퍼.

모든 화면에 current_user(로그인 여부 → 상단 메뉴 분기)와 flash 메시지를 자동으로 넣는다.
"""

from fastapi import Request
from fastapi.templating import Jinja2Templates

from app.auth.session import pop_flashes
from app.config import BASE_DIR

templates = Jinja2Templates(directory=str(BASE_DIR / "app" / "templates"))

STATUS_BADGE = {
    "REQUESTED": "badge-wait",
    "APPROVED": "badge-active",
    "RETURNED": "badge-done",
    "REJECTED": "badge-off",
    "CANCELED": "badge-off",
}
templates.env.globals["STATUS_BADGE"] = STATUS_BADGE


def render(request: Request, name: str, context: dict | None = None, *, user=None, status_code: int = 200):
    ctx = {"current_user": user, "flashes": pop_flashes(request)}
    ctx.update(context or {})
    return templates.TemplateResponse(request, name, ctx, status_code=status_code)
