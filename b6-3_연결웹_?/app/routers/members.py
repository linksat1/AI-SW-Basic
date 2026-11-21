from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.auth import logout_session, require_user
from app.auth.session import flash
from app.database import get_db
from app.models import RentalStatus, User
from app.services import rental_service, user_service
from app.templating import render

router = APIRouter(prefix="/app", tags=["members"], dependencies=[Depends(require_user)])


@router.get("")
def dashboard(request: Request, db: Session = Depends(get_db), user: User = Depends(require_user)):
    """로그인 후 첫 화면: 내 물품에 들어온 대기 요청과 내가 빌린 진행 중 건을 요약."""
    incoming = rental_service.list_my_rentals(db, user, "lent", RentalStatus.REQUESTED.value)
    borrowing = rental_service.list_my_rentals(db, user, "borrowed", RentalStatus.APPROVED.value)
    lent_out = rental_service.list_my_rentals(db, user, "lent", RentalStatus.APPROVED.value)
    return render(
        request,
        "dashboard.html",
        {"incoming": incoming, "borrowing": borrowing, "lent_out": lent_out},
        user=user,
    )


@router.get("/members")
def members(request: Request, db: Session = Depends(get_db), user: User = Depends(require_user)):
    return render(request, "users/list.html", {"members": user_service.list_members(db)}, user=user)


@router.get("/members/{user_id}")
def member_detail(request: Request, user_id: int, db: Session = Depends(get_db), user: User = Depends(require_user)):
    member = user_service.get_profile(db, user_id)
    return render(request, "users/detail.html", {"member": member, "is_me": member.id == user.id}, user=user)


@router.get("/me")
def my_page(user: User = Depends(require_user)):
    return RedirectResponse(f"/app/members/{user.id}", status_code=303)


@router.post("/me/delete")
def delete_me(request: Request, db: Session = Depends(get_db), user: User = Depends(require_user)):
    user_service.delete_user(db, user)
    logout_session(request)
    flash(request, "회원 탈퇴가 완료되었습니다.", "info")
    return RedirectResponse("/", status_code=303)
