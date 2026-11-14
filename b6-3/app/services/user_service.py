from sqlalchemy.orm import Session

from app.exceptions import InvalidStateError, NotFoundError
from app.models import RentalStatus, User
from app.repositories import rental_repository, user_repository


def get_profile(db: Session, user_id: int) -> User:
    user = user_repository.get_with_relations(db, user_id)
    if user is None:
        raise NotFoundError(f"{user_id}번 회원이 없습니다.")
    return user


def list_members(db: Session) -> list[User]:
    return user_repository.list_all(db)


def delete_user(db: Session, user: User) -> None:
    """회원 탈퇴.

    부모(User) 삭제 시 자식 처리 정책:
    - 내가 등록한 물품(User.items): cascade="all, delete-orphan" → 자동 삭제
      (그 물품의 대여기록도 Item.rentals cascade로 함께 삭제)
    - 내가 빌린 기록(User.rentals): cascade 없음 → 여기서 수동 처리
      · 진행 중(요청/대여중)이면 상대 회원의 물품 상태가 꼬이므로 탈퇴를 막는다.
      · 내 물품에 진행 중인 대여가 있어도 마찬가지로 막는다.
      · 끝난 기록은 상대방 이력에서도 사라져도 되는 정보라 함께 삭제한다.
    """
    user = get_profile(db, user.id)
    if rental_repository.has_active_as_borrower(db, user.id):
        raise InvalidStateError("빌리고 있거나 요청 중인 물품이 있어 탈퇴할 수 없습니다.")
    for item in user.items:
        if any(r.status == RentalStatus.APPROVED or r.status == RentalStatus.REQUESTED for r in item.rentals):
            raise InvalidStateError("내 물품에 진행 중인 대여가 있어 탈퇴할 수 없습니다.")

    for rental in list(user.rentals):
        db.delete(rental)
    user_repository.delete(db, user)
    db.commit()
