"""환경변수 기반 설정.

비밀값(SECRET_KEY)은 코드에 하드코딩하지 않고 환경변수로 받는다.
로컬 실습 편의를 위해 기본값이 있지만, 외부 배포 시에는 반드시 바꿔야 한다.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DATABASE_URL = os.environ.get("DATABASE_URL", f"sqlite:///{BASE_DIR / 'data' / 'app.db'}")

# 세션 쿠키 서명 키 (itsdangerous). 값이 바뀌면 기존 세션은 모두 무효가 된다.
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")

# 로컬(http)에서는 False, HTTPS 배포 환경에서는 True로 둔다.
SESSION_HTTPS_ONLY = os.environ.get("SESSION_HTTPS_ONLY", "false").lower() in ("1", "true", "yes")

# 서버 시작 시 DB가 비어 있으면 테스트 계정과 샘플 데이터를 넣는다.
SEED_DEMO = os.environ.get("SEED_DEMO", "true").lower() in ("1", "true", "yes")
