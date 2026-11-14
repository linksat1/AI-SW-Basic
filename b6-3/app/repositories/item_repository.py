from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.models import Item, Rental


def get(db: Session, item_id: int) -> Item | None:
    stmt = (
        select(Item)
        .where(Item.id == item_id)
        .options(
            selectinload(Item.owner),
            selectinload(Item.rentals).selectinload(Rental.borrower),
        )
    )
    return db.scalar(stmt)


def search(
    db: Session,
    q: str | None = None,
    category: str | None = None,
    available_only: bool = False,
    owner_id: int | None = None,
) -> list[Item]:
    """조건이 주어진 것만 WHERE에 추가하는 동적 쿼리 (보너스: 검색/필터)."""
    stmt = select(Item).options(selectinload(Item.owner))
    if q:
        pattern = f"%{q}%"
        stmt = stmt.where(or_(Item.name.ilike(pattern), Item.description.ilike(pattern)))
    if category:
        stmt = stmt.where(Item.category == category)
    if available_only:
        stmt = stmt.where(Item.is_available.is_(True))
    if owner_id is not None:
        stmt = stmt.where(Item.owner_id == owner_id)
    return list(db.scalars(stmt.order_by(Item.id.desc())))


def add(db: Session, item: Item) -> Item:
    db.add(item)
    db.flush()
    return item


def delete(db: Session, item: Item) -> None:
    db.delete(item)
