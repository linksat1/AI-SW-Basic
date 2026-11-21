import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class RentalStatus(str, enum.Enum):
    """대여 요청의 상태. 허용되는 전이는 services.rental_service.TRANSITIONS에 정의."""

    REQUESTED = "REQUESTED"  # 대여요청
    APPROVED = "APPROVED"    # 대여중 (소유자가 승인)
    RETURNED = "RETURNED"    # 반납완료
    REJECTED = "REJECTED"    # 거절됨
    CANCELED = "CANCELED"    # 요청취소

    @property
    def label(self) -> str:
        return STATUS_LABELS[self]

    @property
    def is_active(self) -> bool:
        return self in (RentalStatus.REQUESTED, RentalStatus.APPROVED)


STATUS_LABELS = {
    RentalStatus.REQUESTED: "대여요청",
    RentalStatus.APPROVED: "대여중",
    RentalStatus.RETURNED: "반납완료",
    RentalStatus.REJECTED: "거절됨",
    RentalStatus.CANCELED: "요청취소",
}


class Rental(Base):
    """회원 A(대여자)가 회원 B의 물품을 빌리는 하나의 거래. 회원끼리를 연결하는 모델."""

    __tablename__ = "rentals"

    id: Mapped[int] = mapped_column(primary_key=True)
    status: Mapped[RentalStatus] = mapped_column(
        Enum(RentalStatus, native_enum=False, length=20), default=RentalStatus.REQUESTED, index=True
    )
    message: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    # [N:1 양방향] Rental N ─ 1 Item
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"), index=True)
    item: Mapped["Item"] = relationship(back_populates="rentals")

    # [N:1 양방향] Rental N ─ 1 User(대여자)
    # ondelete를 걸지 않는다: 대여자 삭제는 서비스 계층에서 수동으로 처리한다(User.rentals 주석 참고).
    borrower_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    borrower: Mapped["User"] = relationship(back_populates="rentals", foreign_keys=[borrower_id])

    # [1:N 양방향] Rental 1 ─ N RentalLog
    # 상태 변경 이력은 대여기록의 일부이므로 대여기록과 생명주기를 같이 한다.
    # → cascade="all, delete-orphan"
    logs: Mapped[list["RentalLog"]] = relationship(
        back_populates="rental",
        cascade="all, delete-orphan",
        order_by="RentalLog.id",
    )


class RentalLog(Base):
    """대여 상태 변경 이력 (변경 전 → 변경 후, 누가, 언제)."""

    __tablename__ = "rental_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    from_status: Mapped[RentalStatus | None] = mapped_column(
        Enum(RentalStatus, native_enum=False, length=20), nullable=True
    )
    to_status: Mapped[RentalStatus] = mapped_column(Enum(RentalStatus, native_enum=False, length=20))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    rental_id: Mapped[int] = mapped_column(ForeignKey("rentals.id", ondelete="CASCADE"), index=True)
    rental: Mapped["Rental"] = relationship(back_populates="logs")

    # [N:1 단방향] 상태를 바꾼 회원. 회원 쪽에서 로그 목록을 볼 일은 없어 단방향으로 둔다.
    # 회원이 삭제되어도 이력은 남기도록 SET NULL.
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor: Mapped["User | None"] = relationship()
