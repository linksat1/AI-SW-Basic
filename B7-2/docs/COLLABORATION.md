# 협업 규칙

과제 요구: **feature → develop → main** 브랜치 전략, 기능 단위 브랜치와 PR 병합 이력, **main 직접 push 금지**, 팀원별 유의미한 커밋 10회 이상. 아래 "GitHub 저장소 설정"의 브랜치 보호 규칙을 켜면 main 직접 push가 서버에서 막힙니다.

## 브랜치 전략

```mermaid
gitGraph
    commit id: "init"
    branch develop
    checkout develop
    branch feature/jwt-auth
    commit id: "feat: JWT 발급"
    commit id: "feat: 토큰 폐기"
    checkout develop
    merge feature/jwt-auth id: "PR #1"
    branch feature/board
    commit id: "feat: 게시판 CRUD"
    commit id: "feat: 작성자 권한 검사"
    checkout develop
    merge feature/board id: "PR #2"
    checkout main
    merge develop id: "PR #3 release v1.0"
```

| 브랜치 | 용도 | 직접 push |
| --- | --- | --- |
| `main` | 배포 중인 코드. 서버는 이 브랜치를 받는다 | 금지 (PR만) |
| `develop` | 기능을 합쳐 확인하는 통합 브랜치 | 금지 (PR만) |
| `feature/<기능>` | 기능 하나 (예: `feature/chat-ui`) | 담당자 |
| `fix/<버그>` | 버그 수정 (예: `fix/timeout-message`) | 담당자 |
| `docs/<주제>` | 문서만 바꿀 때 | 담당자 |

## 작업 흐름

```bash
# 1) 최신 develop 에서 작업 브랜치 만들기
git switch develop && git pull
git switch -c feature/chat-ui

# 2) 작게 나눠 커밋 (기능 하나, 수정 하나 단위)
git add app/static/chat.js
git commit -m "feat: 채팅 입력 글자 수 표시"

# 3) push 후 GitHub 에서 develop 으로 PR 생성
git push -u origin feature/chat-ui
gh pr create --base develop --title "feat: 채팅 화면 입력 검증" --fill

# 4) 리뷰 반영 → 승인 + CI 통과 → "Squash" 대신 "Create a merge commit" 으로 머지
#    (merge commit 이 남아야 PR 기반 머지 기록과 개인 커밋이 모두 보인다)
```

배포할 때는 `develop` → `main` PR을 열고, 머지 후 서버에서 `git pull && sudo systemctl restart chatbot`을 실행합니다.

## 커밋 메시지

`<type>: <무엇을 했는지>` 형식으로, 한 커밋에는 한 가지 변경만 담습니다.

| type | 사용 |
| --- | --- |
| `feat` | 기능 추가 |
| `fix` | 버그 수정 |
| `refactor` | 동작 변화 없는 구조 개선 |
| `test` | 테스트 추가, 수정 |
| `docs` | 문서 |
| `chore` | 설정, 의존성, 배포 스크립트 |

"유의미한 커밋"은 실제 기능, 테스트, 문서 변경을 담은 커밋입니다. 오타 하나, 공백만 바꾼 커밋은 세지 않는다고 생각하고 작업 단위를 나눕니다.

## PR 규칙

- PR 하나는 기능 하나. 리뷰어가 15분 안에 읽을 수 있는 크기로 합니다.
- [PR 템플릿](../.github/pull_request_template.md)의 확인 방법과 체크리스트를 채웁니다.
- 리뷰어 1명 이상 승인, CI(`pytest`) 통과 후 머지합니다.
- API, DB, 환경 변수가 바뀌면 같은 PR에서 README를 고칩니다.

## GitHub 저장소 설정

Settings → Branches → Add branch ruleset에서 `main`, `develop`에 아래를 켭니다.

- Require a pull request before merging (Required approvals: 1)
- Require status checks to pass: `pytest`
- Block force pushes

## 이력 확인 명령

평가 전에 아래 명령으로 문서와 Git 이력이 맞는지 확인합니다.

```bash
git shortlog -sn --no-merges                 # 팀원별 커밋 수 (각 10회 이상)
git log --merges --oneline                   # PR 머지 기록
git branch -a                                # 작업 브랜치 흔적
gh pr list --state merged --limit 50         # 머지된 PR 목록
```
