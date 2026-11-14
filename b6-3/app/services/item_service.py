from sqlalchemy.orm import Session

from app.exceptions import InvalidStateError, NotFoundError, PermissionDeniedError, ValidationError
from app.models import Item, User
from app.models.item import CATEGORIES
from app.repositories import item_repository, rental_repository


def get_item(db: Session, item_id: int) -> Item:
    item = item_repository.get(db, item_id)
    if item is None:
        raise NotFoundError(f"{item_id}번 물품이 없습니다.")
    return item


def search_items(db: Session, q: str | None, category: str | None, available_only: bool) -> list[Item]:
    q = (q or "").strip() or None
    category = category if category in CATEGORIES else None
    return item_repository.search(db, q=q, category=category, available_only=available_only)


def create_item(db: Session, owner: User, name: str, category: str, description: str) -> Item:
    name = name.strip()
    if not 1 <= len(name) <= 60:
        raise ValidationError("물품 이름은 1~60자여야 합니다.")
    if category not in CATEGORIES:
        raise ValidationError("카테고리를 목록에서 선택해 주세요.")
    item = Item(name=name, category=category, description=description.strip()[:1000], owner=owner)
    item_repository.add(db, item)
    db.commit()
    return item


def delete_item(db: Session, item_id: int, user: User) -> None:
    item = get_item(db, item_id)
    if item.owner_id != user.id:
        raise PermissionDeniedError("내가 등록한 물품만 삭제할 수 있습니다.")
    # 진행 중인 대여가 있으면 상대 회원의 거래가 사라지므로 삭제를 막는다.
    # 끝난 대여기록(반납/거절/취소)은 Item.rentals의 cascade="all, delete-orphan"으로 함께 삭제된다.
    if rental_repository.has_active_for_item(db, item.id):
        raise InvalidStateError("대여 요청/대여 중인 건이 있어 삭제할 수 없습니다. 먼저 처리해 주세요.")
    item_repository.delete(db, item)
    db.commit()
