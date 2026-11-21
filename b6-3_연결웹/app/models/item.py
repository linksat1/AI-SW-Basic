from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

CATEGORIES = ["도서", "전자기기", "캠핑", "공구", "보드게임", "기타"]


class Item(Base):
    """회원이 다른 회원에게 빌려줄 수 있도록 등록한 물품."""

    __tablename__ = "items"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
    category: Mapped[str] = mapped_column(String(20), index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    # 대여 승인 시 False, 반납 확인 시 True. 직접 수정하지 않고 RentalService만 바꾼다.
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # [N:1 양방향] Item N ─ 1 User(소유자)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    owner: Mapped["User"] = relationship(back_populates="items")

    # [1:N 양방향] Item 1 ─ N Rental
    # 대여기록은 "어떤 물품에 대한 기록"이라 물품 없이 단독으로 의미가 없다.
    # → cascade="all, delete-orphan": 물품이 삭제되면 그 물품의 대여기록도 삭제한다.
    # 단, 대여 진행 중(요청/대여중)인 물품은 ItemService.delete_item()에서 삭제 자체를 막는다.
    rentals: Mapped[list["Rental"]] = relationship(
        back_populates="item",
        cascade="all, delete-orphan",
        order_by="Rental.id.desc()",
    )
