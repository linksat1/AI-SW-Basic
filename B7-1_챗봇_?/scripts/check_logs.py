"""대화 로그 확인 스크립트 (sqlite3 CLI 가 없어도 동작).

사용 예:
  python scripts/check_logs.py                  # 최근 20건
  python scripts/check_logs.py --user alice     # 특정 사용자
  python scripts/check_logs.py --status error   # 실패한 요청만
  python scripts/check_logs.py --request-id abc123def456
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def default_db() -> Path:
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        pass
    path = Path(os.getenv("DATABASE_PATH") or "data/app.db")
    return path if path.is_absolute() else ROOT / path


def short(text: str | None, width: int) -> str:
    text = (text or "").replace("\n", " ")
    return text if len(text) <= width else text[: width - 1] + "…"


def main() -> int:
    parser = argparse.ArgumentParser(description="대화 로그 조회")
    parser.add_argument("--db", type=Path, default=None, help="DB 경로 (기본: DATABASE_PATH 또는 data/app.db)")
    parser.add_argument("--user", help="아이디로 필터")
    parser.add_argument("--status", choices=["success", "error"])
    parser.add_argument("--request-id", help="서버 로그의 request_id 로 한 건 찾기")
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()

    db_path = args.db or default_db()
    if not db_path.exists():
        print(f"DB 파일이 없습니다: {db_path}", file=sys.stderr)
        return 1

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    where, params = [], []
    if args.user:
        where.append("u.username = ?")
        params.append(args.user)
    if args.status:
        where.append("c.status = ?")
        params.append(args.status)
    if args.request_id:
        where.append("c.request_id = ?")
        params.append(args.request_id)
    clause = f"WHERE {' AND '.join(where)}" if where else ""

    counts = conn.execute("SELECT (SELECT COUNT(*) FROM users), (SELECT COUNT(*) FROM chat_logs)").fetchone()
    print(f"DB: {db_path}")
    print(f"사용자 {counts[0]}명, 대화 로그 {counts[1]}건\n")

    rows = conn.execute(
        f"""SELECT c.id, c.created_at, u.username, c.status, c.error_code, c.question, c.answer,
                   c.latency_ms, c.request_id
            FROM chat_logs c JOIN users u ON u.id = c.user_id {clause}
            ORDER BY c.id DESC LIMIT ?""",
        [*params, args.limit],
    ).fetchall()
    if not rows:
        print("조건에 맞는 로그가 없습니다.")
        return 0

    print(f"{'ID':>4}  {'created_at (UTC)':<20}  {'user':<10}  {'status':<7}  {'question':<28}  answer / error")
    for r in rows:
        result = short(r["answer"], 36) if r["status"] == "success" else r["error_code"]
        print(f"{r['id']:>4}  {r['created_at']:<20}  {short(r['username'], 10):<10}  {r['status']:<7}  "
              f"{short(r['question'], 28):<28}  {result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
