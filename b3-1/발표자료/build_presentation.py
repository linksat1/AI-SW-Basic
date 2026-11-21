"""Mini Redis 평가 대비 슬라이드 → 로컬 HTML / PDF / 발표자 노트 생성 스크립트.

원본: deck_source/project/ (온라인 Slides 덱과 같은 파일)
출력:
  MiniRedis_평가대비_설명자료.html  브라우저로 여는 단일 HTML (노트 제외)
  MiniRedis_평가대비_설명자료.pdf   1920x1080 28쪽 PDF (Google Chrome headless)
  발표자_설명노트.md                슬라이드별 발표 대본

실행: python3 build_presentation.py
외부 패키지 없이 표준 라이브러리 + 설치된 Google Chrome만 사용한다.
"""
import html
import json
import math
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "deck_source" / "project"
NAME = "MiniRedis_평가대비_설명자료"
OUT_HTML = ROOT / f"{NAME}.html"
OUT_PDF = ROOT / f"{NAME}.pdf"
OUT_NOTES = ROOT / "발표자_설명노트.md"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

# 흐름 안에 놓인 연결선(x-connector)의 기본 폭과 색
FLOW_W = {"link": 72, "blink": 48, "farrow": 56}
COLOR = {"link": "var(--ink)", "blink": "var(--ink)", "farrow": "var(--soft)", "tline": "var(--soft)"}

ATTR = re.compile(r'([\w-]+)="([^"]*)"')
CONN = re.compile(r"<x-connector([^>]*)></x-connector>")
ASIDE = re.compile(r"<aside>(.*?)</aside>", re.S)
H2 = re.compile(r"<h[12][^>]*>(.*?)</h[12]>", re.S)


def head_poly(x1, y1, x2, y2, size=14, half=7):
    """(x1,y1)→(x2,y2) 선의 끝(x2,y2)에 붙는 화살촉 삼각형 좌표."""
    dx, dy = x2 - x1, y2 - y1
    n = math.hypot(dx, dy) or 1
    ux, uy = dx / n, dy / n
    bx, by = x2 - ux * size, y2 - uy * size
    return f"{x2:.1f},{y2:.1f} {bx - uy * half:.1f},{by + ux * half:.1f} {bx + uy * half:.1f},{by - ux * half:.1f}"


def svg_line(x1, y1, x2, y2, head, color, width=3):
    parts = [f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="currentColor" stroke-width="{width}"/>']
    if head in ("end", "both"):
        parts.append(f'<polygon points="{head_poly(x1, y1, x2, y2)}" fill="currentColor"/>')
    if head == "both":
        parts.append(f'<polygon points="{head_poly(x2, y2, x1, y1)}" fill="currentColor"/>')
    return "".join(parts)


def convert_connector(m):
    """Slides 전용 <x-connector>를 일반 브라우저가 그리는 <svg>로 바꾼다."""
    a = dict(ATTR.findall(m.group(1)))
    cls = a.get("class", "")
    head = a.get("head", "end")
    color = COLOR.get(cls, "var(--ink)")
    if "x1" in a:  # 좌표로 고정된 연결선 (부모 div 기준)
        x1, y1, x2, y2 = (float(a[k]) for k in ("x1", "y1", "x2", "y2"))
        return (f'<svg style="position:absolute;left:0;top:0;overflow:visible;color:{color}" '
                f'width="1" height="1">{svg_line(x1, y1, x2, y2, head, color)}</svg>')
    w = FLOW_W.get(cls, 64)
    mw = re.search(r"width:\s*(\d+)px", a.get("style", ""))
    if mw:
        w = int(mw.group(1))
    return (f'<svg style="flex-shrink:0;align-self:center;display:block;color:{color}" '
            f'width="{w}" height="16">{svg_line(2, 8, w - 2, 8, head, color)}</svg>')


def local_css(css):
    """온라인 덱 CSS를 로컬 브라우저·PDF용으로 보정한다."""
    css = css.replace("counter-increment: page", "counter-increment: slide")
    css = css.replace("counter(page)", "counter(slide)")
    css = css.replace("'Noto Sans KR', Arial", "'Noto Sans KR', 'Apple SD Gothic Neo', Arial")
    css = css.replace("'JetBrains Mono', 'Noto Sans KR', monospace",
                      "'JetBrains Mono', Menlo, 'Apple SD Gothic Neo', monospace")
    return css + """
/* ---- 로컬 출력 전용 ---- */
@page { size: 1920px 1080px; margin: 0; }
html, body { margin: 0; padding: 0; }
body { counter-reset: slide; background: #8A8F99; }
section { width: 1920px; height: 1080px; box-sizing: border-box; position: relative; overflow: hidden;
          break-after: page; page-break-after: always; }
section aside { display: none; }
* { animation: none !important; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
table { border-collapse: collapse; }
th, td { text-align: left; padding: 0.35em 0.6em; border-bottom: 1px solid var(--line); vertical-align: top; }
x-icon, x-shape { display: none; }
@media screen {
  body { padding: 24px 0; }
  section { zoom: var(--fit, 0.5); margin: 0 auto 24px; box-shadow: 0 6px 24px rgba(0,0,0,.25); }
}
@media print { body { background: none; } }
"""


def notes_text(raw):
    return html.unescape(re.sub(r"<[^>]+>", "", raw)).strip()


def main():
    deck = json.loads((SRC / "deck.json").read_text(encoding="utf-8"))
    css = local_css((SRC / "deck.css").read_text(encoding="utf-8"))
    sections, notes = [], [f"# {deck['title']} — 발표자 설명노트\n",
                           "슬라이드 순서대로 정리한 발표 대본입니다. 소리 내어 읽으며 본인 말투로 바꿔 연습하세요.\n"]
    for i, sid in enumerate(deck["order"], start=1):
        raw = (SRC / "slides" / f"{sid}.html").read_text(encoding="utf-8")
        m = ASIDE.search(raw)
        title_m = H2.search(raw)
        title = notes_text(title_m.group(1)) if title_m else sid
        notes.append(f"\n---\n\n## {i}. {title}\n\n{notes_text(m.group(1)) if m else '(노트 없음)'}\n")
        sections.append(CONN.sub(convert_connector, ASIDE.sub("", raw)))

    fonts = deck["faces"]["noto-sans-kr"]["href"]
    page = f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(deck['title'])}</title>
<link rel="stylesheet" href="{fonts}">
<style>{css}</style>
<script>
function fit(){{document.documentElement.style.setProperty('--fit', Math.min(1, (innerWidth - 48) / 1920));}}
addEventListener('resize', fit); fit();
</script>
</head><body>
{''.join(sections)}
</body></html>
"""
    OUT_HTML.write_text(page, encoding="utf-8")
    OUT_NOTES.write_text("".join(notes), encoding="utf-8")

    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    "--virtual-time-budget=15000", f"--print-to-pdf={OUT_PDF}", OUT_HTML.as_uri()],
                   check=True, capture_output=True)
    print(f"HTML  {OUT_HTML.name}\nPDF   {OUT_PDF.name}\nNOTES {OUT_NOTES.name}\nslides {len(sections)}")


if __name__ == "__main__":
    main()
