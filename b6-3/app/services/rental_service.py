"""대여 상태 변경(핵심 비즈니스 로직).

    REQUESTED(대여요청) ──approve──▶ APPROVED(대여중) ──return──▶ RETURNED(반납완료)
         │
         ├──reject──▶ REJECTED(거절됨)     (소유자)
         └──cancel──▶ CANCELED(요청취소)   (대여자)

허용되는 전이와 "누가" 할 수 있는지를 TRANSITIONS 표 하나로 관리한다.
라우터는 change_status(action)만 호출하므로, 규칙을 바꿀 때 이 파일만 고치면 된다.
상태가 바뀔 때마다 RentalLog(변경 전 → 변경 후)를 남겨 화면에서 이력을 보여준다.
"""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.exceptions import InvalidStateError, NotFoundError, PermissionDeniedError, ValidationError
from app.models import Rental, RentalLog, RentalStatus, User
from app.repositories import rental_repository
from app.services.item_service import get_item

OWNER = "owner"
BORROWER = "borrower"


@dataclass(frozen=True)
class Transition:
    from_status: RentalStatus
    to_status: RentalStatus
    actor: str  # OWNER 또는 BORROWER
    label: str


TRANSITIONS: dict[str, Transition] = {
    "approve": Transition(RentalStatus.REQUESTED, RentalStatus.APPROVED, OWNER, "승인"),
    "reject": Transition(RentalStatus.REQUESTED, RentalStatus.REJECTED, OWNER, "거절"),
    "cancel": Transition(RentalStatus.REQUESTED, RentalStatus.CANCELED, BORROWER, "요청 취소"),
    "return": Transition(RentalStatus.APPROVED, RentalStatus.RETURNED, OWNER, "반납 확인"),
}


@dataclass(frozen=True)
class StatusChange:
    rental: Rental
    before: RentalStatus
    after: RentalStatus
    auto_rejected: int = 0


def get_rental(db: Session, rental_id: int, user: User) -> Rental:
    rental = rental_repository.get(db, rental_id)
    if rental is None:
        raise NotFoundError(f"{rental_id}번 대여기록이 없습니다.")
    # 거래 당사자(소유자/대여자)만 상세를 볼 수 있다.
    if user.id not in (rental.borrower_id, rental.item.owner_id):
        raise PermissionDeniedError("이 거래의 당사자만 볼 수 있습니다.")
    return rental


def available_actions(rental: Rental, user: User) -> list[tuple[str, str]]:
    """화면에 보여줄 버튼 목록: 현재 상태와 사용자 역할로 허용된 action만."""
    role = OWNER if user.id == rental.item.owner_id else BORROWER
    return [
        (action, t.label)
        for action, t in TRANSITIONS.items()
        if t.from_status == rental.status and t.actor == role
    ]


def request_rental(db: Session, item_id: int, borrower: User, message: str) -> Rental:
    item = get_item(db, item_id)
    if item.owner_id == borrower.id:
        raise ValidationError("내 물품은 대여 요청할 수 없습니다.")
    if not item.is_available:
        raise InvalidStateError("이미 다른 회원이 대여 중인 물품입니다.")
    if rental_repository.find_active(db, item.id, borrower.id):
        raise InvalidStateError("이 물품에 이미 진행 중인 요청이 있습니다.")

    rental = Rental(item=item, borrower=borrower, message=message.strip()[:200], status=RentalStatus.REQUESTED)
    rental_repository.add(db, rental)
    rental_repository.add_log(db, RentalLog(rental=rental, from_status=None, to_status=RentalStatus.REQUESTED, actor=borrower))
    db.commit()
    return rental


def change_status(db: Session, rental_id: int, action: str, user: User) -> StatusChange:
    transition = TRANSITIONS.get(action)
    if transition is None:
        raise NotFoundError(f"알 수 없는 작업입니다: {action}")

    rental = get_rental(db, rental_id, user)
    item = rental.item
    expected_actor_id = item.owner_id if transition.actor == OWNER else rental.borrower_id
    if user.id != expected_actor_id:
        who = "물품 소유자" if transition.actor == OWNER else "대여 요청자"
        raise PermissionDeniedError(f"'{transition.label}'은(는) {who}만 할 수 있습니다.")
    if rental.status != transition.from_status:
        raise InvalidStateError(
            f"현재 상태가 '{rental.status.label}'이므로 '{transition.label}'을(를) 할 수 없습니다."
        )

    before = rental.status
    auto_rejected = 0

    if action == "approve":
        if not item.is_available:
            raise InvalidStateError("이미 다른 회원에게 대여 중인 물품입니다.")
        item.is_available = False
        # 한 물품은 한 명에게만 빌려줄 수 있으므로, 같은 물품의 다른 대기 요청은 자동 거절한다.
        for other in item.rentals:
            if other.id != rental.id and other.status == RentalStatus.REQUESTED:
                _set_status(db, other, RentalStatus.REJECTED, user)
                auto_rejected += 1
    elif action == "return":
        item.is_available = True

    _set_status(db, rental, transition.to_status, user)
    db.commit()
    return StatusChange(rental=rental, before=before, after=rental.status, auto_rejected=auto_rejected)


def list_my_rentals(db: Session, user: User, role: str, status: str | None) -> list[Rental]:
    role = role if role in ("all", "borrowed", "lent") else "all"
    status_enum = RentalStatus.__members__.get(status or "")
    return rental_repository.list_for_user(db, user.id, role=role, status=status_enum)


def _set_status(db: Session, rental: Rental, to_status: RentalStatus, actor: User) -> None:
    rental_repository.add_log(db, RentalLog(rental=rental, from_status=rental.status, to_status=to_status, actor=actor))
    rental.status = to_status
