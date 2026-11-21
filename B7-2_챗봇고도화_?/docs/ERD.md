# ERD (Entity-Relationship Diagram)

DB는 SQLite 파일 하나(`DATABASE_PATH`, 기본 `data/app.db`)이며, 서버가 처음 시작할 때 [app/db.py](../app/db.py)의 스키마로 테이블을 만듭니다.

```mermaid
erDiagram
    users ||--o{ chat_sessions : "소유 (1:N)"
    chat_sessions ||--o{ messages : "포함 (1:N)"
    users ||--o{ posts : "작성 (1:N)"

    users {
        INTEGER id PK
        TEXT email UK "NOCASE, 로그인 ID"
        TEXT password_hash "pbkdf2_sha256$반복$salt$hash"
        TEXT nickname "2~20자, 화면 표시용"
        TEXT created_at "UTC ISO-8601"
    }
    chat_sessions {
        INTEGER id PK
        INTEGER user_id FK "users.id, ON DELETE CASCADE"
        TEXT title "기본 '새 대화', 첫 메시지로 자동 설정"
        TEXT created_at
        TEXT updated_at "마지막 메시지 시각, 목록 정렬 기준"
    }
    messages {
        INTEGER id PK
        INTEGER session_id FK "chat_sessions.id, ON DELETE CASCADE"
        TEXT role "CHECK: user | assistant"
        TEXT content
        TEXT status "CHECK: ok | error"
        TEXT error_code "AI 실패 시 AI_TIMEOUT 등"
        TEXT model "응답한 모델 (assistant)"
        INTEGER latency_ms "AI 응답 시간 (assistant)"
        TEXT created_at
    }
    posts {
        INTEGER id PK
        INTEGER user_id FK "users.id, ON DELETE CASCADE"
        TEXT title "1~100자"
        TEXT content "1~10000자"
        TEXT created_at
        TEXT updated_at
    }
    revoked_tokens {
        TEXT jti PK "로그아웃한 JWT 의 고유 id"
        INTEGER expires_at "토큰 만료 시각 (Unix time)"
    }
```

`revoked_tokens`는 다른 테이블과 FK로 연결되지 않는 보조 테이블입니다. 로그아웃한 토큰의 `jti`를 토큰 만료 시각까지 보관합니다.

## 테이블 정의

### users

| 필드 | 타입 | 제약 | 설명 |
| --- | --- | --- | --- |
| `id` | INTEGER | PK, AUTOINCREMENT | 사용자 식별자. JWT `sub`에 들어감 |
| `email` | TEXT | NOT NULL, UNIQUE, COLLATE NOCASE | 로그인 ID. 대소문자 구분 없이 중복 불가 |
| `password_hash` | TEXT | NOT NULL | PBKDF2-SHA256(24만 회, 사용자별 salt). 원문은 저장하지 않음 |
| `nickname` | TEXT | NOT NULL | 게시글 작성자, 상단 메뉴에 표시 |
| `created_at` | TEXT | NOT NULL | 가입 시각 (UTC) |

### chat_sessions

| 필드 | 타입 | 제약 | 설명 |
| --- | --- | --- | --- |
| `id` | INTEGER | PK | 세션 식별자 |
| `user_id` | INTEGER | NOT NULL, FK → `users.id` ON DELETE CASCADE | 세션 소유자 |
| `title` | TEXT | NOT NULL | 세션 이름 |
| `created_at`, `updated_at` | TEXT | NOT NULL | 생성 시각, 마지막 활동 시각 |

인덱스: `idx_sessions_user (user_id, updated_at)`: 내 세션 목록을 최근순으로 조회

### messages

| 필드 | 타입 | 제약 | 설명 |
| --- | --- | --- | --- |
| `id` | INTEGER | PK | 메시지 식별자. 같은 세션 안에서 순서 기준 |
| `session_id` | INTEGER | NOT NULL, FK → `chat_sessions.id` ON DELETE CASCADE | 소속 세션 |
| `role` | TEXT | NOT NULL, CHECK (`user`, `assistant`) | 보낸 쪽 |
| `content` | TEXT | NOT NULL | 메시지 본문 |
| `status` | TEXT | NOT NULL, CHECK (`ok`, `error`), 기본 `ok` | AI 응답을 받지 못한 질문은 `error` |
| `error_code` | TEXT | NULL 허용 | 실패 원인 코드 |
| `model`, `latency_ms` | TEXT, INTEGER | NULL 허용 | AI 응답 메타데이터 |
| `created_at` | TEXT | NOT NULL | 작성 시각 |

인덱스: `idx_messages_session (session_id, id)`: 세션의 메시지 내역과 최근 문맥 조회

### posts

| 필드 | 타입 | 제약 | 설명 |
| --- | --- | --- | --- |
| `id` | INTEGER | PK | 게시글 식별자 |
| `user_id` | INTEGER | NOT NULL, FK → `users.id` ON DELETE CASCADE | 작성자 |
| `title`, `content` | TEXT | NOT NULL | 제목, 내용 |
| `created_at`, `updated_at` | TEXT | NOT NULL | 작성일시, 수정일시 |

## 관계 설정 근거

| 관계 | 근거 |
| --- | --- |
| `users` 1 : N `chat_sessions` | 한 사용자가 주제별로 여러 대화를 나눠 관리한다. 세션은 반드시 한 사람에게 속하므로 `user_id NOT NULL` |
| `chat_sessions` 1 : N `messages` | 메시지는 세션 안에서만 의미가 있다. 메시지에 `user_id`를 따로 두지 않고 세션을 거쳐 소유자를 찾는다. 그래서 "세션 소유자 ≠ 메시지 소유자" 같은 모순이 생길 수 없다 |
| `users` 1 : N `posts` | 게시글은 작성자 한 명을 가진다. 수정/삭제 권한을 `posts.user_id = 현재 사용자`로 판단한다 |

## 데이터 무결성 보장

- **참조 무결성**: 연결마다 `PRAGMA foreign_keys = ON`을 켜서 FK를 강제합니다. 없는 사용자나 세션을 가리키는 행은 만들 수 없습니다.
- **연쇄 삭제**: 세션을 지우면 그 메시지가 `ON DELETE CASCADE`로 함께 지워져, 주인 없는 메시지가 남지 않습니다.
- **도메인 제약**: `role`, `status`는 `CHECK`로 허용 값만 받습니다. `email`은 `UNIQUE COLLATE NOCASE`로 `A@x.com`과 `a@x.com`의 중복 가입을 막습니다.
- **트랜잭션**: 질문과 AI 응답, 세션의 `updated_at` 갱신을 한 트랜잭션([`save_exchange`](../app/db.py))으로 저장합니다. 질문만 저장되고 응답이 빠지는 반쪽 상태가 생기지 않습니다.
- **소유권 검사**: 세션 조회 쿼리 자체에 `WHERE id = ? AND user_id = ?`를 넣습니다. 다른 사용자의 세션은 애플리케이션 코드에 도달하기 전에 걸러집니다.
- **입력 검증**: 길이와 형식은 API 계층(Pydantic)에서 먼저 검사하고, DB의 `NOT NULL`, `CHECK`가 마지막 방어선이 됩니다.

## 과제 예시 ERD와의 차이

| 예시 | 이 프로젝트 | 이유 |
| --- | --- | --- |
| `User.username` | `users.nickname` | 로그인 ID는 이메일이고, 화면 표시 이름이라는 의미를 분명히 함 |
| `Message`: `role`, `content` | `status`, `error_code`, `model`, `latency_ms` 추가 | AI 실패를 기록하고 원인과 응답 시간을 추적 (Project A의 운영 요구 유지) |
| `ChatSession`: `created_at` | `updated_at` 추가 | 최근 대화한 세션이 목록 위에 오도록 정렬 |
| (없음) | `revoked_tokens` | JWT 로그아웃을 서버에서도 실제로 무효화 |
