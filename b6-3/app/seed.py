"""테스트 계정과 샘플 데이터. DB가 비어 있을 때만 한 번 넣는다."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.security import hash_password
from app.models import Item, Rental, RentalLog, RentalStatus, User

TEST_ACCOUNTS = [
    # (아이디, 비밀번호, 닉네임)
    ("alice", "alice1234", "앨리스"),
    ("bob", "bob12345", "밥"),
    ("carol", "carol1234", "캐럴"),
]


def seed_demo(db: Session) -> None:
    if db.scalar(select(User.id).limit(1)) is not None:
        return

    users = {
        username: User(username=username, nickname=nickname, password_hash=hash_password(pw))
        for username, pw, nickname in TEST_ACCOUNTS
    }
    db.add_all(users.values())

    alice, bob, carol = users["alice"], users["bob"], users["carol"]
    tent = Item(name="2인용 텐트", category="캠핑", description="원터치 텐트. 팩/스트링 포함.", owner=alice)
    book = Item(name="클린 코드", category="도서", description="밑줄 조금 있음.", owner=alice)
    drill = Item(name="무선 전동드릴", category="공구", description="배터리 2개.", owner=bob, is_available=False)
    game = Item(name="카탄 보드게임", category="보드게임", description="확장판 미포함.", owner=carol)
    db.add_all([tent, book, drill, game])

    # 진행 중인 거래 예시: carol이 bob의 드릴을 빌리는 중 / bob이 alice의 텐트를 요청
    r1 = Rental(item=drill, borrower=carol, status=RentalStatus.APPROVED, message="주말에 선반 달려고요!")
    r1.logs = [
        RentalLog(from_status=None, to_status=RentalStatus.REQUESTED, actor=carol),
        RentalLog(from_status=RentalStatus.REQUESTED, to_status=RentalStatus.APPROVED, actor=bob),
    ]
    r2 = Rental(item=tent, borrower=bob, status=RentalStatus.REQUESTED, message="다음 주 캠핑 가요.")
    r2.logs = [RentalLog(from_status=None, to_status=RentalStatus.REQUESTED, actor=bob)]
    db.add_all([r1, r2])
    db.commit()
