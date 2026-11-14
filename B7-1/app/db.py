"""SQLite 저장소: 사용자와 대화 로그."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    is_admin      INTEGER NOT NULL DEFAULT 0,
    created_at    TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_logs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    request_id  TEXT    NOT NULL,
    question    TEXT    NOT NULL,
    answer      TEXT,
    status      TEXT    NOT NULL CHECK (status IN ('success', 'error')),
    error_code  TEXT,
    model       TEXT,
    latency_ms  INTEGER,
    created_at  TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_chat_logs_user_created ON chat_logs (user_id, created_at);
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


class Database:
    def __init__(self, path: Path):
        self.path = Path(path)

    def init(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=5)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # ---- users -------------------------------------------------------------
    def create_user(self, username: str, password_hash: str, is_admin: bool) -> int:
        with self.connect() as conn:
            cur = conn.execute(
                "INSERT INTO users (username, password_hash, is_admin, created_at) VALUES (?, ?, ?, ?)",
                (username, password_hash, int(is_admin), utc_now()),
            )
            return int(cur.lastrowid)

    def get_user_by_username(self, username: str) -> sqlite3.Row | None:
        with self.connect() as conn:
            return conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()

    def get_user(self, user_id: int) -> sqlite3.Row | None:
        with self.connect() as conn:
            return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

    # ---- chat logs ---------------------------------------------------------
    def save_chat(
        self,
        *,
        user_id: int,
        request_id: str,
        question: str,
        answer: str | None,
        status: str,
        error_code: str | None = None,
        model: str | None = None,
        latency_ms: int | None = None,
    ) -> sqlite3.Row:
        with self.connect() as conn:
            cur = conn.execute(
                """INSERT INTO chat_logs
                   (user_id, request_id, question, answer, status, error_code, model, latency_ms, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (user_id, request_id, question, answer, status, error_code, model, latency_ms, utc_now()),
            )
            return conn.execute("SELECT * FROM chat_logs WHERE id = ?", (cur.lastrowid,)).fetchone()

    def recent_successful_turns(self, user_id: int, limit: int) -> list[sqlite3.Row]:
        """문맥용: 같은 사용자의 최근 성공 Q/A 를 오래된 순서로 돌려준다."""
        if limit <= 0:
            return []
        with self.connect() as conn:
            rows = conn.execute(
                """SELECT question, answer FROM chat_logs
                   WHERE user_id = ? AND status = 'success'
                   ORDER BY id DESC LIMIT ?""",
                (user_id, limit),
            ).fetchall()
        return list(reversed(rows))

    def list_chats(
        self,
        *,
        user_id: int | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[sqlite3.Row], int]:
        where, params = [], []
        if user_id is not None:
            where.append("c.user_id = ?")
            params.append(user_id)
        if status is not None:
            where.append("c.status = ?")
            params.append(status)
        clause = f"WHERE {' AND '.join(where)}" if where else ""
        with self.connect() as conn:
            total = conn.execute(f"SELECT COUNT(*) FROM chat_logs c {clause}", params).fetchone()[0]
            rows = conn.execute(
                f"""SELECT c.*, u.username FROM chat_logs c JOIN users u ON u.id = c.user_id
                    {clause} ORDER BY c.id DESC LIMIT ? OFFSET ?""",
                [*params, limit, offset],
            ).fetchall()
        return rows, int(total)

    def user_stats(self) -> list[sqlite3.Row]:
        with self.connect() as conn:
            return conn.execute(
                """SELECT u.id, u.username, u.is_admin, u.created_at,
                          COUNT(c.id) AS chat_count,
                          SUM(CASE WHEN c.status = 'error' THEN 1 ELSE 0 END) AS error_count,
                          MAX(c.created_at) AS last_chat_at
                   FROM users u LEFT JOIN chat_logs c ON c.user_id = u.id
                   GROUP BY u.id ORDER BY u.id"""
            ).fetchall()
