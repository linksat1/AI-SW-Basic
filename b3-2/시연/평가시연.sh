#!/usr/bin/env bash
# 평가질문지 18문항을 CLI로 순서대로 시연한다.
#
# 사용: (b3-2 폴더에서)  bash 시연/평가시연.sh
#   AUTO=1 bash 시연/평가시연.sh     # Enter 없이 끝까지 진행
#   PY=/path/to/python bash 시연/평가시연.sh
#
# - 시연은 임시 Git 저장소에서 진행하므로 이 저장소는 바뀌지 않는다.
# - AI_API_KEY(또는 ANTHROPIC_API_KEY)가 있으면 실제 API를 호출한다(약 6~8회).
#   없으면 --mock으로 대신하고, 실제 API가 필요한 Q6은 안내만 한다.
set -u

HERE="$(cd "$(dirname "$0")/.." && pwd)"
TOOL="$HERE/main.py"
if [ -z "${PY:-}" ]; then
  if [ -x "$HERE/.venv/bin/python" ]; then PY="$HERE/.venv/bin/python"; else PY=python3; fi
fi
AUTO="${AUTO:-0}"
LIVE=0
if [ -n "${AI_API_KEY:-}${ANTHROPIC_API_KEY:-}" ]; then LIVE=1; fi
MODE=(); [ "$LIVE" = 1 ] || MODE=(--mock)
OUT="$(mktemp -d)"

B=$'\033[1m'; C=$'\033[36m'; Y=$'\033[33m'; G=$'\033[32m'; N=$'\033[0m'

step() {  # step <번호> <질문>
  echo
  echo "${B}${C}==================================================================${N}"
  echo "${B}${C}[$1] $2${N}"
  echo "${B}${C}==================================================================${N}"
}
say() { echo "${Y}  ▶ $*${N}"; }
show() { echo "${G}\$ $*${N}"; }
pause() {
  if [ "$AUTO" != 1 ]; then read -r -p "  (Enter: 다음) " _ < /dev/tty; fi
}
run() { show "$*"; "$@"; echo "  (exit code: $?)"; }
tool() { show "python main.py $*"; "$PY" "$TOOL" "$@"; echo "  (exit code: $?)"; }
tool_quiet() { "$PY" "$TOOL" "$@" > "$OUT/last.txt" 2>&1; cat "$OUT/last.txt"; }

# ---------------------------------------------------------------- 0. 처음 구동
step 0 "처음 구동: 환경 확인과 도움말"
say "Python 버전과 AI 라이브러리를 확인합니다."
run "$PY" --version
run "$PY" -c "import anthropic; print('anthropic', anthropic.__version__)"
say "명령은 3개입니다: describe(코드 설명), commit(커밋 메시지), pr(PR 초안)"
run "$PY" "$TOOL" --help
say "자동 테스트로 설치가 잘 됐는지 확인합니다."
(cd "$HERE" && "$PY" -B -m unittest discover -s tests 2>&1 | grep -E "^Ran|^OK|FAILED")
if [ "$LIVE" = 1 ]; then say "API Key가 설정되어 있어 실제 AI를 호출합니다."
else say "API Key가 없어 --mock(가짜 답)으로 시연합니다. 실제 시연 전 'read -s AI_API_KEY && export AI_API_KEY'를 실행하세요."; fi
pause

# 시연용 임시 저장소
DEMO="$OUT/demo-repo"
mkdir -p "$DEMO" && cd "$DEMO" || exit 1
git init -q && git config user.email demo@example.com && git config user.name demo
cat > session.py <<'EOF'
def create_session(user):
    return {"user": user}
EOF
git add . && git commit -qm "Add session module"

# ---------------------------------------------------------------- Q4
step "Q4" "Git 변경 사항이 없으면 '변경 사항이 없습니다'가 출력되는가?"
say "방금 커밋만 한 깨끗한 저장소입니다."
run git status --short
tool commit "${MODE[@]}"
tool pr "${MODE[@]}"
pause

# 코드 변경 만들기 (가짜 비밀값 포함: safe-mode 시연용)
cat > session.py <<'EOF'
class SessionError(Exception):
    """세션 생성/검증 실패."""


def create_session(user):
    if not user or not user.strip():
        raise SessionError("빈 사용자")
    return {"user": user.strip(), "active": True}


def validate_session(session):
    if not session or not session.get("active"):
        raise SessionError("비활성 세션")
    return True
EOF
cat > config.py <<'EOF'
API_KEY = "sk-ant-api03-abcdefghijklmnopqrstuvwxyz0123"
ADMIN_EMAIL = "admin@example.com"
SUPPORT_PHONE = "010-1234-5678"
EOF
INTENT="로그인 세션 처리를 수정했고, 세션 검증과 예외 처리를 보완했다."

# ---------------------------------------------------------------- Q3
step "Q3" "API Key가 없으면 오류 메시지가 출력되고 종료되는가?"
say "코드를 고친 뒤, 일부러 API Key를 지운 환경에서 실행합니다."
run git status --short
show "env -u AI_API_KEY -u ANTHROPIC_API_KEY python main.py commit --intent \"...\""
env -u AI_API_KEY -u ANTHROPIC_API_KEY "$PY" "$TOOL" commit --intent "$INTENT"
echo "  (exit code: $?)  ← 1이면 오류로 종료"
pause

# ---------------------------------------------------------------- Q1
step "Q1" "프로젝트 루트에서 커밋 메시지 생성 명령 실행 시 커밋 메시지가 출력되는가?"
say "저장소 맨 위 폴더(루트)에서 commit 명령을 실행합니다."
run pwd
tool commit --safe-mode --intent "$INTENT" "${MODE[@]}"
say "루트가 아닌 하위 폴더에서 실행하면 막힙니다."
mkdir -p sub && (cd sub && show "cd sub && python main.py commit" && "$PY" "$TOOL" commit "${MODE[@]}"; echo "  (exit code: $?)")
pause

# ---------------------------------------------------------------- Q2, Q5
step "Q2 · Q5" "PR 명령: 제목과 본문 초안 + Why/What/How to Test 구조, 섹션마다 불릿"
tool pr --safe-mode --intent "$INTENT" "${MODE[@]}" | tee "$OUT/pr_default.txt"
say "섹션 헤더와 불릿을 확인합니다."
grep -nE '^## |^- ' "$OUT/pr_default.txt" | head -20
pause

# ---------------------------------------------------------------- Q6, Q12, Q13
step "Q6 · Q12 · Q13" "-max-tokens / -temperature 를 바꾸면 결과가 달라지는가?"
if [ "$LIVE" = 1 ]; then
  say "① 기본값(max-tokens 16000) vs ② 아주 작은 값(max-tokens 400)"
  tool pr --safe-mode --intent "$INTENT" -max-tokens 16000 > "$OUT/pr_16000.txt" 2>&1; tail -n +1 "$OUT/pr_16000.txt" | grep -E "응답 수신|WARN|FAIL|OK|호출 횟수"
  tool pr --safe-mode --intent "$INTENT" -max-tokens 400 > "$OUT/pr_400.txt" 2>&1; grep -E "응답 수신|WARN|FAIL|OK|보정|호출 횟수" "$OUT/pr_400.txt"
  say "본문 길이 비교 (PR Body 구획의 글자 수)"
  for f in pr_16000 pr_400; do
    n=$(awk '/^--- PR Body ---/{on=1;next}/^----------------------$/{on=0}on' "$OUT/$f.txt" | wc -m | tr -d ' ')
    echo "    $f: 본문 ${n}자"
  done
  say "③ 디테일은 effort로 조절합니다: low vs high"
  tool pr --safe-mode --intent "$INTENT" -effort high > "$OUT/pr_high.txt" 2>&1; grep -E "응답 수신|OK|호출 횟수" "$OUT/pr_high.txt"
  for f in pr_16000 pr_high; do
    n=$(awk '/^--- PR Body ---/{on=1;next}/^----------------------$/{on=0}on' "$OUT/$f.txt" | wc -m | tr -d ' ')
    echo "    $f: 본문 ${n}자"
  done
  say "④ temperature를 보내면? (현재 API 버전은 모든 모델에서 거부)"
  tool pr --safe-mode --intent "$INTENT" -temperature 0.2
  echo "  결과 파일: $OUT"
else
  say "실제 API가 필요합니다. API Key를 설정한 뒤 다시 실행하면 아래를 비교합니다."
  say "  -max-tokens 16000 vs 400 (잘림 여부, 출력 토큰 수, 본문 길이)"
  say "  -effort low vs high (출력 토큰 수, 본문 길이)"
  say "  -temperature 0.2 (400 오류와 안내 메시지)"
  say "대신 옵션이 요청에 들어가는 것을 확인합니다."
  "$PY" "$TOOL" pr --help | sed -n '/AI API 파라미터/,/safe-mode/p'
fi
pause

# ---------------------------------------------------------------- Q7, Q15
step "Q7 · Q15" "길이/형식 규칙 검증, 그리고 재생성 → 후처리"
say "규칙: 제목 50자 권장·72자 최대, 섹션 구조, 섹션마다 불릿 1개 이상"
grep -A6 -- "--- Validation ---" "$OUT/pr_default.txt"
say "AI가 형식을 어기면? 일부러 틀린 답 2개를 넣어 봅니다(시뮬레이션, API 호출 없음)."
show "python 제출/simulate_invalid_response.py ."
"$PY" "$HERE/제출/simulate_invalid_response.py" "$DEMO" | grep -E "SIMULATION|WARN|INFO\] (검증|남은)|FAIL|OK|^feat|…"
pause

# ---------------------------------------------------------------- Q17
step "Q17" "git diff 속 민감정보: --safe-mode로 가리고 줄인다"
say "config.py에 시연용 가짜 키·이메일·전화번호가 들어 있습니다."
run git status --short
say "safe-mode OFF: AI로 보낼 질문지에 그대로 들어갑니다."
"$PY" "$TOOL" pr --dry-run --no-input | grep -E "sk-ant|@example|010-" | head -3
say "safe-mode ON: 가려져서 들어갑니다."
"$PY" "$TOOL" pr --dry-run --no-input --safe-mode | grep -E "MASKED|safe-mode" | head -6
pause

# ---------------------------------------------------------------- Q8~Q11, Q14
step "Q8 · Q9" "로직 분리: 수집 / AI 호출 / 프롬프트 / 출력 포맷이 각각 다른 파일"
run grep -n "^def \|^class " "$HERE/ai_code_desc/git_context.py" "$HERE/ai_code_desc/ai_client.py"
run grep -n "^def \|^class \|^[A-Z]* = Template" "$HERE/ai_code_desc/generator.py"
pause

step "Q10 · Q11" "파라미터를 CLI 옵션으로, 오류는 원인별 메시지로"
run grep -n "add_argument(\"--model\|add_argument(\"--max-tokens\|add_argument(\"--effort\|add_argument(\"--temperature" "$HERE/ai_code_desc/cli.py"
run grep -n "except anthropic\.\|raise AIError(\"AI_API_KEY\|AI_API_KEY 환경변수" "$HERE/ai_code_desc/ai_client.py"
pause

step "Q14" "커밋/PR 용도별로 프롬프트에 무엇을 넣었나 (AI로 보내는 질문지 그대로)"
"$PY" "$TOOL" pr --dry-run --safe-mode --intent "$INTENT" | sed -n '/^## 작성할 문서/,/^## git status/p'
"$PY" "$TOOL" pr --dry-run --safe-mode --intent "$INTENT" | sed -n '/^## 작성 규칙/,$p' | head -30
pause

step "Q16 · Q18" "AI 결과는 초안: 검토가 필요한 이유 / 팀 적용 시 우선순위"
say "모든 출력의 마지막 줄:"
grep "\[NOTE\]" "$OUT/pr_default.txt"
say "답변 정리는 발표자료/평가대비 PPT와 시연/평가질문_답변.md에 있습니다."

echo
echo "${B}시연 끝. 임시 저장소와 결과 파일: $OUT${N}"
