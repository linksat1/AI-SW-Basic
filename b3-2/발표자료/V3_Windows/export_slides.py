"""V3 Windows판(평가대비) 발표자료(deck_source)를 PDF와 PPTX로 내보내는 스크립트.

- PDF: 슬라이드 HTML을 Chrome headless로 인쇄 (글자 선택 가능)
- PPTX: 슬라이드마다 Chrome 스크린샷을 한 장씩 넣고, <aside> 발표자 노트를 노트로 넣음
  (그림 기반이라 글자 편집은 안 됨. 편집 가능한 PPTX는 온라인 슬라이드의 Share › Export 사용)

실행: py export_slides.py                 (필요: Google Chrome 또는 Edge, pip install python-pptx)
"""

import html
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "deck_source" / "project"
OUT_PDF = HERE / "AI코드설명도우미_평가질문_답변시연_V3_Windows.pdf"
OUT_PPTX = HERE / "AI코드설명도우미_평가질문_답변시연_V3_Windows.pptx"
CHROME = next((c for c in (
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
) if Path(c).exists()), "chrome")

# Slides 런타임이 해 주던 일을 브라우저에서 흉내 내는 보조 CSS
SHIM = """
@page { size: 1920px 1080px; margin: 0; }
html, body { margin: 0; padding: 0; }
section { width: 1920px; height: 1080px; position: relative; overflow: hidden; break-after: page; }
section aside { display: none; }
*, *::before, *::after { animation: none !important; transition: none !important; }
x-shape { display: block; }
x-shape[kind="arrow-right"] { clip-path: polygon(0 30%, 60% 30%, 60% 0, 100% 50%, 60% 100%, 60% 70%, 0 70%); }
"""


def load_deck():
    deck = json.loads((SRC / "deck.json").read_text(encoding="utf-8"))
    css = (SRC / "deck.css").read_text(encoding="utf-8")
    slides = [(sid, (SRC / "slides" / f"{sid}.html").read_text(encoding="utf-8")) for sid in deck["order"]]
    fonts = "".join(f'<link rel="stylesheet" href="{f["href"]}">' for f in deck["faces"].values() if "href" in f)
    return deck, css, slides, fonts


def page(fonts, css, body, start=0):
    return (f'<!doctype html><html lang="ko"><head><meta charset="utf-8">{fonts}'
            f'<style>{css}\n{SHIM}\nbody {{ counter-reset: page {start}; }}</style></head>'
            f'<body>{body}</body></html>')


def chrome(*args):
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    "--virtual-time-budget=15000", *args],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def notes_of(slide_html):
    m = re.search(r"<aside>(.*?)</aside>", slide_html, re.S)
    return html.unescape(m.group(1).strip()) if m else ""


def main():
    deck, css, slides, fonts = load_deck()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        # 1) PDF
        full = tmp / "deck.html"
        full.write_text(page(fonts, css, "\n".join(h for _, h in slides)), encoding="utf-8")
        chrome("--no-pdf-header-footer", f"--print-to-pdf={OUT_PDF}", full.as_uri())
        print("written", OUT_PDF)

        # 2) 슬라이드별 스크린샷 -> PPTX
        from pptx import Presentation
        from pptx.util import Inches

        prs = Presentation()
        prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
        blank = prs.slide_layouts[6]
        for i, (sid, h) in enumerate(slides):
            one = tmp / f"{i:02d}_{sid}.html"
            png = tmp / f"{i:02d}_{sid}.png"
            one.write_text(page(fonts, css, h, start=i), encoding="utf-8")
            chrome("--window-size=1920,1080", f"--screenshot={png}", one.as_uri())
            s = prs.slides.add_slide(blank)
            s.shapes.add_picture(str(png), 0, 0, prs.slide_width, prs.slide_height)
            s.notes_slide.notes_text_frame.text = notes_of(h)
            print(f"  slide {i + 1:2d}/{len(slides)} {sid}")
        prs.core_properties.title = deck["title"]
        prs.save(OUT_PPTX)
        print("written", OUT_PPTX)


if __name__ == "__main__":
    sys.exit(main())
