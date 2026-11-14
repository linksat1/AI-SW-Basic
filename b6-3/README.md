# 이웃 물품 대여소 — 로그인이 되고 회원끼리 연결되는 웹 서비스

회원이 빌려줄 수 있는 물품을 등록하면, **다른 회원이 대여를 요청하고 소유자가 승인·거절·반납 확인**까지 처리하는 FastAPI SSR 웹 서비스입니다.
한 건의 대여(Rental)가 "빌려주는 회원"과 "빌리는 회원"을 연결합니다.

| 항목 | 내용 |
| --- | --- |
| 인증 방식 | **방식 A — 세션 기반** (`starlette.middleware.sessions`, itsdangerous 서명 쿠키) |
| 인가 | `Depends(require_user)`를 `/app/**` 라우터 단위로 적용 |
| 모델 | `User`, `Item`, `Rental`, `RentalLog` (4개, 1:N 관계 5개, 양방향 4개) |
| 상태 변경 | 대여요청 → 대여중 → 반납완료 / 거절됨 / 요청취소 |
| 화면 | Jinja2 템플릿 SSR |
| DB | SQLite (`data/app.db`, SQLAlchemy 2.x ORM) |
| 테스트 | `pytest` 28개 (인증·인가·연관관계·상태 전이·삭제 정책) |
| 보너스 | 전역 예외 처리 ✅ · 검색/필터 ✅ · 회원가입 + bcrypt 해싱 ✅ |

---

## 1. 버전

| 구분 | 버전 |
| --- | --- |
| Python | **3.12.13** (3.10 이상 필요) |
| fastapi | 0.162.7 |
| starlette | 1.10.0 (fastapi 의존성) |
| uvicorn | 0.54.0 |
| SQLAlchemy | 2.1.8 |
| Jinja2 | 3.1.6 |
| python-multipart | 0.0.33 |
| itsdangerous | 2.2.0 (세션 쿠키 서명) |
| bcrypt | 5.0.0 (비밀번호 해싱) |
| pytest / httpx | 9.2.0 / 0.28.1 (개발용, 테스트에서만 사용) |

> passlib는 bcrypt 4.1 이상과 버전 감지 코드가 충돌하는 문제가 있습니다. 그래서 같은 알고리즘을 `bcrypt` 패키지로 직접 호출합니다([app/auth/security.py](app/auth/security.py)). 허용 패키지 범위 안의 선택입니다.

## 2. 설치 및 실행

```bash
cd b6-3

# 1) 가상환경 생성 (Python 3.10+)
python3.12 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 2) 패키지 설치
pip install -r requirements.txt            # 실행용
pip install -r requirements-dev.txt        # 테스트까지 하려면

# 3) 서버 실행
uvicorn app.main:app --reload
# → http://127.0.0.1:8000
```

처음 실행하면 `data/app.db`가 생기고 테스트 계정과 샘플 데이터가 자동으로 들어갑니다. 초기화하려면 서버를 끄고 `data/app.db`를 지운 뒤 다시 실행합니다.

```bash
# 테스트 실행 (임시 DB를 사용하므로 data/app.db에는 영향 없음)
python -m pytest -q
```

### 환경변수 (선택)

| 이름 | 기본값 | 설명 |
| --- | --- | --- |
| `SECRET_KEY` | `dev-only-change-me` | 세션 쿠키 서명 키. **외부 배포 시 반드시 변경** |
| `DATABASE_URL` | `sqlite:///data/app.db` | SQLAlchemy DB URL |
| `SESSION_HTTPS_ONLY` | `false` | HTTPS 배포 시 `true` (Secure 쿠키) |
| `SEED_DEMO` | `true` | DB가 비어 있으면 테스트 계정/샘플 데이터 생성 |

## 3. 테스트 계정

**DB 저장 방식**입니다. 서버를 처음 시작할 때 [app/seed.py](app/seed.py)가 bcrypt로 해싱한 비밀번호와 함께 DB에 넣습니다. `/signup`에서 새 계정을 직접 만들 수도 있습니다.

| 아이디 | 비밀번호 | 닉네임 | 시드 상태 |
| --- | --- | --- | --- |
| `alice` | `alice1234` | 앨리스 | 텐트·책 소유. **bob의 텐트 대여요청이 대기 중** → 승인/거절 시연용 |
| `bob` | `bob12345` | 밥 | 전동드릴 소유. carol에게 **대여중** → 반납 확인 시연용 |
| `carol` | `carol1234` | 캐럴 | 보드게임 소유. bob의 드릴을 빌리는 중 |

## 4. 공개 / 보호 경로 정책

| 구분 | 경로 | 비로그인 접근 시 | 처리 위치 |
| --- | --- | --- | --- |
| 공개 | `/` | 접근 가능 (로그인 버튼 표시) | `routers/public.py` + `get_current_user` |
| 공개 | `/login` (GET/POST) | 접근 가능 | `routers/public.py` |
| 공개 | `/signup` (GET/POST) | 접근 가능 | `routers/public.py` |
| 공개 | `/logout` (POST) | 세션만 비움 | `routers/public.py` |
| 공개 | `/static/**` | 접근 가능 | `StaticFiles` |
| **보호** | `/app` | `303 → /login?next=/app` | `require_user` (라우터 단위) |
| **보호** | `/app/items/**` | `303 → /login?next=...` | `require_user` (라우터 단위) |
| **보호** | `/app/rentals/**` | `303 → /login?next=...` | `require_user` (라우터 단위) |
| **보호** | `/app/members/**`, `/app/me/**` | `303 → /login?next=...` | `require_user` (라우터 단위) |

규칙은 **`/app`으로 시작하면 보호, 나머지는 공개**입니다. 로그인한 뒤에는 `next`에 담긴 원래 경로로 돌아갑니다. 단, `/app`으로 시작하는 경로만 허용해서 외부 사이트로 보내는 오픈 리다이렉트를 막습니다.

로그인은 했지만 **거래 당사자가 아닌 경우**(예: 남의 거래 상세, 남의 물품 승인)에는 서비스 계층이 `403`을 돌려줍니다. 역할 기반 권한(RBAC)이 아니라 "본인 데이터인가"를 확인하는 수준입니다.

## 5. 주요 기능 경로

| 메서드 | 경로 | 기능 |
| --- | --- | --- |
| GET | `/` | 홈 (로그인 상태에 따라 버튼/메뉴 변화) |
| GET/POST | `/login` | 로그인 폼 / 로그인 처리 (실패 시 401 + 오류 문구) |
| GET/POST | `/signup` | 회원가입 (bcrypt 해싱 저장 후 자동 로그인) |
| POST | `/logout` | 로그아웃 |
| GET | `/app` | 대시보드: 처리할 요청 · 빌려준 물품 · 빌리는 중 |
| GET | `/app/items?q=&category=&available=1` | 물품 목록 + 검색/필터 |
| GET/POST | `/app/items/new` | 물품 등록 |
| GET | `/app/items/{id}` | 물품 상세 + 소유자 + 대여기록 |
| POST | `/app/items/{id}/rent` | 대여 요청 (→ 대여요청) |
| POST | `/app/items/{id}/delete` | 물품 삭제 (진행 중 거래 있으면 409) |
| GET | `/app/rentals?role=borrowed\|lent&status=` | 내 거래 목록 + 필터 |
| GET | `/app/rentals/{id}` | 거래 상세 + 가능한 버튼 + 상태 변경 이력 |
| POST | `/app/rentals/{id}/approve` | 승인 (소유자, 대여요청 → 대여중) |
| POST | `/app/rentals/{id}/reject` | 거절 (소유자, 대여요청 → 거절됨) |
| POST | `/app/rentals/{id}/cancel` | 요청 취소 (대여자, 대여요청 → 요청취소) |
| POST | `/app/rentals/{id}/return` | 반납 확인 (소유자, 대여중 → 반납완료) |
| GET | `/app/members`, `/app/members/{id}` | 회원 목록 / 회원 상세 (등록 물품 + 빌린 기록) |
| POST | `/app/me/delete` | 회원 탈퇴 (삭제 정책 시연) |

## 6. 인증 방식 선택 사유 — 세션(방식 A)

- **SSR 화면과 잘 맞습니다.** 브라우저가 쿠키를 자동으로 보내므로, 폼 POST나 링크 이동에 토큰을 붙이는 JavaScript가 필요 없습니다. JWT를 쓰면 토큰을 쿠키나 localStorage에 직접 넣고 관리해야 합니다.
- **로그아웃이 확실합니다.** 세션을 비우면 끝납니다. JWT는 만료 전까지 유효해서 강제로 무효화하려면 블랙리스트가 따로 필요합니다.
- **매 요청 DB 재조회:** 세션에는 `user_id`만 저장하고, 사용자 정보는 요청마다 DB에서 다시 읽습니다. 그래서 탈퇴한 회원의 세션은 다음 요청에서 바로 무효가 됩니다.
- 쿠키는 `itsdangerous`로 **서명**되어 위조할 수 없습니다. 다만 **암호화는 아니므로** 비밀번호 같은 민감정보는 넣지 않습니다. `SameSite=Lax`이므로 다른 사이트에서 보낸 POST에는 쿠키가 실리지 않습니다.
- 다른 클라이언트(모바일 앱 등)에 API를 제공해야 하면 JWT가 더 적합합니다. 이 과제는 SSR 웹 하나라서 세션을 선택했습니다.

## 7. 구조

```
b6-3/
├── app/
│   ├── main.py            앱 조립: SessionMiddleware, 라우터 등록, 전역 예외 처리기
│   ├── config.py          환경변수 설정
│   ├── database.py        엔진/세션 팩토리, get_db 의존성
│   ├── exceptions.py      AppError(404/403/409/400), LoginRequiredError
│   ├── templating.py      Jinja2 렌더 헬퍼 (current_user, flash 자동 주입)
│   ├── seed.py            테스트 계정/샘플 데이터
│   ├── auth/              ── 인증·인가
│   │   ├── dependencies.py   get_current_user(인증) / require_user(인가)
│   │   ├── session.py        세션 로그인/로그아웃, flash
│   │   └── security.py       bcrypt 해싱/검증
│   ├── routers/           ── 요청/응답 (폼 파싱 → 서비스 호출 → 템플릿/리다이렉트)
│   │   ├── public.py  members.py  items.py  rentals.py
│   ├── services/          ── 비즈니스 로직 (규칙 검사, 상태 전이, 삭제 정책)
│   │   ├── auth_service.py  item_service.py  rental_service.py  user_service.py
│   ├── repositories/      ── 데이터 접근 (SQLAlchemy 쿼리만)
│   │   ├── user_repository.py  item_repository.py  rental_repository.py
│   ├── models/            ── SQLAlchemy ORM 모델
│   │   ├── user.py  item.py  rental.py (Rental, RentalLog, RentalStatus)
│   ├── templates/         ── Jinja2 (base, index, login, signup, dashboard, items/, rentals/, users/, error)
│   └── static/style.css
├── tests/                 pytest 28개
├── docs/테스트결과.txt
├── 평가질문_설명자료.md
└── requirements.txt / requirements-dev.txt
```

요청 흐름: `router` → `Depends(require_user)` → `service`(규칙) → `repository`(쿼리) → `model` → `router`가 템플릿 렌더 또는 303 리다이렉트

## 8. 도메인 모델과 연관관계

```
User ──1:N──▶ Item          User.items  ⇄ Item.owner        (양방향, cascade="all, delete-orphan")
User ──1:N──▶ Rental        User.rentals ⇄ Rental.borrower  (양방향, cascade 없음 → 서비스에서 수동 처리)
Item ──1:N──▶ Rental        Item.rentals ⇄ Rental.item      (양방향, cascade="all, delete-orphan")
Rental ─1:N─▶ RentalLog     Rental.logs  ⇄ RentalLog.rental (양방향, cascade="all, delete-orphan")
RentalLog ─N:1─▶ User       RentalLog.actor                 (단방향, ondelete="SET NULL")
```

`User`와 `User`의 N:M 관계(누가 누구에게 빌렸나)를 중간 모델 `Rental`로 풀었습니다. 그래서 한 거래가 두 회원을 연결합니다.

**부모 삭제 시 자식 처리 정책** (이유는 모델과 서비스 코드에 주석으로 적었습니다)

| 부모 → 자식 | 정책 | 이유 |
| --- | --- | --- |
| User → Item | `cascade="all, delete-orphan"` | 탈퇴한 회원의 물품은 빌려줄 사람이 없으므로 남길 이유가 없음 |
| Item → Rental | `cascade="all, delete-orphan"` + **진행 중이면 삭제 차단** | 물품 없는 대여기록은 의미가 없지만, 진행 중 거래를 지우면 상대 회원의 거래가 사라짐 |
| User → Rental(대여자) | **cascade 없음, 수동 처리** | 대여기록의 주인은 물품 쪽. 진행 중이면 탈퇴 차단, 끝난 기록만 서비스가 삭제 |
| Rental → RentalLog | `cascade="all, delete-orphan"` | 이력은 거래의 일부 |
| User → RentalLog.actor | `SET NULL` | 상태를 바꾼 회원이 탈퇴해도 이력은 남김 ("탈퇴한 회원"으로 표시) |

## 9. 핵심 비즈니스 기능 — 대여 상태 변경

```
REQUESTED(대여요청) ──approve(소유자)──▶ APPROVED(대여중) ──return(소유자)──▶ RETURNED(반납완료)
       ├──reject(소유자)──▶ REJECTED(거절됨)
       └──cancel(대여자)──▶ CANCELED(요청취소)
```

- 허용 전이와 수행 주체는 [app/services/rental_service.py](app/services/rental_service.py)의 `TRANSITIONS` 표 한 곳에서 정의합니다. 라우터는 `change_status(action)`만 호출합니다.
- 함께 바뀌는 상태: 승인하면 `Item.is_available = False`가 되고, **같은 물품의 다른 대기 요청은 자동 거절**됩니다. 반납을 확인하면 `Item.is_available = True`로 돌아옵니다.
- 잘못된 전이(이미 반납된 건을 다시 승인 등)는 `409`, 다른 사람이 시도하면 `403`을 돌려줍니다.
- **변경 전/후 확인:** 처리 직후 `상태가 변경되었습니다: 대여요청 → 대여중` 메시지가 표시되고, 거래 상세의 "상태 변경 이력"에 `이전 → 이후 · 누가 · 언제`가 쌓입니다(`RentalLog`).

## 10. 시연 흐름 (끊김 없는 사용자 흐름)

1. `/` → **[로그인]** → `alice / alice1234` → "로그인 성공! 앨리스님 환영합니다" + 상단에 **[로그아웃]**
2. 대시보드 "처리할 요청"에서 bob의 **2인용 텐트** 요청 클릭 → 상태 `대여요청`
3. **[승인]** → `대여요청 → 대여중` 메시지, 이력 1줄 추가, 물품 상세에서 `대여중`
4. **[반납 확인]** → `대여중 → 반납완료`, 물품은 다시 `대여가능`
5. **[+ 물품 등록]**으로 새 물품 생성 → 로그아웃 → `bob` 로그인 → 새 물품에 **[대여 요청하기]** → `없음 → 대여요청`
6. 회원 메뉴 → 앨리스 상세: **등록 물품 목록과 빌린 기록**이 함께 표시됨 (연관관계 출력)
7. 로그아웃한 뒤 주소창에 `/app/items` 입력 → 로그인 화면으로 이동하고 "로그인이 필요한 페이지입니다" 안내 표시

## 11. 보너스 구현

- **전역 예외 처리:** [app/main.py](app/main.py)의 `@app.exception_handler`가 `AppError` 계열(404/403/409/400), 존재하지 않는 경로(404), 폼 검증 오류(422)를 같은 `error.html` 화면으로 안내합니다. `LoginRequiredError`는 로그인 페이지로 리다이렉트합니다.
- **검색/필터:** 물품은 이름·설명 검색, 카테고리, 대여 가능만 보기를 지원합니다. 거래는 역할(빌린/빌려준)과 상태로 거릅니다. 조건이 있을 때만 `WHERE`를 붙이는 동적 쿼리입니다([item_repository.search](app/repositories/item_repository.py)).
- **회원가입 + 비밀번호 해싱:** `/signup`에서 입력을 검증한 뒤 `bcrypt.hashpw`(salt 포함)로 저장합니다. 로그인할 때는 `bcrypt.checkpw`로 비교합니다. 아이디가 틀렸는지 비밀번호가 틀렸는지는 구분해서 알려주지 않습니다.
- 미구현: OAuth2 소셜 로그인, 외부 배포
