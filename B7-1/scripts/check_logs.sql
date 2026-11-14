-- 대화 로그 확인용 SQL
-- 실행: sqlite3 data/app.db < scripts/check_logs.sql
.headers on
.mode column

-- 1) 테이블 목록과 행 수
SELECT 'users' AS table_name, COUNT(*) AS rows FROM users
UNION ALL
SELECT 'chat_logs', COUNT(*) FROM chat_logs;

-- 2) 사용자별 대화 수, 오류 수, 마지막 대화 시각
SELECT u.id AS user_id, u.username, COUNT(c.id) AS chats,
       SUM(CASE WHEN c.status = 'error' THEN 1 ELSE 0 END) AS errors,
       MAX(c.created_at) AS last_chat_at
FROM users u LEFT JOIN chat_logs c ON c.user_id = u.id
GROUP BY u.id ORDER BY u.id;

-- 3) 최근 대화 로그 20건 (질문/응답은 앞 40자만)
SELECT c.id, c.created_at, u.username, c.status, c.error_code,
       substr(c.question, 1, 40) AS question,
       substr(COALESCE(c.answer, ''), 1, 40) AS answer,
       c.latency_ms, c.request_id
FROM chat_logs c JOIN users u ON u.id = c.user_id
ORDER BY c.id DESC LIMIT 20;

-- 4) 오류 코드별 건수
SELECT error_code, COUNT(*) AS count FROM chat_logs
WHERE status = 'error' GROUP BY error_code ORDER BY count DESC;
