"""비밀번호 해싱.

passlib은 bcrypt 4.1+ / 5.x와 버전 감지 코드가 충돌하므로, 같은 bcrypt 알고리즘을
bcrypt 패키지로 직접 사용한다. 해시에는 salt와 cost가 함께 들어 있어 별도 저장이 필요 없다.
"""

import bcrypt

# bcrypt는 72바이트까지만 사용한다. 그보다 긴 입력은 회원가입 단계에서 거절한다.
MAX_PASSWORD_BYTES = 72


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def verify_password(plain: str, hashed: str) -> bool:
    data = plain.encode("utf-8")
    if len(data) > MAX_PASSWORD_BYTES:
        return False
    try:
        return bcrypt.checkpw(data, hashed.encode("ascii"))
    except ValueError:
        # 저장된 해시 형식이 깨진 경우: 로그인 실패로 취급
        return False
