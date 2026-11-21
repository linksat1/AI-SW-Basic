# AI 챗봇 서비스

로그인한 사용자의 질문을 서버가 받아 AI API(Anthropic Claude)로 답을 만들고, 같은 화면에 보여 주는 FastAPI 웹 서비스입니다. 질문과 응답은 SQLite에 사용자별로 쌓이며, 본인 기록 조회 API와 관리자 로그 화면으로 추적할 수 있습니다.

| 항목 | 내용 |
| --- | --- |
| 서비스 URL | `http://<배포 주소>` (평가 전에 채워 넣기) |
| GitHub | `https://github.com/<org>/<repo>` (평가 전에 채워 넣기) |
| 기술 스택 | Python 3.12, FastAPI, Jinja2, SQLite, Anthropic Python SDK, uvicorn, nginx |
| 테스트 | `pytest` 19개 (AI 호출은 mock, 외부 네트워크 불필요) |

## 목차

1. [프로젝트 개요](#1-프로젝트-개요)
2. [시스템 구조](#2-시스템-구조)
3. [API 명세](#3-api-명세)
4. [DB 구조](#4-db-구조)
5. [실행 및 배포 방법](#5-실행-및-배포-방법)
6. [운영: 로그, 예외 처리, 입력 검증](#6-운영-로그-예외-처리-입력-검증)
7. [DB 확인 가이드](#7-db-확인-가이드)
8. [민감정보 관리](#8-민감정보-관리)
9. [팀 구성 및 역할](#9-팀-구성-및-역할)
10. [협업 방식](#10-협업-방식)

---

## 1. 프로젝트 개요

### 문제 정의

학습 중에 생기는 질문(리눅스 명령, 배포, 코드 오류 등)은 검색만으로 맥락에 맞는 답을 찾기 어렵습니다. 범용 AI 서비스는 대화 기록을 팀이 관리하거나 사용자별로 추적할 수 없습니다. 이 서비스는 로그인한 사용자에게 문맥을 기억하는 AI 챗봇을 제공하고, 모든 질문과 응답을 사용자 기준으로 저장해 운영자가 확인할 수 있게 합니다.

### 타겟 사용자

- **일반 사용자**: 학습이나 업무 중 질문이 생긴 부트캠프 수강생과 주니어 개발자
- **관리자**: 사용자별 이용 현황과 오류를 확인하는 운영자(강사, 팀 리더)

### 핵심 시나리오

1. 사용자가 회원가입 후 로그인합니다. 로그인하지 않으면 채팅 화면과 API에 접근할 수 없습니다.
2. 채팅 화면에서 질문을 입력하면, 서버가 최근 대화 5개와 함께 AI API를 호출하고 응답을 같은 화면에 표시합니다.
3. "내가 방금 뭘 물어봤지?"처럼 앞 대화를 묻는 질문에도 저장된 기록을 바탕으로 답합니다.
4. AI 응답이 늦거나 실패하면 "현재 응답이 지연되고 있어요. 잠시 후 다시 시도해 주세요. (error: AI_TIMEOUT)" 같은 안내를 보여 주고, 서비스는 계속 동작합니다.
5. 사용자는 다시 접속해도 자기 대화 기록을 볼 수 있습니다. 관리자는 `/admin`에서 사용자별 로그와 오류를 조회합니다.

---

## 2. 시스템 구조

```mermaid
flowchart LR
    B[브라우저<br/>HTML + chat.js] -- HTTPS --> N[nginx<br/>리버스 프록시]
    N --> U[uvicorn<br/>FastAPI 앱]
    U -- 세션 쿠키 검증 --> AU[auth.py]
    U -- 질문 + 최근 N개 Q/A --> AI[ai.py]
    AI -- Messages API<br/>timeout 30s --> C[(Anthropic<br/>Claude API)]
    U -- 저장/조회 --> DB[(SQLite<br/>data/app.db)]
    U -- 이벤트 로그 --> L[logs/app.log<br/>+ stdout]
```

### 질문 처리 흐름 (`POST /api/chat`)

```mermaid
sequenceDiagram
    participant W as 브라우저
    participant S as FastAPI
    participant D as SQLite
    participant A as Claude API
    W->>S: POST /api/chat {message} (세션 쿠키)
    S->>S: 로그인 확인 → 입력 검증 (빈 값, 2000자)
    Note over S: request_received
    S->>D: 같은 사용자의 최근 성공 Q/A 5개 조회
    S->>A: system + 이전 Q/A + 이번 질문
    Note over S: ai_call_start
    alt 성공
        A-->>S: 응답 텍스트
        Note over S: ai_call_success latency_ms
        S->>D: INSERT status=success
        Note over S: db_save_success / db_save_failure
        S-->>W: 200 {answer, chat_id, ...}
    else 타임아웃/실패
        A--xS: APITimeoutError 등
        Note over S: ai_call_failure error_code
        S->>D: INSERT status=error, error_code
        S-->>W: 504/503/502 {error: {code, message}}
    end
```

### 주요 컴포넌트

| 파일 | 역할 |
| --- | --- |
| [app/main.py](app/main.py) | 앱 생성, 세션 미들웨어, 접근 로그, 공통 오류 처리, `/health` |
| [app/routes/pages.py](app/routes/pages.py) | HTML 화면과 폼 처리: 회원가입, 로그인, 로그아웃, 채팅, 관리자 화면 |
| [app/routes/api.py](app/routes/api.py) | JSON API: 질문/응답 파이프라인, 내 로그, 관리자 로그 |
| [app/ai.py](app/ai.py) | Claude API 호출, 타임아웃, SDK 예외를 서비스 오류 코드로 변환, mock 모드 |
| [app/auth.py](app/auth.py) | 비밀번호 해시(PBKDF2-SHA256), 로그인/관리자 권한 확인 |
| [app/db.py](app/db.py) | SQLite 스키마와 저장/조회 함수 |
| [app/logging_conf.py](app/logging_conf.py) | `event key=value` 형식 로그를 콘솔과 파일에 기록 |
| [app/templates/](app/templates/), [app/static/](app/static/) | 화면(Jinja2)과 채팅 스크립트, 스타일 |
| [scripts/](scripts/) | DB 확인용 SQL과 Python 스크립트 |
| [deploy/](deploy/), [Dockerfile](Dockerfile) | systemd, nginx 설정과 컨테이너 배포 |

### 설계 결정

- **AI 호출은 서버에서만**: 브라우저는 `/api/chat`만 호출하고, API 키는 서버 환경 변수에만 있습니다.
- **문맥 유지 전략**: 같은 사용자의 최근 성공한 Q/A `CONTEXT_TURNS`개(기본 5개)를 시간순으로 `messages`에 넣습니다. 실패한 요청은 문맥에서 빼서 오류가 다음 답변에 섞이지 않게 합니다. 개수를 제한해 토큰 비용과 응답 시간이 대화 길이에 따라 계속 늘어나지 않게 합니다.
- **세션 쿠키 인증**: 서명된 세션 쿠키(`HttpOnly`, `SameSite=Lax`)에 `user_id`만 저장합니다. 화면 요청은 로그인 화면으로 보내고, API 요청은 `401`을 반환합니다.
- **모델 설정**: 기본 모델은 `claude-opus-5-5`, `effort=low`(채팅에 충분하고 응답이 빠름)입니다. 안전 분류기가 답변을 거절하면 서버 측 대체 모델(`fallbacks: "default"`)이 같은 요청을 다시 처리합니다. 모두 환경 변수로 바꿀 수 있습니다.

---

## 3. API 명세

모든 오류 응답은 같은 형식입니다.

```json
{ "error": { "code": "AI_TIMEOUT", "message": "현재 응답이 지연되고 있어요. 잠시 후 다시 시도해 주세요." }, "request_id": "ae4ad8d20b5f" }
```

### 화면 (HTML)

| 메서드 | 경로 | 로그인 | 설명 |
| --- | --- | --- | --- |
| GET | `/` | - | 로그인 상태면 `/chat`, 아니면 `/login`으로 이동 |
| GET, POST | `/signup` | - | 회원가입 화면 / 가입 처리 후 자동 로그인 |
| GET, POST | `/login` | - | 로그인 화면 / 로그인 처리 |
| POST | `/logout` | - | 세션 삭제 |
| GET | `/chat` | 필요 | 채팅 화면. 비로그인 시 `/login`으로 이동 |
| GET | `/admin` | 관리자 | 사용자별 통계와 대화 로그. 일반 사용자는 403 |

### JSON API

| 메서드 | 경로 | 권한 | 설명 |
| --- | --- | --- | --- |
| POST | `/api/chat` | 로그인 | 질문 → AI 응답 → 저장 |
| GET | `/api/me/chats` | 로그인 | 내 대화 로그 (최신순) |
| GET | `/api/admin/chats` | 관리자 | 전체 또는 특정 사용자의 대화 로그 |
| GET | `/api/admin/users` | 관리자 | 사용자별 대화 수, 오류 수, 마지막 대화 시각 |
| GET | `/health` | - | 서버와 DB 상태 |

FastAPI가 자동으로 만드는 문서는 `/docs`(Swagger UI)에서 볼 수 있습니다.

### 예시: 로그인부터 질문까지 (curl)

```bash
BASE=http://localhost:8000
# 회원가입(가입 즉시 로그인). 세션 쿠키를 cookies.txt 에 저장
curl -c cookies.txt -X POST $BASE/signup -d username=alice -d password=password123 -d password_confirm=password123
# 이미 가입했다면 로그인
curl -c cookies.txt -X POST $BASE/login -d username=alice -d password=password123
```

#### `POST /api/chat`

요청

```bash
curl -b cookies.txt -X POST $BASE/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "FastAPI 앱을 리눅스 서버에 배포하는 방법 알려줘"}'
```

| 필드 | 타입 | 규칙 |
| --- | --- | --- |
| `message` | string | 앞뒤 공백 제거 후 1자 이상, `MAX_QUESTION_CHARS`(기본 2000)자 이하 |

응답 `200`

```json
{
  "chat_id": 12,
  "saved": true,
  "request_id": "6c746169d2a0",
  "question": "FastAPI 앱을 리눅스 서버에 배포하는 방법 알려줘",
  "answer": "가장 간단한 방법은 uvicorn 을 systemd 서비스로 등록하고 nginx 로 80 포트를 연결하는 것입니다. ...",
  "model": "claude-opus-5-5",
  "latency_ms": 2140
}
```

DB 저장에 실패해도 응답은 돌려주며, 이때 `"saved": false`와 `"warning"`이 붙습니다.

오류 응답

| 상태 | `error.code` | 상황 |
| --- | --- | --- |
| 401 | `NOT_AUTHENTICATED` | 로그인하지 않음 |
| 422 | `VALIDATION_ERROR` | 빈 질문, 잘못된 JSON |
| 422 | `QUESTION_TOO_LONG` | 최대 글자 수 초과 |
| 422 | `AI_REFUSED` | AI가 답변을 거절 |
| 504 | `AI_TIMEOUT` | `AI_TIMEOUT_SECONDS` 안에 응답 없음 |
| 503 | `AI_CONNECTION`, `AI_RATE_LIMIT`, `AI_UNAVAILABLE`, `AI_NOT_CONFIGURED` | 네트워크 오류, 요청 한도 초과, AI 서버 오류, API 키 미설정 |
| 502 | `AI_AUTH`, `AI_CONFIG`, `AI_BAD_REQUEST`, `AI_EMPTY` | 키 인증 실패, 모델 설정 오류, 잘못된 요청, 빈 응답 |
| 500 | `AI_INTERNAL` | 예상하지 못한 오류 (서버는 계속 동작) |

#### `GET /api/me/chats`

```bash
curl -b cookies.txt "$BASE/api/me/chats?limit=2&status=success"
```

| 쿼리 | 기본값 | 설명 |
| --- | --- | --- |
| `limit` | 50 | 1~200 |
| `offset` | 0 | 페이지 시작 위치 |
| `status` | (전체) | `success` 또는 `error` |

응답 `200`

```json
{
  "total": 3,
  "limit": 2,
  "offset": 0,
  "items": [
    {
      "id": 3, "user_id": 1, "username": "alice", "request_id": "ae4ad8d20b5f",
      "question": "긴 글 요약해줘", "answer": null, "status": "error", "error_code": "AI_TIMEOUT",
      "model": "claude-opus-5-5", "latency_ms": 30012, "created_at": "2026-11-14T04:01:49Z"
    },
    {
      "id": 2, "user_id": 1, "username": "alice", "request_id": "0a50f165d298",
      "question": "내가 방금 뭘 물어봤지?", "answer": "직전에 '배포 방법'을 물어보셨고, ...", "status": "success",
      "error_code": null, "model": "claude-opus-5-5", "latency_ms": 1240, "created_at": "2026-11-14T04:01:20Z"
    }
  ]
}
```

#### `GET /api/admin/chats` (관리자)

```bash
curl -b admin_cookies.txt "$BASE/api/admin/chats?username=alice&status=error&limit=20"
```

`user_id` 또는 `username`으로 사용자를 고르고, `status`, `limit`, `offset`은 `/api/me/chats`와 같습니다. 응답 형식도 같습니다. 일반 사용자가 호출하면 `403 FORBIDDEN`, 없는 아이디면 `404 USER_NOT_FOUND`를 반환합니다.

#### `GET /health`

```json
{ "status": "ok", "db": "ok", "ai_provider": "anthropic", "ai_model": "claude-opus-5-5" }
```

---

## 4. DB 구조

SQLite 파일 하나(`DATABASE_PATH`, 기본 `data/app.db`)에 테이블 2개가 있습니다. 서버가 처음 시작할 때 자동으로 만듭니다.

```mermaid
erDiagram
    users ||--o{ chat_logs : "1:N"
    users {
        INTEGER id PK
        TEXT username UK "영문/숫자/_ 3~20자"
        TEXT password_hash "pbkdf2_sha256$반복$salt$hash"
        INTEGER is_admin "0 또는 1"
        TEXT created_at "UTC ISO-8601"
    }
    chat_logs {
        INTEGER id PK
        INTEGER user_id FK "users.id"
        TEXT request_id "서버 로그와 연결"
        TEXT question
        TEXT answer "실패 시 NULL"
        TEXT status "success 또는 error"
        TEXT error_code "AI_TIMEOUT 등"
        TEXT model
        INTEGER latency_ms
        TEXT created_at "UTC ISO-8601"
    }
```

| 테이블 | 필드 | 설명 |
| --- | --- | --- |
| `users` | `id`, `username`, `password_hash`, `is_admin`, `created_at` | 비밀번호는 원문을 저장하지 않고 salt를 붙인 PBKDF2 해시만 저장 |
| `chat_logs` | `user_id`, `created_at`, `question`, `answer` | 과제의 최소 추적 필드 (사용자 식별, 생성 시각, 질문, 응답) |
| `chat_logs` | `status`, `error_code`, `latency_ms`, `model` | 실패한 요청도 기록해 원인과 지연 시간을 추적 |
| `chat_logs` | `request_id` | 서버 로그의 같은 값과 대조해 한 요청의 전체 흐름을 찾음 |

인덱스 `idx_chat_logs_user_created (user_id, created_at)`로 사용자별 조회와 최근 문맥 조회를 빠르게 합니다.

---

## 5. 실행 및 배포 방법

### 환경 변수

`.env.example`을 `.env`로 복사해 채웁니다. 실제 값은 저장소에 올리지 않습니다.

| 이름 | 필수 | 기본값 | 설명 |
| --- | --- | --- | --- |
| `SECRET_KEY` | 필수 | (없으면 실행할 때마다 임의 생성) | 세션 쿠키 서명 키 |
| `AI_PROVIDER` | 선택 | `anthropic` | `anthropic` 또는 `mock`(키 없이 데모 응답) |
| `ANTHROPIC_API_KEY` | anthropic일 때 필수 | - | Anthropic API 키 |
| `AI_MODEL` | 선택 | `claude-opus-5-5` | 모델 ID |
| `AI_EFFORT` | 선택 | `low` | `low`/`medium`/`high`/`xhigh`/`max` |
| `AI_MAX_TOKENS` | 선택 | `16000` | 응답 최대 토큰 (사고 토큰 포함) |
| `AI_TIMEOUT_SECONDS` | 선택 | `30` | AI 호출 타임아웃(초) |
| `AI_MAX_RETRIES` | 선택 | `1` | 연결 오류, 429, 5xx 자동 재시도 횟수 |
| `CONTEXT_TURNS` | 선택 | `5` | 문맥으로 보낼 최근 Q/A 수 |
| `MAX_QUESTION_CHARS` | 선택 | `2000` | 질문 최대 글자 수 |
| `ADMIN_USERNAMES` | 선택 | - | 이 아이디로 가입하면 관리자 (쉼표 구분) |
| `DATABASE_PATH` | 선택 | `data/app.db` | SQLite 파일 경로 (상대 경로는 프로젝트 루트 기준) |
| `LOG_FILE` | 선택 | `logs/app.log` | 서버 로그 파일 |
| `LOG_LEVEL` | 선택 | `INFO` | 로그 수준 |
| `COOKIE_SECURE` | 선택 | `false` | HTTPS 배포 시 `true` |

타임아웃이 일어나면 SDK는 `AI_MAX_RETRIES`만큼 다시 시도합니다. 그래서 사용자가 최대로 기다리는 시간은 `AI_TIMEOUT_SECONDS × (AI_MAX_RETRIES + 1)`이며, 기본값으로는 60초입니다.

### 로컬 실행

```bash
python3.12 -m venv .venv                       # Python 3.10 이상
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env                           # SECRET_KEY, ANTHROPIC_API_KEY 입력
.venv/bin/python -m uvicorn app.main:app --reload
# http://localhost:8000 접속
```

키 없이 화면과 흐름만 확인하려면 `.env`에서 `AI_PROVIDER=mock`으로 설정합니다. mock 모드에서는 `!timeout`이나 `!error`로 시작하는 질문을 보내 실패 처리를 확인할 수 있습니다.

### 테스트

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

### 서버 배포 (Ubuntu + systemd + nginx)

외부에서 접속할 수 있는 리눅스 서버(AWS EC2, Lightsail, GCP 등)에 배포하는 절차입니다. 보안 그룹이나 방화벽에서 80번(HTTPS를 쓰면 443번) 포트를 열어 둡니다.

```bash
# 1) 서버 준비
sudo apt update && sudo apt install -y python3 python3-venv nginx git
git clone https://github.com/<org>/<repo>.git ~/chatbot && cd ~/chatbot
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# 2) 환경 변수
cp .env.example .env && chmod 600 .env && nano .env    # SECRET_KEY, ANTHROPIC_API_KEY, COOKIE_SECURE 등

# 3) 서비스 등록 (User, 경로가 다르면 파일을 고친다)
sudo cp deploy/chatbot.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now chatbot
sudo systemctl status chatbot

# 4) nginx 연결
sudo cp deploy/nginx.conf /etc/nginx/sites-available/chatbot
sudo ln -sf /etc/nginx/sites-available/chatbot /etc/nginx/sites-enabled/chatbot
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx

# 5) 확인
curl http://<서버 공인 IP>/health
```

코드 업데이트: `git pull && .venv/bin/pip install -r requirements.txt && sudo systemctl restart chatbot`

### Docker로 실행

```bash
docker build -t ai-chatbot .
docker run -d --name chatbot -p 80:8000 --env-file .env -v chatbot-data:/data ai-chatbot
```

DB와 로그는 `chatbot-data` 볼륨(`/data`)에 남습니다. Render, Railway 같은 PaaS에 올릴 때도 이 Dockerfile을 쓸 수 있습니다. 다만 디스크가 휘발성인 무료 플랜에서는 재시작할 때 SQLite 데이터가 사라지므로, 영구 디스크를 붙여 `DATABASE_PATH`를 그 위치로 지정해야 합니다.

---

## 6. 운영: 로그, 예외 처리, 입력 검증

### 서버 로그

로그는 콘솔과 `LOG_FILE`에 `시각 수준 이벤트 key=value` 형식으로 남습니다. 한 요청의 이벤트는 모두 같은 `request_id`를 가지며, DB의 `chat_logs.request_id`와 대조할 수 있습니다.

```text
2026-11-14 13:01:49 INFO  request_received user_id=1 path=/api/chat request_id=6c746169d2a0 question_chars=9
2026-11-14 13:01:49 INFO  ai_call_start user_id=1 request_id=6c746169d2a0 model=claude-opus-5-5 context_turns=0
2026-11-14 13:01:51 INFO  ai_call_success user_id=1 request_id=6c746169d2a0 model=claude-opus-5-5 latency_ms=2140 answer_chars=412 truncated=False
2026-11-14 13:01:51 INFO  db_save_success user_id=1 chat_id=1 request_id=6c746169d2a0 status=success
2026-11-14 13:02:30 WARNING ai_call_failure user_id=1 request_id=ae4ad8d20b5f error_code=AI_TIMEOUT latency_ms=60021 detail="Request timed out."
2026-11-14 13:02:30 INFO  db_save_success user_id=1 chat_id=3 request_id=ae4ad8d20b5f status=error
```

| 이벤트 | 남는 시점 |
| --- | --- |
| `request_received` | `/api/chat` 요청을 받았을 때 |
| `ai_call_start` / `ai_call_success` / `ai_call_failure` | AI 호출 시작 / 성공(지연 시간) / 실패(오류 코드, 원인) |
| `db_save_success` / `db_save_failure` | 대화 로그 저장 성공 / 실패 |
| `validation_failed` | 입력 검증 실패 |
| `signup_*`, `login_*`, `logout` | 인증 이벤트 (비밀번호는 기록하지 않음) |
| `http_request` | 모든 요청의 메서드, 경로, 상태 코드, 처리 시간 |

특정 요청 추적: `grep ae4ad8d20b5f logs/app.log`

### AI 실패와 타임아웃 처리

- Anthropic 클라이언트에 `timeout=AI_TIMEOUT_SECONDS`를 설정합니다.
- SDK 예외를 종류별로 받아 [오류 코드 표](#post-apichat)의 코드와 안내 문구로 바꿉니다. 예외가 라우터 밖으로 나가지 않으므로 서버 프로세스는 계속 동작합니다.
- 예상하지 못한 예외도 `AI_INTERNAL`로 처리하고 스택 트레이스를 로그에 남깁니다.
- 실패한 요청도 `status=error`로 DB에 저장해 사용자별 실패 이력을 확인할 수 있습니다.

### 입력 검증

| 대상 | 규칙 | 위치 |
| --- | --- | --- |
| 질문 | 앞뒤 공백 제거 후 빈 값 차단, 최대 2000자 | 서버 [schemas.py](app/schemas.py), [api.py](app/routes/api.py) + 화면 [chat.js](app/static/chat.js) |
| 아이디 | 영문, 숫자, `_` 3~20자, 중복 불가 | [schemas.py](app/schemas.py), DB `UNIQUE` |
| 비밀번호 | 8~64자, 확인 입력 일치 | [schemas.py](app/schemas.py), [pages.py](app/routes/pages.py) |
| 조회 쿼리 | `limit` 1~200, `status`는 `success`/`error` | [api.py](app/routes/api.py) |

응답 텍스트는 화면에 `textContent`로 넣어 AI 응답이나 사용자 입력에 섞인 HTML이 실행되지 않게 합니다.

---

## 7. DB 확인 가이드

평가자는 아래 세 방법 중 편한 것으로 저장된 로그를 확인할 수 있습니다.

### 방법 1. 로그 조회 API

```bash
curl -b cookies.txt "$BASE/api/me/chats?limit=5"                     # 내 로그
curl -b admin_cookies.txt "$BASE/api/admin/chats?username=alice"      # 관리자: 특정 사용자
curl -b admin_cookies.txt "$BASE/api/admin/users"                     # 관리자: 사용자별 통계
```

### 방법 2. 관리자 화면

`ADMIN_USERNAMES`에 넣은 아이디(예: `admin`)로 가입하고 `/admin`에 접속합니다. 사용자별 대화 수와 오류 수, 사용자와 상태로 거른 대화 로그를 볼 수 있습니다.

### 방법 3. SQL 또는 스크립트

```bash
sqlite3 data/app.db < scripts/check_logs.sql             # 행 수, 사용자별 통계, 최근 20건, 오류 코드별 건수
.venv/bin/python scripts/check_logs.py --user alice      # sqlite3 CLI 없이 조회
.venv/bin/python scripts/check_logs.py --status error
.venv/bin/python scripts/check_logs.py --request-id ae4ad8d20b5f
```

---

## 8. 민감정보 관리

- API 키와 `SECRET_KEY`는 코드와 문서에 쓰지 않고 환경 변수(`.env`)로만 읽습니다([app/config.py](app/config.py)).
- `.env`, DB 파일(`data/`), 로그(`logs/`)는 [.gitignore](.gitignore)로 저장소에서 제외합니다. 키 이름만 담은 [.env.example](.env.example)을 제공합니다.
- 서버의 `.env`는 `chmod 600`으로 소유자만 읽을 수 있게 합니다.
- 비밀번호는 PBKDF2-SHA256(24만 회, 사용자별 salt)으로 해시해 저장하고, 로그에 비밀번호나 API 키를 남기지 않습니다.
- AI 호출은 서버에서만 하며, 브라우저로 보내는 응답에는 키가 포함되지 않습니다.

---

## 9. 팀 구성 및 역할

> **작성 필요**: 실제 팀원 이름과 GitHub 아이디, 담당 PR을 채워 넣으세요. 이 표는 Git 커밋과 PR 기록과 맞아야 합니다.

| 이름 (GitHub) | 역할 | 담당 영역 (주요 파일) | 개인별 작업 요약 |
| --- | --- | --- | --- |
| 이름 (@id) | 팀장, AI 연동 | [app/ai.py](app/ai.py), [app/routes/api.py](app/routes/api.py) `/api/chat` | 질문/응답 파이프라인, 문맥 유지, 타임아웃과 오류 처리 |
| 이름 (@id) | 인증, 보안 | [app/auth.py](app/auth.py), [app/routes/pages.py](app/routes/pages.py) | 회원가입/로그인, 세션, 접근 제어, 비밀번호 해시 |
| 이름 (@id) | DB, 로그 조회 | [app/db.py](app/db.py), [scripts/](scripts/), `/api/me/chats`, `/api/admin/*` | 스키마 설계, 로그 저장/조회 API, 관리자 화면, 확인 스크립트 |
| 이름 (@id) | 프론트엔드 | [app/templates/](app/templates/), [app/static/](app/static/) | 채팅 화면, 입력 검증과 오류 표시, 반응형 스타일 |
| 이름 (@id) | 배포, 문서 | [deploy/](deploy/), [Dockerfile](Dockerfile), [.github/](.github/), README | 서버 구성, nginx/systemd, CI, 기술 문서 |

팀원 수에 맞게 행을 합치거나 나눕니다. 팀원별 커밋 수는 `git shortlog -sn --no-merges`로 확인합니다.

---

## 10. 협업 방식

자세한 규칙은 [docs/COLLABORATION.md](docs/COLLABORATION.md)를 봅니다.

- **브랜치**: `main`(배포) ← `develop`(통합) ← `feature/<기능>`, `fix/<버그>`
- **PR**: 기능 브랜치에서 `develop`으로 PR을 열고, 리뷰 1명 승인과 CI(`pytest`) 통과 후 머지합니다. 배포할 때는 `develop` → `main` PR을 엽니다.
- **커밋 메시지**: `feat: ...`, `fix: ...`, `docs: ...`, `test: ...`, `refactor: ...`
- **템플릿**: [.github/pull_request_template.md](.github/pull_request_template.md), CI: [.github/workflows/test.yml](.github/workflows/test.yml)
