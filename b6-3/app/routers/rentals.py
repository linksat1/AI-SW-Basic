from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.auth import require_user
from app.auth.session import flash
from app.database import get_db
from app.models import RentalStatus, User
from app.services import rental_service
from app.templating import render

router = APIRouter(prefix="/app/rentals", tags=["rentals"], dependencies=[Depends(require_user)])


@router.get("")
def list_rentals(
    request: Request,
    role: str = "all",
    status: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    rentals = rental_service.list_my_rentals(db, user, role, status)
    return render(
        request,
        "rentals/list.html",
        {"rentals": rentals, "role": role, "status": status or "", "statuses": list(RentalStatus)},
        user=user,
    )


@router.get("/{rental_id}")
def rental_detail(request: Request, rental_id: int, db: Session = Depends(get_db), user: User = Depends(require_user)):
    rental = rental_service.get_rental(db, rental_id, user)
    actions = rental_service.available_actions(rental, user)
    return render(request, "rentals/detail.html", {"rental": rental, "actions": actions}, user=user)


@router.post("/{rental_id}/{action}")
def change_status(
    request: Request, rental_id: int, action: str, db: Session = Depends(get_db), user: User = Depends(require_user)
):
    change = rental_service.change_status(db, rental_id, action, user)
    msg = f"상태가 변경되었습니다: {change.before.label} → {change.after.label}"
    if change.auto_rejected:
        msg += f" (같은 물품의 다른 대기 요청 {change.auto_rejected}건은 자동 거절)"
    flash(request, msg, "success")
    return RedirectResponse(f"/app/rentals/{rental_id}", status_code=303)
