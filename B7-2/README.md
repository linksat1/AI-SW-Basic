# AI 챗봇 서비스 v2

로그인한 사용자가 주제별 대화 세션으로 AI와 대화하고, 유용했던 결과를 게시판에 공유하는 풀스택 웹 애플리케이션입니다. Project A(B7-1)의 챗봇 MVP를 JWT 인증, 사용자별 대화 세션, 게시판 CRUD, RESTful API로 고도화했습니다.

| 항목 | 내용 |
| --- | --- |
| 배포 URL | `http://<배포 주소>` (배포 후 채워 넣기) |
| GitHub | `https://github.com/<org>/<repo>` (저장소 생성 후 채워 넣기) |
| 기술 문서 | [ERD](docs/ERD.md) · [API 명세서](docs/API.md) · [시스템 아키텍처](docs/ARCHITECTURE.md) · [협업 규칙](docs/COLLABORATION.md) · [B7-1 비교](docs/B7-1_비교.md) |
| 테스트 | `pytest` 20개 (AI는 mock, 외부 네트워크 불필요) |

## 서비스 소개

**대상**: 공부나 업무 중 질문이 생기는 학습자와 주니어 개발자

| 기능 | 로그인 전 | 로그인 후 |
| --- | --- | --- |
| 회원가입, 로그인 | 가능 | - |
| AI 채팅 | 접근 불가 (로그인 화면으로 이동) | 대화 세션 생성, 목록, 이름 변경, 삭제, 메시지 주고받기 |
| 게시판 | 목록, 상세 조회 | 글 작성, **본인 글만** 수정·삭제 |
| 상단 메뉴 | 게시판, 로그인, 회원가입 | AI 채팅, 게시판, 닉네임, 로그아웃 |

**서비스 흐름**

1. 회원가입: 이메일, 비밀번호, 닉네임 입력 → 자동 로그인
2. 로그인: JWT 발급 → 메뉴가 로그인 상태로 바뀜
3. AI 채팅: 새 대화 → 메시지 주고받기 → 세션별로 대화 저장 (같은 세션의 최근 10개 Q/A를 기억)
4. 게시판: 글 작성 → 목록에서 확인 → 수정, 삭제
5. 다른 기기나 브라우저에서 배포 URL로 접속해도 같은 계정으로 같은 데이터 이용

**데이터 소유권**: 대화 세션은 본인만 볼 수 있습니다. 다른 사람의 세션 id로 요청하면 `404`를 반환해 세션이 있는지조차 알 수 없게 합니다. 다른 사람의 게시글 수정이나 삭제는 `403`입니다.

## 기술 스택

| 영역 | 기술 |
| --- | --- |
| 백엔드 | Python 3.12 (3.10 이상), FastAPI 0.162, uvicorn, Pydantic |
| 인증 | PyJWT (HS256 Bearer 토큰), PBKDF2-SHA256 비밀번호 해시 |
| 데이터베이스 | SQLite (표준 라이브러리 `sqlite3`) |
| AI | Anthropic Python SDK 2.8, 기본 모델 `claude-opus-5-5` |
| 프론트엔드 | HTML, CSS, 바닐라 JavaScript (빌드 없음, REST API로만 통신) |
| 배포 | Ubuntu VM (AWS EC2/Lightsail 등), nginx, systemd 또는 Docker |
| 테스트·CI | pytest, GitHub Actions |

## 로컬 실행 방법

```bash
git clone https://github.com/<org>/<repo>.git && cd <repo>
python3.12 -m venv .venv                         # Python 3.10 이상
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env                             # 아래 "환경변수 설정" 참고
.venv/bin/python -m uvicorn app.main:app --reload
```

- 화면: http://localhost:8000
- API 문서(Swagger UI): http://localhost:8000/docs
- API 키 없이 확인: `.env`에서 `AI_PROVIDER=mock`. mock 모드에서는 `!timeout`으로 시작하는 메시지로 AI 타임아웃 처리를 볼 수 있습니다.

테스트

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

## 환경변수 설정

`.env.example`을 `.env`로 복사해 값을 채웁니다. `.env`는 `.gitignore`에 들어 있어 저장소에 올라가지 않습니다.

| 이름 | 필수 | 기본값 | 설명 |
| --- | --- | --- | --- |
| `JWT_SECRET` | 필수 | (없으면 실행할 때마다 임의 생성, 재시작 시 모든 로그인 해제) | JWT 서명 키, 32자 이상 |
| `JWT_EXPIRE_MINUTES` | 선택 | `60` | 토큰 유효 시간(분) |
| `AI_PROVIDER` | 선택 | `anthropic` | `anthropic` 또는 `mock` |
| `ANTHROPIC_API_KEY` | anthropic일 때 필수 | - | Anthropic API 키 |
| `AI_MODEL` | 선택 | `claude-opus-5-5` | 모델 ID |
| `AI_EFFORT` | 선택 | `low` | `low`/`medium`/`high`/`xhigh`/`max` |
| `AI_MAX_TOKENS` | 선택 | `16000` | 응답 최대 토큰 |
| `AI_TIMEOUT_SECONDS` | 선택 | `30` | AI 호출 타임아웃(초) |
| `AI_MAX_RETRIES` | 선택 | `1` | 네트워크 오류, 429, 5xx 재시도 횟수 |
| `CONTEXT_TURNS` | 선택 | `10` | 같은 세션에서 문맥으로 보낼 최근 Q/A 수 |
| `MAX_MESSAGE_CHARS` | 선택 | `2000` | 메시지 최대 글자 수 |
| `DATABASE_PATH` | 선택 | `data/app.db` | SQLite 파일 (상대 경로는 프로젝트 루트 기준) |
| `LOG_FILE` / `LOG_LEVEL` | 선택 | `logs/app.log` / `INFO` | 서버 로그 |
| `CORS_ORIGINS` | 선택 | (비움) | 프론트엔드를 다른 도메인에서 띄울 때만 |

`JWT_SECRET` 생성: `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`

## 프로젝트 구조

```text
.
├── app/
│   ├── main.py            # 앱 생성, 라우터 연결, 공통 오류 형식, 접근 로그, 프론트엔드 제공
│   ├── config.py          # 환경 변수 → 설정
│   ├── security.py        # 비밀번호 해시, JWT 발급/검증
│   ├── deps.py            # 인증 의존성: Bearer 토큰 → 현재 사용자
│   ├── db.py              # SQLite 스키마, 소유자 조건 쿼리, 트랜잭션
│   ├── schemas.py         # 요청/응답 모델, 입력 검증
│   ├── ai.py              # Anthropic API 호출, 타임아웃, 오류 코드 변환, mock
│   ├── logging_conf.py    # event key=value 로그
│   ├── errors.py          # 공통 오류(AppError)
│   ├── routers/
│   │   ├── auth.py        # /api/auth/*, /api/users/me
│   │   ├── chat.py        # /api/chat/sessions/*
│   │   └── posts.py       # /api/posts/*
│   └── static/            # 프론트엔드: index.html, app.js, style.css
├── tests/                 # pytest: 인증, 채팅, 게시판
├── docs/                  # ERD, API 명세서, 아키텍처, 협업 규칙, B7-1 비교
├── deploy/                # nginx.conf, chatbot.service (systemd)
├── scripts/check_db.sql   # DB 확인용 SQL
├── .github/               # PR 템플릿, CI (pytest)
├── Dockerfile
├── .env.example
└── requirements.txt / requirements-dev.txt
```

## 클라우드 배포

AWS Lightsail이나 EC2의 Ubuntu 인스턴스 1대에 배포하는 절차입니다. 다른 클라우드도 같은 방식입니다. 구성도는 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)에 있습니다.

1. **인스턴스 생성**: Ubuntu 24.04, 가장 작은 사양(1GB RAM)으로 충분합니다. 방화벽(보안 그룹)에서 22(내 IP만), 80, 443을 엽니다. 고정 IP(Elastic IP / Static IP)를 붙이면 재시작해도 주소가 바뀌지 않습니다.
2. **설치와 실행**

   ```bash
   sudo apt update && sudo apt install -y python3 python3-venv nginx git
   git clone https://github.com/<org>/<repo>.git ~/chatbot && cd ~/chatbot
   python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   cp .env.example .env && chmod 600 .env && nano .env     # JWT_SECRET, ANTHROPIC_API_KEY

   sudo cp deploy/chatbot.service /etc/systemd/system/     # User, 경로가 다르면 파일 수정
   sudo systemctl daemon-reload && sudo systemctl enable --now chatbot

   sudo cp deploy/nginx.conf /etc/nginx/sites-available/chatbot
   sudo ln -sf /etc/nginx/sites-available/chatbot /etc/nginx/sites-enabled/chatbot
   sudo rm -f /etc/nginx/sites-enabled/default && sudo nginx -t && sudo systemctl reload nginx
   ```

3. **확인**: 다른 기기에서 `http://<고정 IP>/`에 접속해 회원가입 → 채팅 → 게시판을 진행합니다. `curl http://<고정 IP>/health`
4. **(선택) HTTPS**: 도메인을 고정 IP에 연결한 뒤 `sudo apt install -y certbot python3-certbot-nginx && sudo certbot --nginx -d <도메인>`
5. **업데이트**: `git pull && .venv/bin/pip install -r requirements.txt && sudo systemctl restart chatbot`

Docker를 쓰려면: `docker build -t ai-chatbot . && docker run -d -p 80:8000 --env-file .env -v chatbot-data:/data ai-chatbot`

### 리소스 정리 (실습 종료 후)

비용이 계속 나가지 않도록 아래를 삭제합니다.

- [ ] 인스턴스 (EC2/Lightsail)
- [ ] 고정 IP: 인스턴스에 연결되지 않은 고정 IP도 요금이 나옵니다
- [ ] 스냅샷, 남은 디스크(EBS 볼륨)
- [ ] 도메인 DNS 레코드, Anthropic API 키(콘솔에서 폐기)

## 보안과 비밀 관리

- API 키와 `JWT_SECRET`은 코드에 쓰지 않고 `.env`(환경 변수)로만 읽습니다. 저장소에는 키 이름만 담은 `.env.example`이 있습니다.
- `.env`, `data/`, `logs/`는 `.gitignore`로 제외합니다.
- 비밀번호는 PBKDF2-SHA256(24만 회, 사용자별 salt)으로 해시해 저장합니다. API 응답과 로그에는 비밀번호나 해시를 넣지 않습니다.
- JWT는 서명·만료·폐기 여부를 매 요청 검사합니다. 로그아웃하면 토큰 id(`jti`)를 폐기 목록에 넣어, 토큰이 남아 있어도 다시 쓸 수 없습니다.
- 프론트엔드는 모든 텍스트를 `textContent`로 넣어, 게시글이나 AI 응답에 섞인 HTML이 실행되지 않게 합니다.
- AI 호출은 서버에서만 하므로 API 키가 브라우저로 나가지 않습니다.

## 운영: 로그와 오류 처리

B7-1과 같은 형식으로 콘솔과 `logs/app.log`에 남습니다.

```text
INFO  request_received user_id=1 session_id=1 request_id=b4c4718a2d57 question_chars=9
INFO  ai_call_start user_id=1 request_id=b4c4718a2d57 model=claude-opus-5-5 context_turns=0
INFO  ai_call_success user_id=1 request_id=b4c4718a2d57 model=claude-opus-5-5 latency_ms=2140 answer_chars=412
INFO  db_save_success user_id=1 session_id=1 request_id=b4c4718a2d57 message_id=2
```

AI 호출이 실패하거나 시간 초과되면 서버는 계속 동작하고, `504 AI_TIMEOUT` 같은 오류와 안내 문구를 돌려줍니다. 실패한 질문은 `status=error`로 저장됩니다. DB 확인: `sqlite3 data/app.db < scripts/check_db.sql`

## 팀 구성 및 역할

> **작성 필요**: 실제 팀원 이름, GitHub 아이디, 담당 PR을 채우세요. 이 표는 Git 커밋, PR 기록과 맞아야 합니다.

| 이름 (GitHub) | 역할 | 담당 영역 (주요 파일) | 개인별 작업 요약 |
| --- | --- | --- | --- |
| 이름 (@id) | 팀장, 인증 | [security.py](app/security.py), [deps.py](app/deps.py), [routers/auth.py](app/routers/auth.py) | JWT 발급·검증, 로그아웃 토큰 폐기, 비밀번호 해시 |
| 이름 (@id) | AI 채팅 | [ai.py](app/ai.py), [routers/chat.py](app/routers/chat.py) | 대화 세션 API, 문맥 구성, AI 오류 처리 |
| 이름 (@id) | 게시판, DB | [routers/posts.py](app/routers/posts.py), [db.py](app/db.py), [docs/ERD.md](docs/ERD.md) | 게시판 CRUD, 작성자 권한, 스키마와 무결성 |
| 이름 (@id) | 프론트엔드 | [app/static/](app/static/) | 로그인 전/후 화면, 채팅·게시판 화면, API 연동 |
| 이름 (@id) | 배포, 문서 | [deploy/](deploy/), [Dockerfile](Dockerfile), [docs/API.md](docs/API.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | 클라우드 배포, CI, API 명세서, 아키텍처 다이어그램 |

팀원별 커밋 수 확인: `git shortlog -sn --no-merges`

## 협업 방식

- **브랜치**: `feature/<기능>` → `develop` → `main`. 기능마다 브랜치를 만들고 PR로 `develop`에 병합, 배포할 때 `develop` → `main` PR
- **main 보호**: 직접 push 금지, PR + 리뷰 1명 + CI(`pytest`) 통과 후에만 병합
- **커밋 메시지**: `feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`

자세한 내용은 [docs/COLLABORATION.md](docs/COLLABORATION.md)에 있습니다.
