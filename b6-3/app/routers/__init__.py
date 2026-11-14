"""요청/응답 처리 계층.

- public.py  : 공개 경로 (/, /login, /signup, /logout)
- items.py   : /app/items/**   (보호)
- rentals.py : /app/rentals/** (보호)
- members.py : /app, /app/members/**, /app/me/** (보호)

보호 라우터는 APIRouter(dependencies=[Depends(require_user)])로 생성해
라우터에 속한 모든 경로가 핸들러 실행 전에 로그인 검사를 거친다.
"""
