"""SQLite 저장소: 사용자, 대화 세션, 메시지, 게시글, 폐기된 토큰."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT    NOT NULL,
    nickname      TEXT    NOT NULL,
    created_at    TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_sessions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title       TEXT    NOT NULL,
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON chat_sessions (user_id, updated_at);

CREATE TABLE IF NOT EXISTS messages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  INTEGER NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
    role        TEXT    NOT NULL CHECK (role IN ('user', 'assistant')),
    content     TEXT    NOT NULL,
    status      TEXT    NOT NULL DEFAULT 'ok' CHECK (status IN ('ok', 'error')),
    error_code  TEXT,
    model       TEXT,
    latency_ms  INTEGER,
    created_at  TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages (session_id, id);

CREATE TABLE IF NOT EXISTS posts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title       TEXT    NOT NULL,
    content     TEXT    NOT NULL,
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_posts_created ON posts (id DESC);

CREATE TABLE IF NOT EXISTS revoked_tokens (
    jti         TEXT    PRIMARY KEY,
    expires_at  INTEGER NOT NULL
);
"""

_POST_SELECT = """SELECT p.id, p.title, p.content, p.created_at, p.updated_at,
                         u.id AS author_id, u.nickname AS author_nickname
                  FROM posts p JOIN users u ON u.id = p.user_id"""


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
    def create_user(self, email: str, password_hash: str, nickname: str) -> sqlite3.Row:
        with self.connect() as conn:
            cur = conn.execute(
                "INSERT INTO users (email, password_hash, nickname, created_at) VALUES (?, ?, ?, ?)",
                (email, password_hash, nickname, utc_now()),
            )
            return conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()

    def get_user_by_email(self, email: str) -> sqlite3.Row | None:
        with self.connect() as conn:
            return conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

    def get_user(self, user_id: int) -> sqlite3.Row | None:
        with self.connect() as conn:
            return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

    # ---- tokens ------------------------------------------------------------
    def revoke_token(self, jti: str, expires_at: int, now: int) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM revoked_tokens WHERE expires_at < ?", (now,))  # 만료된 기록 정리
            conn.execute("INSERT OR IGNORE INTO revoked_tokens (jti, expires_at) VALUES (?, ?)", (jti, expires_at))

    def is_token_revoked(self, jti: str) -> bool:
        with self.connect() as conn:
            return conn.execute("SELECT 1 FROM revoked_tokens WHERE jti = ?", (jti,)).fetchone() is not None

    # ---- chat sessions -----------------------------------------------------
    def create_session(self, user_id: int, title: str) -> sqlite3.Row:
        now = utc_now()
        with self.connect() as conn:
            cur = conn.execute(
                "INSERT INTO chat_sessions (user_id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (user_id, title, now, now),
            )
            return conn.execute("SELECT * FROM chat_sessions WHERE id = ?", (cur.lastrowid,)).fetchone()

    def list_sessions(self, user_id: int) -> list[sqlite3.Row]:
        with self.connect() as conn:
            return conn.execute(
                """SELECT s.*, (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id) AS message_count
                   FROM chat_sessions s WHERE s.user_id = ? ORDER BY s.updated_at DESC, s.id DESC""",
                (user_id,),
            ).fetchall()

    def get_session(self, session_id: int, user_id: int) -> sqlite3.Row | None:
        """소유자 조건을 쿼리에 넣어, 다른 사용자의 세션은 '없는 것'으로 취급한다."""
        with self.connect() as conn:
            return conn.execute(
                "SELECT * FROM chat_sessions WHERE id = ? AND user_id = ?", (session_id, user_id)
            ).fetchone()

    def update_session_title(self, session_id: int, title: str) -> sqlite3.Row:
        with self.connect() as conn:
            conn.execute("UPDATE chat_sessions SET title = ?, updated_at = ? WHERE id = ?",
                         (title, utc_now(), session_id))
            return conn.execute("SELECT * FROM chat_sessions WHERE id = ?", (session_id,)).fetchone()

    def delete_session(self, session_id: int) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM chat_sessions WHERE id = ?", (session_id,))

    # ---- messages ----------------------------------------------------------
    def list_messages(self, session_id: int) -> list[sqlite3.Row]:
        with self.connect() as conn:
            return conn.execute("SELECT * FROM messages WHERE session_id = ? ORDER BY id", (session_id,)).fetchall()

    def recent_turns(self, session_id: int, limit: int) -> list[tuple[str, str]]:
        """문맥용: 이 세션에서 응답까지 성공한 최근 Q/A 를 오래된 순서로 돌려준다."""
        if limit <= 0:
            return []
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT role, content FROM messages WHERE session_id = ? AND status = 'ok' ORDER BY id DESC LIMIT ?",
                (session_id, limit * 2),
            ).fetchall()
        rows = list(reversed(rows))
        turns, pending_q = [], None
        for row in rows:
            if row["role"] == "user":
                pending_q = row["content"]
            elif pending_q is not None:
                turns.append((pending_q, row["content"]))
                pending_q = None
        return turns[-limit:]

    def save_exchange(
        self,
        session_id: int,
        question: str,
        answer: str | None,
        *,
        error_code: str | None = None,
        model: str | None = None,
        latency_ms: int | None = None,
        new_title: str | None = None,
    ) -> tuple[sqlite3.Row, sqlite3.Row | None]:
        """질문과 응답을 한 트랜잭션으로 저장한다. 응답이 없으면 질문을 status=error 로 남긴다."""
        now = utc_now()
        with self.connect() as conn:
            status = "ok" if answer is not None else "error"
            cur = conn.execute(
                """INSERT INTO messages (session_id, role, content, status, error_code, model, latency_ms, created_at)
                   VALUES (?, 'user', ?, ?, ?, NULL, NULL, ?)""",
                (session_id, question, status, error_code, now),
            )
            user_msg = conn.execute("SELECT * FROM messages WHERE id = ?", (cur.lastrowid,)).fetchone()
            bot_msg = None
            if answer is not None:
                cur = conn.execute(
                    """INSERT INTO messages (session_id, role, content, status, model, latency_ms, created_at)
                       VALUES (?, 'assistant', ?, 'ok', ?, ?, ?)""",
                    (session_id, answer, model, latency_ms, utc_now()),
                )
                bot_msg = conn.execute("SELECT * FROM messages WHERE id = ?", (cur.lastrowid,)).fetchone()
            if new_title:
                conn.execute("UPDATE chat_sessions SET title = ?, updated_at = ? WHERE id = ?",
                             (new_title, now, session_id))
            else:
                conn.execute("UPDATE chat_sessions SET updated_at = ? WHERE id = ?", (now, session_id))
        return user_msg, bot_msg

    # ---- posts -------------------------------------------------------------
    def create_post(self, user_id: int, title: str, content: str) -> sqlite3.Row:
        now = utc_now()
        with self.connect() as conn:
            cur = conn.execute(
                "INSERT INTO posts (user_id, title, content, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (user_id, title, content, now, now),
            )
            return conn.execute(f"{_POST_SELECT} WHERE p.id = ?", (cur.lastrowid,)).fetchone()

    def list_posts(self, limit: int, offset: int) -> tuple[list[sqlite3.Row], int]:
        with self.connect() as conn:
            total = conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0]
            rows = conn.execute(f"{_POST_SELECT} ORDER BY p.id DESC LIMIT ? OFFSET ?", (limit, offset)).fetchall()
        return rows, int(total)

    def get_post(self, post_id: int) -> sqlite3.Row | None:
        with self.connect() as conn:
            return conn.execute(f"{_POST_SELECT} WHERE p.id = ?", (post_id,)).fetchone()

    def update_post(self, post_id: int, title: str, content: str) -> sqlite3.Row:
        with self.connect() as conn:
            conn.execute("UPDATE posts SET title = ?, content = ?, updated_at = ? WHERE id = ?",
                         (title, content, utc_now(), post_id))
            return conn.execute(f"{_POST_SELECT} WHERE p.id = ?", (post_id,)).fetchone()

    def delete_post(self, post_id: int) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM posts WHERE id = ?", (post_id,))
