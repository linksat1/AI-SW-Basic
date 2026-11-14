from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.auth import require_user
from app.auth.session import flash
from app.database import get_db
from app.exceptions import ValidationError
from app.models import User
from app.models.item import CATEGORIES
from app.services import item_service, rental_service
from app.templating import render

# 라우터 전체가 보호 경로: 이 라우터의 모든 요청은 require_user를 먼저 통과해야 한다.
router = APIRouter(prefix="/app/items", tags=["items"], dependencies=[Depends(require_user)])


@router.get("")
def list_items(
    request: Request,
    q: str | None = None,
    category: str | None = None,
    available: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    available_only = available == "1"
    items = item_service.search_items(db, q, category, available_only)
    return render(
        request,
        "items/list.html",
        {"items": items, "q": q or "", "category": category or "", "available": available_only, "categories": CATEGORIES},
        user=user,
    )


@router.get("/new")
def new_item_form(request: Request, user: User = Depends(require_user)):
    return render(request, "items/new.html", {"categories": CATEGORIES, "form": {}}, user=user)


@router.post("/new")
def create_item(
    request: Request,
    name: str = Form(...),
    category: str = Form(...),
    description: str = Form(""),
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    try:
        item = item_service.create_item(db, user, name, category, description)
    except ValidationError as e:
        form = {"name": name, "category": category, "description": description}
        return render(
            request, "items/new.html", {"categories": CATEGORIES, "error": e.message, "form": form},
            user=user, status_code=400,
        )
    flash(request, f"'{item.name}' 물품을 등록했습니다.", "success")
    return RedirectResponse(f"/app/items/{item.id}", status_code=303)


@router.get("/{item_id}")
def item_detail(request: Request, item_id: int, db: Session = Depends(get_db), user: User = Depends(require_user)):
    item = item_service.get_item(db, item_id)
    is_owner = item.owner_id == user.id
    my_active = next((r for r in item.rentals if r.borrower_id == user.id and r.status.is_active), None)
    return render(request, "items/detail.html", {"item": item, "is_owner": is_owner, "my_active": my_active}, user=user)


@router.post("/{item_id}/rent")
def request_rental(
    request: Request,
    item_id: int,
    message: str = Form(""),
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    rental = rental_service.request_rental(db, item_id, user, message)
    flash(request, f"대여를 요청했습니다. (상태: 없음 → {rental.status.label})", "success")
    return RedirectResponse(f"/app/rentals/{rental.id}", status_code=303)


@router.post("/{item_id}/delete")
def delete_item(request: Request, item_id: int, db: Session = Depends(get_db), user: User = Depends(require_user)):
    item_service.delete_item(db, item_id, user)
    flash(request, "물품을 삭제했습니다.", "info")
    return RedirectResponse("/app/items", status_code=303)
