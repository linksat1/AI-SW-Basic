# API 명세서

- Base URL: `http://<배포 주소>` (로컬: `http://localhost:8000`)
- 형식: 요청과 응답 본문은 모두 `application/json` (UTF-8)
- 인증: `Authorization: Bearer <access_token>`. 토큰은 `POST /api/auth/login`으로 받습니다.
- 시각: UTC ISO-8601 (`2026-11-14T04:33:31Z`)
- 대화형 문서: 서버 실행 후 `/docs`(Swagger UI), `/openapi.json`

## 공통 규칙

### REST 설계

| 원칙 | 적용 |
| --- | --- |
| 자원은 복수 명사 URL | `/api/posts`, `/api/chat/sessions`, 하위 자원 `/api/chat/sessions/{id}/messages` |
| 행위는 HTTP 메서드 | 조회 `GET`, 생성 `POST`, 전체 수정 `PUT`, 부분 수정 `PATCH`, 삭제 `DELETE` |
| 생성 결과 | `201 Created` + `Location` 헤더(새 자원 주소) + 생성된 자원 본문 |
| 삭제 결과 | `204 No Content` (본문 없음) |
| 인증 실패 / 권한 없음 | `401` + `WWW-Authenticate: Bearer` / `403` |

### 상태 코드

| 코드 | 의미 | 예 |
| --- | --- | --- |
| 200 | 조회, 수정 성공 | `GET /api/posts`, `PUT /api/posts/1` |
| 201 | 생성 성공 | 회원가입, 세션 생성, 메시지 전송, 글 작성 |
| 204 | 성공, 본문 없음 | 로그아웃, 삭제 |
| 401 | 인증 필요 또는 토큰 무효 | 토큰 없음, 만료, 로그아웃된 토큰 |
| 403 | 인증은 됐지만 권한 없음 | 다른 사람의 게시글 수정/삭제 |
| 404 | 자원 없음 | 없는 글, **다른 사람의 대화 세션** |
| 409 | 충돌 | 이미 가입된 이메일 |
| 422 | 입력 검증 실패 | 빈 제목, 짧은 비밀번호, 숫자가 아닌 id |
| 500 | 서버 오류 | 예상하지 못한 오류 |
| 502 / 503 / 504 | AI API 오류 | 인증 실패 / 일시 장애 / 타임아웃 |

### 오류 응답 형식

```json
{ "error": { "code": "VALIDATION_ERROR", "message": "제목을(를) 입력해 주세요.", "field": "title" } }
```

`field`는 입력 검증 오류(422)에만 붙습니다. AI 오류에는 서버 로그와 대조할 `request_id`가 붙습니다.

| `error.code` | 상태 | 설명 |
| --- | --- | --- |
| `NOT_AUTHENTICATED` | 401 | `Authorization` 헤더 없음 |
| `INVALID_TOKEN` / `TOKEN_EXPIRED` / `TOKEN_REVOKED` | 401 | 위조·손상 / 만료 / 로그아웃한 토큰 |
| `INVALID_CREDENTIALS` | 401 | 이메일 또는 비밀번호 불일치 |
| `EMAIL_TAKEN` | 409 | 이미 가입된 이메일 |
| `VALIDATION_ERROR` | 422 | 요청 형식이나 값 오류 |
| `MESSAGE_TOO_LONG` | 422 | 메시지 최대 글자 수 초과 |
| `SESSION_NOT_FOUND` | 404 | 없는 세션이거나 다른 사용자의 세션 |
| `POST_NOT_FOUND` | 404 | 없는 게시글 |
| `NOT_POST_OWNER` | 403 | 작성자가 아님 |
| `AI_TIMEOUT` | 504 | AI 응답 시간 초과 |
| `AI_CONNECTION`, `AI_RATE_LIMIT`, `AI_UNAVAILABLE`, `AI_NOT_CONFIGURED` | 503 | 네트워크 오류, 요청 한도 초과, AI 서버 오류, API 키 미설정 |
| `AI_AUTH`, `AI_CONFIG`, `AI_BAD_REQUEST`, `AI_EMPTY` | 502 | API 키 인증 실패, 모델 설정 오류, 잘못된 요청, 빈 응답 |
| `AI_REFUSED` | 422 | AI가 답변을 거절 |
| `AI_INTERNAL`, `DB_SAVE_FAILED`, `INTERNAL_ERROR` | 500 | 서버 내부 오류 |

## 엔드포인트 목록

| 메서드 | URL | 설명 | 인증 | 성공 |
| --- | --- | --- | --- | --- |
| POST | `/api/auth/signup` | 회원가입 | X | 201 |
| POST | `/api/auth/login` | 로그인, JWT 발급 | X | 200 |
| POST | `/api/auth/logout` | 로그아웃 (토큰 폐기) | O | 204 |
| GET | `/api/users/me` | 내 정보 | O | 200 |
| GET | `/api/chat/sessions` | 내 대화 세션 목록 | O | 200 |
| POST | `/api/chat/sessions` | 새 대화 세션 생성 | O | 201 |
| GET | `/api/chat/sessions/{id}` | 세션 정보 | O (본인) | 200 |
| PATCH | `/api/chat/sessions/{id}` | 세션 이름 변경 | O (본인) | 200 |
| DELETE | `/api/chat/sessions/{id}` | 세션 삭제 (메시지 포함) | O (본인) | 204 |
| GET | `/api/chat/sessions/{id}/messages` | 메시지 내역 | O (본인) | 200 |
| POST | `/api/chat/sessions/{id}/messages` | 메시지 전송, AI 응답 생성 | O (본인) | 201 |
| GET | `/api/posts` | 게시글 목록 | X | 200 |
| GET | `/api/posts/{id}` | 게시글 상세 | X | 200 |
| POST | `/api/posts` | 게시글 작성 | O | 201 |
| PUT | `/api/posts/{id}` | 게시글 수정 | O (작성자) | 200 |
| DELETE | `/api/posts/{id}` | 게시글 삭제 | O (작성자) | 204 |
| GET | `/health` | 서버, DB 상태 | X | 200 |

---

## 인증

### POST `/api/auth/signup` 회원가입

요청 본문

| 필드 | 타입 | 필수 | 규칙 |
| --- | --- | --- | --- |
| `email` | string | O | 이메일 형식, 소문자로 저장, 중복 불가 |
| `password` | string | O | 8~64자 |
| `nickname` | string | O | 앞뒤 공백 제거 후 2~20자 |

```bash
curl -X POST $BASE/api/auth/signup -H "Content-Type: application/json" \
  -d '{"email":"alice@example.com","password":"password123","nickname":"앨리스"}'
```

`201 Created`, `Location: /api/users/me`

```json
{ "id": 1, "email": "alice@example.com", "nickname": "앨리스", "created_at": "2026-11-14T04:33:31Z" }
```

오류: `409 EMAIL_TAKEN`, `422 VALIDATION_ERROR`

### POST `/api/auth/login` 로그인

| 필드 | 타입 | 필수 |
| --- | --- | --- |
| `email` | string | O |
| `password` | string | O |

`200 OK`

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 3600,
  "user": { "id": 1, "email": "alice@example.com", "nickname": "앨리스", "created_at": "2026-11-14T04:33:31Z" }
}
```

토큰 내용(payload): `sub`(사용자 id), `jti`(토큰 고유 id), `iat`(발급), `exp`(만료). HS256으로 서명합니다.

오류: `401 INVALID_CREDENTIALS`

### POST `/api/auth/logout` 로그아웃

요청 본문 없음. 헤더 `Authorization: Bearer <token>`

`204 No Content`. 이후 같은 토큰으로 요청하면 `401 TOKEN_REVOKED`

### GET `/api/users/me` 내 정보

`200 OK`: 회원가입 응답과 같은 형식

---

## 대화 세션

모든 엔드포인트는 로그인이 필요합니다. 다른 사용자의 세션 id로 요청하면 **`404 SESSION_NOT_FOUND`** 를 반환합니다. 403을 쓰면 그 id의 세션이 존재한다는 사실이 드러나므로, 존재 여부까지 숨기는 404를 선택했습니다.

### GET `/api/chat/sessions` 세션 목록

최근 활동순으로 정렬됩니다.

`200 OK`

```json
[
  { "id": 1, "title": "배포 방법 알려줘", "message_count": 4,
    "created_at": "2026-11-14T04:33:31Z", "updated_at": "2026-11-14T04:35:02Z" }
]
```

### POST `/api/chat/sessions` 세션 생성

| 필드 | 타입 | 필수 | 규칙 |
| --- | --- | --- | --- |
| `title` | string | X | 최대 100자. 생략하면 `"새 대화"`, 첫 메시지 앞 30자로 자동 변경 |

`201 Created`, `Location: /api/chat/sessions/1`

```json
{ "id": 1, "title": "새 대화", "message_count": 0, "created_at": "2026-11-14T04:33:31Z", "updated_at": "2026-11-14T04:33:31Z" }
```

### GET `/api/chat/sessions/{id}` 세션 정보

경로 파라미터 `id`: 정수. `200 OK`: 위와 같은 형식. 오류: `404`, `422`(숫자가 아님)

### PATCH `/api/chat/sessions/{id}` 이름 변경

| 필드 | 타입 | 필수 | 규칙 |
| --- | --- | --- | --- |
| `title` | string | O | 1~100자 |

`200 OK`: 바뀐 세션

### DELETE `/api/chat/sessions/{id}` 세션 삭제

`204 No Content`. 세션의 메시지도 함께 삭제됩니다.

### GET `/api/chat/sessions/{id}/messages` 메시지 내역

오래된 순으로 정렬됩니다.

`200 OK`

```json
[
  { "id": 1, "session_id": 1, "role": "user", "content": "배포 방법 알려줘", "status": "ok",
    "error_code": null, "model": null, "latency_ms": null, "created_at": "2026-11-14T04:33:31Z" },
  { "id": 2, "session_id": 1, "role": "assistant", "content": "uvicorn 을 systemd 로 등록하고 ...", "status": "ok",
    "error_code": null, "model": "claude-opus-5-5", "latency_ms": 2140, "created_at": "2026-11-14T04:33:33Z" }
]
```

AI 응답을 받지 못한 질문은 `role: "user"`, `status: "error"`, `error_code`가 채워진 채로 남습니다.

### POST `/api/chat/sessions/{id}/messages` 메시지 전송

| 필드 | 타입 | 필수 | 규칙 |
| --- | --- | --- | --- |
| `content` | string | O | 앞뒤 공백 제거 후 1자 이상, `MAX_MESSAGE_CHARS`(기본 2000)자 이하 |

처리: 같은 세션에서 응답까지 성공한 최근 Q/A `CONTEXT_TURNS`개(기본 10개)를 문맥으로 AI API를 호출한 뒤, 질문과 응답을 한 트랜잭션으로 저장합니다.

```bash
curl -X POST $BASE/api/chat/sessions/1/messages -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" -d '{"content":"내가 방금 뭘 물어봤지?"}'
```

`201 Created`

```json
{
  "user_message": { "id": 3, "session_id": 1, "role": "user", "content": "내가 방금 뭘 물어봤지?", "status": "ok", "...": "..." },
  "assistant_message": { "id": 4, "session_id": 1, "role": "assistant", "content": "직전에 '배포 방법'을 물어보셨고 ...",
                         "status": "ok", "model": "claude-opus-5-5", "latency_ms": 1240, "...": "..." },
  "session": { "id": 1, "title": "배포 방법 알려줘", "message_count": 4, "...": "..." }
}
```

AI 오류 예 `504 Gateway Timeout`

```json
{ "error": { "code": "AI_TIMEOUT", "message": "현재 응답이 지연되고 있어요. 잠시 후 다시 시도해 주세요." }, "request_id": "ae4ad8d20b5f" }
```

오류: `404 SESSION_NOT_FOUND`, `422 VALIDATION_ERROR` / `MESSAGE_TOO_LONG`, `502`/`503`/`504` AI 오류

---

## 게시판

### GET `/api/posts` 목록

| 쿼리 | 타입 | 기본값 | 규칙 |
| --- | --- | --- | --- |
| `page` | int | 1 | 1 이상 |
| `size` | int | 10 | 1~50 |

최신 글이 먼저 옵니다. `preview`는 내용 앞 80자입니다.

`200 OK`

```json
{
  "items": [
    { "id": 1, "title": "배포 팁", "preview": "systemd + nginx 로 배포하면 편합니다.",
      "author": { "id": 1, "nickname": "앨리스" },
      "created_at": "2026-11-14T04:33:31Z", "updated_at": "2026-11-14T04:33:31Z" }
  ],
  "total": 1, "page": 1, "size": 10
}
```

### GET `/api/posts/{id}` 상세

`200 OK`

```json
{ "id": 1, "title": "배포 팁", "content": "systemd + nginx 로 배포하면 편합니다.",
  "author": { "id": 1, "nickname": "앨리스" },
  "created_at": "2026-11-14T04:33:31Z", "updated_at": "2026-11-14T04:33:31Z" }
```

오류: `404 POST_NOT_FOUND`

### POST `/api/posts` 작성

| 필드 | 타입 | 필수 | 규칙 |
| --- | --- | --- | --- |
| `title` | string | O | 1~100자 |
| `content` | string | O | 1~10000자 |

`201 Created`, `Location: /api/posts/1`: 상세와 같은 형식

오류: `401`, `422`

### PUT `/api/posts/{id}` 수정

본문은 작성과 같습니다(제목과 내용 모두 보내는 전체 수정). `200 OK`: 수정된 글 (`updated_at` 갱신)

오류: `401`, `403 NOT_POST_OWNER`, `404`, `422`

### DELETE `/api/posts/{id}` 삭제

`204 No Content`. 오류: `401`, `403 NOT_POST_OWNER`, `404`

---

## 시스템

### GET `/health`

```json
{ "status": "ok", "db": "ok", "ai_provider": "anthropic", "ai_model": "claude-opus-5-5" }
```
