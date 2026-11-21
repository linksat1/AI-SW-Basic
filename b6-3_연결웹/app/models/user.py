from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class User(Base):
    """회원. 물품의 소유자이자, 다른 회원 물품의 대여자가 된다."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    nickname: Mapped[str] = mapped_column(String(30))
    password_hash: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # [1:N 양방향] User(소유자) 1 ─ N Item
    # 회원이 탈퇴(삭제)하면 그 회원이 올린 물품도 서비스에 남을 이유가 없다.
    # → cascade="all, delete-orphan": 회원 삭제 시 물품도 함께 삭제한다.
    #   (물품 삭제는 다시 Item.rentals의 cascade로 대여기록까지 이어진다.)
    items: Mapped[list["Item"]] = relationship(
        back_populates="owner",
        cascade="all, delete-orphan",
        order_by="Item.id.desc()",
    )

    # [1:N 양방향] User(대여자) 1 ─ N Rental
    # 대여기록의 "주인"은 물품(Item) 쪽이므로 여기서는 cascade를 걸지 않는다.
    # 대여자 삭제 시 처리 정책은 services.user_service.delete_user()에서 수동으로 결정한다
    # (진행 중인 대여가 있으면 탈퇴 불가, 끝난 기록만 정리).
    rentals: Mapped[list["Rental"]] = relationship(
        back_populates="borrower",
        foreign_keys="Rental.borrower_id",
        order_by="Rental.id.desc()",
    )

    def __repr__(self) -> str:  # pragma: no cover - 디버깅용
        return f"<User {self.username}>"
