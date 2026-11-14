-- DB 확인용 SQL.  실행: sqlite3 data/app.db < scripts/check_db.sql
.headers on
.mode column

-- 1) 테이블별 행 수
SELECT 'users' AS tbl, COUNT(*) AS rows FROM users
UNION ALL SELECT 'chat_sessions', COUNT(*) FROM chat_sessions
UNION ALL SELECT 'messages', COUNT(*) FROM messages
UNION ALL SELECT 'posts', COUNT(*) FROM posts;

-- 2) 사용자별 세션, 메시지, 게시글 수 (데이터 소유 관계 확인)
SELECT u.id, u.email, u.nickname,
       (SELECT COUNT(*) FROM chat_sessions s WHERE s.user_id = u.id) AS sessions,
       (SELECT COUNT(*) FROM messages m JOIN chat_sessions s ON s.id = m.session_id WHERE s.user_id = u.id) AS messages,
       (SELECT COUNT(*) FROM posts p WHERE p.user_id = u.id) AS posts
FROM users u ORDER BY u.id;

-- 3) 최근 메시지 20건
SELECT m.id, m.created_at, u.nickname, m.session_id, m.role, m.status, m.error_code,
       substr(m.content, 1, 40) AS content
FROM messages m JOIN chat_sessions s ON s.id = m.session_id JOIN users u ON u.id = s.user_id
ORDER BY m.id DESC LIMIT 20;

-- 4) 최근 게시글 10건
SELECT p.id, p.created_at, p.updated_at, u.nickname AS author, p.title
FROM posts p JOIN users u ON u.id = p.user_id ORDER BY p.id DESC LIMIT 10;
