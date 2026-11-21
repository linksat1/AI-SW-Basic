from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Item, Rental, RentalLog, RentalStatus

ACTIVE_STATUSES = (RentalStatus.REQUESTED, RentalStatus.APPROVED)


def get(db: Session, rental_id: int) -> Rental | None:
    stmt = (
        select(Rental)
        .where(Rental.id == rental_id)
        .options(
            selectinload(Rental.item).selectinload(Item.owner),
            selectinload(Rental.borrower),
            selectinload(Rental.logs).selectinload(RentalLog.actor),
        )
    )
    return db.scalar(stmt)


def find_active(db: Session, item_id: int, borrower_id: int) -> Rental | None:
    stmt = select(Rental).where(
        Rental.item_id == item_id,
        Rental.borrower_id == borrower_id,
        Rental.status.in_(ACTIVE_STATUSES),
    )
    return db.scalar(stmt)


def list_for_user(
    db: Session, user_id: int, role: str = "all", status: RentalStatus | None = None
) -> list[Rental]:
    """role: borrowed(내가 빌린) / lent(내 물품에 들어온) / all."""
    stmt = (
        select(Rental)
        .join(Rental.item)
        .options(selectinload(Rental.item).selectinload(Item.owner), selectinload(Rental.borrower))
    )
    if role == "borrowed":
        stmt = stmt.where(Rental.borrower_id == user_id)
    elif role == "lent":
        stmt = stmt.where(Item.owner_id == user_id)
    else:
        stmt = stmt.where((Rental.borrower_id == user_id) | (Item.owner_id == user_id))
    if status is not None:
        stmt = stmt.where(Rental.status == status)
    return list(db.scalars(stmt.order_by(Rental.id.desc())))


def has_active_for_item(db: Session, item_id: int) -> bool:
    stmt = select(Rental.id).where(Rental.item_id == item_id, Rental.status.in_(ACTIVE_STATUSES)).limit(1)
    return db.scalar(stmt) is not None


def has_active_as_borrower(db: Session, user_id: int) -> bool:
    stmt = select(Rental.id).where(Rental.borrower_id == user_id, Rental.status.in_(ACTIVE_STATUSES)).limit(1)
    return db.scalar(stmt) is not None


def add(db: Session, rental: Rental) -> Rental:
    db.add(rental)
    db.flush()
    return rental


def add_log(db: Session, log: RentalLog) -> None:
    db.add(log)
