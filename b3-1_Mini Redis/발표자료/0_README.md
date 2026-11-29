# B3-1 Mini Redis 발표자료

평가 대비 설명 슬라이드(28장)와 발표 대본입니다. 슬라이드는 `실제평가항목`의 항목 1~4 순서대로 구성했습니다.

## 파일

| 파일 | 내용 |
|---|---|
| `MiniRedis_평가대비_설명자료.pdf` | 슬라이드 28장 (1920×1080). 발표·인쇄용 |
| `MiniRedis_평가대비_설명자료.html` | 브라우저로 여는 같은 슬라이드 (인터넷 없이도 열림) |
| `발표자_설명노트.md` | 슬라이드별 설명 대본과 예상 꼬리 질문 답변 |
| `deck_source/` | 슬라이드 원본 (온라인 덱과 같은 HTML/CSS) |
| `build_presentation.py` | 원본으로 PDF·HTML·노트를 다시 만드는 스크립트 |

## 슬라이드 구성

| 쪽 | 구간 |
|---|---|
| 1–3 | 개요: 명령어 10개, 파일 6개, store.py의 자료구조 4개 |
| 4–8 | 항목 1 기능 동작 확인: String · LRU 제거 · TTL · 에러 시연 순서 |
| 9–14 | 항목 2 기본 자료구조: 노드 구조, O(1) 메서드, 해시 함수, 체이닝, 0.75 확장 |
| 15–22 | 항목 3 LRU · TTL · 메모리: 해시맵+리스트, 힙, lazy deletion, eviction, GET 흐름, 복잡도 |
| 23–26 | 항목 4 확장 사고: LFU, 10만 건 병목, used_memory 모델 |
| 27–28 | 예상 꼬리 질문, 30초 요약 |

## PowerPoint(.pptx)가 필요할 때

온라인 덱(claude.ai의 Slides)을 열어 **Share → Export → PowerPoint**로 받은 뒤 이 폴더에 넣으면 됩니다.
.pptx에는 한글 글꼴(Noto Sans KR)이 포함되지 않아 다른 컴퓨터에서는 글꼴이 바뀔 수 있으니, 발표는 PDF를 권장합니다.

## 다시 만들기

슬라이드 원본(`deck_source/`)을 고친 뒤 이 폴더에서 실행합니다. 표준 라이브러리와 Google Chrome만 필요합니다.

```bash
python3 build_presentation.py
```
