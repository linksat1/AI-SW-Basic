# 시스템 아키텍처

FastAPI 서버 하나가 정적 프론트엔드(HTML/JS)와 REST API를 함께 제공합니다. 클라우드 VM의 nginx가 외부 요청을 받아 서버로 넘깁니다. 데이터는 같은 VM의 SQLite 파일에 저장되고, AI 응답은 서버가 Anthropic API를 HTTPS로 호출해 받아 옵니다.

## 구성도

```mermaid
flowchart LR
    subgraph Client["사용자 기기"]
        B["브라우저<br/>index.html + app.js<br/>(JWT: localStorage)"]
    end

    subgraph Cloud["클라우드 VM (예: AWS EC2 / Lightsail, Ubuntu)"]
        direction LR
        N["nginx :80/:443<br/>리버스 프록시, TLS"]
        subgraph App["uvicorn :8000 (systemd)"]
            direction TB
            S["정적 파일<br/>/ , /static"]
            R["FastAPI 라우터<br/>auth · chat · posts"]
            D["인증 의존성<br/>JWT 검증, 소유권 확인"]
            AIc["AI 클라이언트<br/>timeout 30s"]
        end
        DB[("SQLite<br/>data/app.db")]
        LOG["logs/app.log"]
    end

    API["Anthropic API<br/>Claude"]

    B -- "HTTPS: GET / (화면)" --> N
    B -- "HTTPS: REST JSON<br/>Authorization: Bearer" --> N
    N --> S
    N --> R
    R --> D
    R -- "SQL" --> DB
    R --> AIc
    AIc -- "HTTPS Messages API<br/>API 키는 서버 환경 변수" --> API
    R -. "이벤트 로그" .-> LOG
```

## 컴포넌트 역할

| 컴포넌트 | 위치 | 역할 |
| --- | --- | --- |
| 프론트엔드 | [app/static/](../app/static/) | 해시 라우팅 단일 페이지 앱. 로그인 전/후 메뉴와 화면 전환. 모든 데이터는 `fetch`로 REST API 호출 |
| nginx | [deploy/nginx.conf](../deploy/nginx.conf) | 80/443 포트 수신, uvicorn으로 전달, HTTPS 종료, AI 대기 시간을 고려한 `proxy_read_timeout` |
| uvicorn + systemd | [deploy/chatbot.service](../deploy/chatbot.service) | ASGI 서버 실행, 장애 시 자동 재시작, `.env` 주입 |
| 라우터 | [app/routers/](../app/routers/) | `auth`: 가입·로그인·로그아웃, `chat`: 세션·메시지, `posts`: 게시판 CRUD |
| 인증 의존성 | [app/deps.py](../app/deps.py), [app/security.py](../app/security.py) | Bearer 토큰 서명·만료·폐기 여부 검사, 현재 사용자 주입 |
| DB 계층 | [app/db.py](../app/db.py) | 스키마 생성, FK 강제, 소유자 조건이 들어간 쿼리, 트랜잭션 |
| AI 클라이언트 | [app/ai.py](../app/ai.py) | 문맥 메시지 구성, 타임아웃, SDK 예외를 서비스 오류 코드로 변환 |
| 로그 | [app/logging_conf.py](../app/logging_conf.py) | `event key=value` 형식으로 콘솔과 파일에 기록 |

## 통신 흐름

### 로그인과 인증된 요청

```mermaid
sequenceDiagram
    autonumber
    participant B as 브라우저
    participant A as FastAPI
    participant D as SQLite
    B->>A: POST /api/auth/login {email, password}
    A->>D: SELECT users WHERE email
    A->>A: PBKDF2 비밀번호 검증
    A-->>B: 200 {access_token(JWT), user}
    B->>B: localStorage 에 토큰 저장, 메뉴를 로그인 상태로 변경
    B->>A: GET /api/chat/sessions<br/>Authorization: Bearer JWT
    A->>A: 서명·만료 검사 (HS256, JWT_SECRET)
    A->>D: revoked_tokens 에 jti 있는지 확인
    A->>D: SELECT chat_sessions WHERE user_id = sub
    A-->>B: 200 [내 세션만]
```

### 메시지 전송과 AI 응답

```mermaid
sequenceDiagram
    autonumber
    participant B as 브라우저
    participant A as FastAPI
    participant D as SQLite
    participant C as Anthropic API
    B->>A: POST /api/chat/sessions/{id}/messages {content}
    A->>D: 세션 조회 (id AND user_id) — 남의 세션이면 404
    A->>D: 같은 세션의 최근 성공 Q/A 10개
    A->>C: system + 이전 Q/A + 이번 질문 (timeout 30s)
    alt 응답 성공
        C-->>A: 답변
        A->>D: BEGIN: 질문 + 답변 INSERT, 세션 updated_at 갱신, COMMIT
        A-->>B: 201 {user_message, assistant_message, session}
    else 타임아웃 / API 오류
        C--xA: 예외
        A->>D: 질문을 status=error 로 INSERT
        A-->>B: 504/503/502 {error: {code, message}}
    end
```

## 설계 결정

| 결정 | 이유 |
| --- | --- |
| 프론트엔드를 FastAPI가 같은 도메인에서 제공 | 서버 1대, 배포 1회로 끝나고 CORS 설정이 필요 없음. 프론트를 분리하려면 `CORS_ORIGINS`만 설정 |
| 빌드 없는 바닐라 JS | Python 개발 환경만으로 실행 가능. 화면도 REST API만 사용하므로 나중에 React로 바꿔도 백엔드는 그대로 |
| JWT(Bearer) 인증 | 서버가 세션 상태를 보관하지 않아도 되는 표준 방식. 로그아웃은 `jti` 폐기 목록으로 처리 |
| 다른 사람 세션은 404 | 존재 여부도 숨김 (과제는 403 또는 404 허용) |
| 다른 사람 게시글 수정은 403 | 게시글은 공개 자원이라 존재를 숨길 필요가 없고, "권한 없음"이 더 정확한 의미 |
| 게시글 조회는 비로그인 허용 | 기능 요구사항 "목록/상세 조회는 전체 사용자 조회 가능". 작성/수정/삭제만 인증 |
| SQLite | 과제 권장. 동시 사용자가 적은 실습 규모에 충분. 사용자가 늘면 PostgreSQL로 바꿀 수 있도록 SQL을 [db.py](../app/db.py) 한곳에 모음 |
| AI 호출은 서버에서만 | API 키를 브라우저에 노출하지 않음 |

## 클라우드 배포 구성

| 항목 | 구성 |
| --- | --- |
| 서버 | Ubuntu 22.04/24.04 VM 1대 (예: AWS Lightsail 1GB, EC2 t3.micro) |
| 공개 포트 | 22(SSH, 내 IP만), 80, 443 |
| 프로세스 | systemd `chatbot.service` → uvicorn 127.0.0.1:8000 |
| 외부 노출 | nginx가 80/443을 받아 8000으로 전달. 도메인이 있으면 certbot으로 HTTPS |
| 데이터 | VM 디스크의 `data/app.db`, `logs/app.log` |
| 비밀 | 서버의 `.env` (`chmod 600`), 저장소에는 `.env.example`만 |

실습이 끝나면 비용이 계속 나가지 않도록 인스턴스, 고정 IP, 스냅샷을 삭제합니다(README의 "리소스 정리" 참고).
