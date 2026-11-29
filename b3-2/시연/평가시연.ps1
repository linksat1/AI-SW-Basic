# 평가질문지 18문항을 CLI로 순서대로 시연한다. (Windows PowerShell용, 평가시연.sh와 같은 순서)
#
# 사용: (b3-2 폴더에서)
#   powershell -ExecutionPolicy Bypass -File 시연\평가시연.ps1
#   $env:AUTO="1"; powershell -ExecutionPolicy Bypass -File 시연\평가시연.ps1   # Enter 없이 끝까지 진행
#   $env:PY="C:\path\to\python.exe"; powershell -ExecutionPolicy Bypass -File 시연\평가시연.ps1
#
# - 시연은 임시 Git 저장소에서 진행하므로 이 저장소는 바뀌지 않는다.
# - AI_API_KEY(또는 ANTHROPIC_API_KEY)가 있으면 실제 API를 호출한다(약 6~8회).
#   없으면 --mock으로 대신하고, 실제 API가 필요한 Q6은 안내만 한다.
# - Windows 한글 인코딩(cp949) 문제를 피하려고 PYTHONUTF8=1로 실행한다.

$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$OutputEncoding = [Text.Encoding]::UTF8
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'

$HERE = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$TOOL = Join-Path $HERE 'main.py'
if ($env:PY) { $PY = $env:PY }
elseif (Test-Path (Join-Path $HERE '.venv\Scripts\python.exe')) { $PY = Join-Path $HERE '.venv\Scripts\python.exe' }
else { $PY = 'python' }
$AUTO = ($env:AUTO -eq '1')
$LIVE = [bool]("$env:AI_API_KEY$env:ANTHROPIC_API_KEY")
$MODE = @(); if (-not $LIVE) { $MODE = @('--mock') }
$OUT = Join-Path ([IO.Path]::GetTempPath()) ('b3-2-demo-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory -Path $OUT | Out-Null
$UTF8 = New-Object Text.UTF8Encoding $false

function Show-Step($num, $question) {
    $line = '=' * 66
    Write-Host ''
    Write-Host $line -ForegroundColor Cyan
    Write-Host "[$num] $question" -ForegroundColor Cyan
    Write-Host $line -ForegroundColor Cyan
}
function Show-Say($text) { Write-Host "  ▶ $text" -ForegroundColor Yellow }
function Show-Cmd($text) { Write-Host "`$ $text" -ForegroundColor Green }
function Wait-Next { if (-not $AUTO) { [void](Read-Host '  (Enter: 다음)') } }
function Show-Exit { Write-Host "  (exit code: $LASTEXITCODE)" }

# python main.py <인자...> 를 보여 주고 실행
function Invoke-Tool {
    Show-Cmd ('python main.py ' + (($args | ForEach-Object { if ("$_" -match ' ') { '"..."' } else { $_ } }) -join ' '))
    & $PY $TOOL @args
    Show-Exit
}
# 출력(표준출력+표준오류)을 UTF-8 파일에 저장하고 줄 배열로 돌려준다
function Save-Tool($file) {
    $lines = & $PY $TOOL @args 2>&1 | ForEach-Object { "$_" }
    [IO.File]::WriteAllLines($file, [string[]]$lines, $UTF8)
    return $lines
}
# sed -n '/시작/,/끝/p' 와 같은 동작 (끝 패턴이 없으면 마지막 줄까지)
function Select-Range($lines, $start, $end) {
    $on = $false
    foreach ($l in $lines) {
        if (-not $on) { if ($l -match $start) { $on = $true; $l } }
        else { $l; if ($end -and $l -match $end) { $on = $false } }
    }
}
# PR Body 구획의 글자 수
function Get-BodyLength($file) {
    $body = Select-Range (Get-Content $file -Encoding UTF8) '^--- PR Body ---' '^----------------------$'
    ($body | Select-Object -Skip 1 | Where-Object { $_ -notmatch '^----------------------$' } | ForEach-Object { $_.Length + 1 } | Measure-Object -Sum).Sum
}
function Write-Utf8File($path, $text) {
    [IO.File]::WriteAllText($path, ($text -replace "`r`n", "`n") + "`n", $UTF8)
}

# ---------------------------------------------------------------- 0. 처음 구동
Show-Step 0 '처음 구동: 환경 확인과 도움말'
Show-Say 'Python 버전과 AI 라이브러리를 확인합니다.'
Show-Cmd 'python --version'; & $PY --version; Show-Exit
Show-Cmd "python -c `"import anthropic; print('anthropic', anthropic.__version__)`""
& $PY -c "import anthropic; print('anthropic', anthropic.__version__)"; Show-Exit
Show-Say '명령은 3개입니다: describe(코드 설명), commit(커밋 메시지), pr(PR 초안)'
Invoke-Tool --help
Show-Say '자동 테스트로 설치가 잘 됐는지 확인합니다.'
Push-Location $HERE
& $PY -B -m unittest discover -s tests 2>&1 | ForEach-Object { "$_" } | Where-Object { $_ -match '^Ran|^OK|FAILED' }
Pop-Location
if ($LIVE) { Show-Say 'API Key가 설정되어 있어 실제 AI를 호출합니다.' }
else { Show-Say "API Key가 없어 --mock(가짜 답)으로 시연합니다. 실제 시연 전 발표자료 '처음 구동 ②'의 키 입력 명령을 실행하세요." }
Wait-Next

# 시연용 임시 저장소
$DEMO = Join-Path $OUT 'demo-repo'
New-Item -ItemType Directory -Path $DEMO | Out-Null
Set-Location $DEMO
git init -q
git config user.email demo@example.com
git config user.name demo
git config core.autocrlf false
Write-Utf8File (Join-Path $DEMO 'session.py') @'
def create_session(user):
    return {"user": user}
'@
git add .
git commit -qm 'Add session module'

# ---------------------------------------------------------------- Q4
Show-Step 'Q4' "Git 변경 사항이 없으면 '변경 사항이 없습니다'가 출력되는가?"
Show-Say '방금 커밋만 한 깨끗한 저장소입니다.'
Show-Cmd 'git status --short'; git status --short; Show-Exit
Invoke-Tool commit @MODE
Invoke-Tool pr @MODE
Wait-Next

# 코드 변경 만들기 (가짜 비밀값 포함: safe-mode 시연용)
Write-Utf8File (Join-Path $DEMO 'session.py') @'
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
'@
Write-Utf8File (Join-Path $DEMO 'config.py') @'
API_KEY = "sk-ant-api03-abcdefghijklmnopqrstuvwxyz0123"
ADMIN_EMAIL = "admin@example.com"
SUPPORT_PHONE = "010-1234-5678"
'@
$INTENT = '로그인 세션 처리를 수정했고, 세션 검증과 예외 처리를 보완했다.'

# ---------------------------------------------------------------- Q3
Show-Step 'Q3' 'API Key가 없으면 오류 메시지가 출력되고 종료되는가?'
Show-Say '코드를 고친 뒤, 일부러 API Key를 지운 환경에서 실행합니다.'
Show-Cmd 'git status --short'; git status --short; Show-Exit
$savedKey1 = $env:AI_API_KEY; $savedKey2 = $env:ANTHROPIC_API_KEY
Show-Cmd 'Remove-Item Env:AI_API_KEY, Env:ANTHROPIC_API_KEY'
Remove-Item Env:AI_API_KEY, Env:ANTHROPIC_API_KEY -ErrorAction SilentlyContinue
Show-Cmd 'python main.py commit --intent "..."'
& $PY $TOOL commit --intent $INTENT
Write-Host "  (exit code: $LASTEXITCODE)  ← 1이면 오류로 종료"
if ($savedKey1) { $env:AI_API_KEY = $savedKey1 }
if ($savedKey2) { $env:ANTHROPIC_API_KEY = $savedKey2 }
Wait-Next

# ---------------------------------------------------------------- Q1
Show-Step 'Q1' '프로젝트 루트에서 커밋 메시지 생성 명령 실행 시 커밋 메시지가 출력되는가?'
Show-Say '저장소 맨 위 폴더(루트)에서 commit 명령을 실행합니다.'
Show-Cmd 'pwd'; (Get-Location).Path
Invoke-Tool commit --safe-mode --intent $INTENT @MODE
Show-Say '루트가 아닌 하위 폴더에서 실행하면 막힙니다.'
New-Item -ItemType Directory -Path (Join-Path $DEMO 'sub') -Force | Out-Null
Push-Location (Join-Path $DEMO 'sub')
Show-Cmd 'cd sub; python main.py commit'
& $PY $TOOL commit @MODE; Show-Exit
Pop-Location
Wait-Next

# ---------------------------------------------------------------- Q2, Q5
Show-Step 'Q2 · Q5' 'PR 명령: 제목과 본문 초안 + Why/What/How to Test 구조, 섹션마다 불릿'
$PR_DEFAULT = Join-Path $OUT 'pr_default.txt'
Show-Cmd ("python main.py pr --safe-mode --intent `"...`" " + ($MODE -join ' '))
Save-Tool $PR_DEFAULT pr --safe-mode --intent $INTENT @MODE
Show-Say '섹션 헤더와 불릿을 확인합니다.'
Select-String -Path $PR_DEFAULT -Pattern '^## |^- ' -Encoding UTF8 | Select-Object -First 20 | ForEach-Object { "$($_.LineNumber):$($_.Line)" }
Wait-Next

# ---------------------------------------------------------------- Q6, Q12, Q13
Show-Step 'Q6 · Q12 · Q13' '-max-tokens / -temperature 를 바꾸면 결과가 달라지는가?'
if ($LIVE) {
    Show-Say '① 기본값(max-tokens 16000) vs ② 아주 작은 값(max-tokens 400)'
    Show-Cmd 'python main.py pr --safe-mode --intent "..." -max-tokens 16000'
    Save-Tool (Join-Path $OUT 'pr_16000.txt') pr --safe-mode --intent $INTENT -max-tokens 16000 | Where-Object { $_ -match '응답 수신|WARN|FAIL|OK|호출 횟수' }
    Show-Cmd 'python main.py pr --safe-mode --intent "..." -max-tokens 400'
    Save-Tool (Join-Path $OUT 'pr_400.txt') pr --safe-mode --intent $INTENT -max-tokens 400 | Where-Object { $_ -match '응답 수신|WARN|FAIL|OK|보정|호출 횟수' }
    Show-Say '본문 길이 비교 (PR Body 구획의 글자 수)'
    foreach ($f in 'pr_16000', 'pr_400') { "    ${f}: 본문 $(Get-BodyLength (Join-Path $OUT "$f.txt"))자" }
    Show-Say '③ 디테일은 effort로 조절합니다: low vs high'
    Show-Cmd 'python main.py pr --safe-mode --intent "..." -effort high'
    Save-Tool (Join-Path $OUT 'pr_high.txt') pr --safe-mode --intent $INTENT -effort high | Where-Object { $_ -match '응답 수신|OK|호출 횟수' }
    foreach ($f in 'pr_16000', 'pr_high') { "    ${f}: 본문 $(Get-BodyLength (Join-Path $OUT "$f.txt"))자" }
    Show-Say '④ temperature를 보내면? (현재 API 버전은 모든 모델에서 거부)'
    Invoke-Tool pr --safe-mode --intent $INTENT -temperature 0.2
    "  결과 파일: $OUT"
}
else {
    Show-Say '실제 API가 필요합니다. API Key를 설정한 뒤 다시 실행하면 아래를 비교합니다.'
    Show-Say '  -max-tokens 16000 vs 400 (잘림 여부, 출력 토큰 수, 본문 길이)'
    Show-Say '  -effort low vs high (출력 토큰 수, 본문 길이)'
    Show-Say '  -temperature 0.2 (400 오류와 안내 메시지)'
    Show-Say '대신 옵션이 요청에 들어가는 것을 확인합니다.'
    Select-Range (& $PY $TOOL pr --help) 'AI API 파라미터' 'safe-mode'
}
Wait-Next

# ---------------------------------------------------------------- Q7, Q15
Show-Step 'Q7 · Q15' '길이/형식 규칙 검증, 그리고 재생성 → 후처리'
Show-Say '규칙: 제목 50자 권장·72자 최대, 섹션 구조, 섹션마다 불릿 1개 이상'
$prLines = Get-Content $PR_DEFAULT -Encoding UTF8
$i = [array]::IndexOf($prLines, ($prLines | Where-Object { $_ -match '--- Validation ---' } | Select-Object -First 1))
if ($i -ge 0) { $prLines[$i..([Math]::Min($i + 6, $prLines.Count - 1))] }
Show-Say 'AI가 형식을 어기면? 일부러 틀린 답 2개를 넣어 봅니다(시뮬레이션, API 호출 없음).'
Show-Cmd 'python 제출\simulate_invalid_response.py .'
& $PY (Join-Path $HERE '제출\simulate_invalid_response.py') $DEMO 2>&1 | ForEach-Object { "$_" } |
    Where-Object { $_ -match 'SIMULATION|WARN|INFO\] (검증|남은)|FAIL|OK|^feat|…' }
Wait-Next

# ---------------------------------------------------------------- Q17
Show-Step 'Q17' 'git diff 속 민감정보: --safe-mode로 가리고 줄인다'
Show-Say 'config.py에 시연용 가짜 키·이메일·전화번호가 들어 있습니다.'
Show-Cmd 'git status --short'; git status --short; Show-Exit
Show-Say 'safe-mode OFF: AI로 보낼 질문지에 그대로 들어갑니다.'
& $PY $TOOL pr --dry-run --no-input 2>&1 | ForEach-Object { "$_" } | Where-Object { $_ -match 'sk-ant|@example|010-' } | Select-Object -First 3
Show-Say 'safe-mode ON: 가려져서 들어갑니다.'
& $PY $TOOL pr --dry-run --no-input --safe-mode 2>&1 | ForEach-Object { "$_" } | Where-Object { $_ -match 'MASKED|safe-mode' } | Select-Object -First 6
Wait-Next

# ---------------------------------------------------------------- Q8~Q11, Q14
function Show-Grep($pattern, [string[]]$files) {
    Show-Cmd ("Select-String '$pattern' " + (($files | ForEach-Object { Split-Path $_ -Leaf }) -join ' '))
    Select-String -Path $files -Pattern $pattern -Encoding UTF8 -CaseSensitive | ForEach-Object { "$($_.Filename):$($_.LineNumber):$($_.Line)" }
}
$PKG = Join-Path $HERE 'ai_code_desc'

Show-Step 'Q8 · Q9' '로직 분리: 수집 / AI 호출 / 프롬프트 / 출력 포맷이 각각 다른 파일'
Show-Grep '^def |^class ' (Join-Path $PKG 'git_context.py'), (Join-Path $PKG 'ai_client.py')
Show-Grep '^def |^class |^[A-Z]* = Template' (Join-Path $PKG 'generator.py')
Wait-Next

Show-Step 'Q10 · Q11' '파라미터를 CLI 옵션으로, 오류는 원인별 메시지로'
Show-Grep 'add_argument\("--model|add_argument\("--max-tokens|add_argument\("--effort|add_argument\("--temperature' (Join-Path $PKG 'cli.py')
Show-Grep 'except anthropic\.|raise AIError\("AI_API_KEY|AI_API_KEY 환경변수' (Join-Path $PKG 'ai_client.py')
Wait-Next

Show-Step 'Q14' '커밋/PR 용도별로 프롬프트에 무엇을 넣었나 (AI로 보내는 질문지 그대로)'
$prompt = & $PY $TOOL pr --dry-run --safe-mode --intent $INTENT 2>&1 | ForEach-Object { "$_" }
Select-Range $prompt '^## 작성할 문서' '^## git status'
Select-Range $prompt '^## 작성 규칙' $null | Select-Object -First 30
Wait-Next

Show-Step 'Q16 · Q18' 'AI 결과는 초안: 검토가 필요한 이유 / 팀 적용 시 우선순위'
Show-Say '모든 출력의 마지막 줄:'
Get-Content $PR_DEFAULT -Encoding UTF8 | Where-Object { $_ -match '\[NOTE\]' }
Show-Say '답변 정리는 발표자료/V3_Windows 와 시연/평가질문_답변.md에 있습니다.'

Set-Location $HERE
Write-Host ''
Write-Host "시연 끝. 임시 저장소와 결과 파일: $OUT" -ForegroundColor White
