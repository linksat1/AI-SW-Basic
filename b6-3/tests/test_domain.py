from app.models import Item, Rental, RentalStatus, User
from tests.conftest import login


def test_relation_data_on_member_page(client):
    login(client, "alice", "alice1234")
    page = client.get("/app/members/1").text  # alice
    assert "2인용 텐트" in page and "클린 코드" in page  # User.items
    carol = client.get("/app/members/3").text
    assert "무선 전동드릴" in carol and "밥" in carol  # User.rentals → Rental.item → Item.owner


def test_full_flow_create_request_approve_return(client):
    # alice: 물품 등록
    login(client, "alice", "alice1234")
    r = client.post("/app/items/new", data={"name": "빔프로젝터", "category": "전자기기", "description": "HDMI"}, follow_redirects=False)
    item_url = r.headers["location"]
    assert "빔프로젝터" in client.get("/app/items?q=빔").text
    client.post("/logout")

    # bob: 대여 요청
    login(client, "bob", "bob12345")
    r = client.post(f"{item_url}/rent", data={"message": "회의용"}, follow_redirects=False)
    rental_url = r.headers["location"]
    page = client.get(rental_url).text
    assert "대여요청" in page and "요청 취소" in page and ">승인<" not in page
    # 대여자는 승인할 수 없다
    assert client.post(f"{rental_url}/approve").status_code == 403
    client.post("/logout")

    # alice: 승인 → 상태 변경 전/후 메시지 + 물품 대여중
    login(client, "alice", "alice1234")
    page = client.post(f"{rental_url}/approve").text
    assert "대여요청 → 대여중" in page
    assert "대여중" in client.get(item_url).text
    # 같은 전이를 다시 하면 409
    r = client.post(f"{rental_url}/approve")
    assert r.status_code == 409 and "현재 상태가 &#39;대여중&#39;" in r.text

    # 반납 확인 → 물품 다시 대여 가능
    page = client.post(f"{rental_url}/return").text
    assert "대여중 → 반납완료" in page
    assert "대여가능" in client.get(item_url).text


def test_approve_auto_rejects_other_pending(client):
    # 시드: bob이 alice 텐트(1번 물품)를 요청 중(거래 #2). carol도 요청.
    login(client, "carol", "carol1234")
    r = client.post("/app/items/1/rent", data={"message": ""}, follow_redirects=False)
    carol_rental = r.headers["location"]
    client.post("/logout")

    login(client, "alice", "alice1234")
    page = client.post("/app/rentals/2/approve").text
    assert "자동 거절" in page
    assert "거절됨" in client.get(carol_rental).text


def test_cannot_request_own_or_rented_item(client):
    login(client, "bob", "bob12345")
    assert client.post("/app/items/3/rent", data={}).status_code == 400  # 본인 드릴
    login(client, "alice", "alice1234")
    assert client.post("/app/items/3/rent", data={}).status_code == 409  # 대여중인 드릴


def test_non_party_cannot_view_rental(client):
    login(client, "alice", "alice1234")
    assert client.get("/app/rentals/1").status_code == 403  # bob↔carol 거래


def test_not_found_uses_global_handler(client):
    login(client, "alice", "alice1234")
    r = client.get("/app/items/999")
    assert r.status_code == 404 and "999번 물품이 없습니다" in r.text and "환영합니다" in r.text
    assert client.get("/no-such-page").status_code == 404


def test_filters(client):
    login(client, "alice", "alice1234")
    page = client.get("/app/items?available=1").text
    assert "무선 전동드릴" not in page and "카탄 보드게임" in page
    page = client.get("/app/items?category=도서").text
    assert "클린 코드" in page and "2인용 텐트" not in page
    page = client.get("/app/rentals?role=lent&status=REQUESTED").text
    assert "2인용 텐트" in page


def test_delete_item_blocked_while_active_then_cascades(client):
    login(client, "alice", "alice1234")
    assert client.post("/app/items/1/delete").status_code == 409  # 요청 대기 중
    client.post("/app/rentals/2/reject")
    client.post("/app/items/1/delete")
    with client.app.state.session_factory() as db:
        assert db.get(Item, 1) is None
        assert db.get(Rental, 2) is None  # cascade="all, delete-orphan"


def test_user_delete_policy(client):
    login(client, "carol", "carol1234")
    r = client.post("/app/me/delete")
    assert r.status_code == 409  # 드릴을 빌리는 중이라 탈퇴 불가

    login(client, "bob", "bob12345")
    client.post("/app/rentals/1/return")
    client.post("/app/rentals/2/cancel")  # bob이 텐트 요청 취소
    login(client, "carol", "carol1234")
    client.post("/app/me/delete")
    with client.app.state.session_factory() as db:
        assert db.query(User).filter_by(username="carol").first() is None
        assert db.query(Item).filter_by(name="카탄 보드게임").first() is None  # items cascade
        assert db.get(Rental, 1) is None  # 끝난 대여기록 수동 삭제
        assert db.query(Rental).filter(Rental.status == RentalStatus.CANCELED).count() == 1
