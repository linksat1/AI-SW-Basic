from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import Item, Rental, User


def get(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)


def get_by_username(db: Session, username: str) -> User | None:
    return db.scalar(select(User).where(func.lower(User.username) == username.lower()))


def get_with_relations(db: Session, user_id: int) -> User | None:
    """회원 상세 화면용: 등록 물품 + 빌린 기록(+ 그 물품과 소유자)을 함께 로드."""
    stmt = (
        select(User)
        .where(User.id == user_id)
        .options(
            selectinload(User.items).selectinload(Item.rentals),
            selectinload(User.rentals).selectinload(Rental.item).selectinload(Item.owner),
        )
    )
    return db.scalar(stmt)


def list_all(db: Session) -> list[User]:
    stmt = select(User).options(selectinload(User.items)).order_by(User.id)
    return list(db.scalars(stmt))


def add(db: Session, user: User) -> User:
    db.add(user)
    db.flush()
    return user


def delete(db: Session, user: User) -> None:
    db.delete(user)
