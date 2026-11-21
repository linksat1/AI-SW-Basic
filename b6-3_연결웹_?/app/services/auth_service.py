import re

from sqlalchemy.orm import Session

from app.auth.security import MAX_PASSWORD_BYTES, hash_password, verify_password
from app.exceptions import ValidationError
from app.models import User
from app.repositories import user_repository

USERNAME_RE = re.compile(r"^[a-zA-Z0-9_]{3,30}$")


def authenticate(db: Session, username: str, password: str) -> User | None:
    """성공 시 User, 실패 시 None. 아이디/비밀번호 중 무엇이 틀렸는지는 구분해 알려주지 않는다."""
    user = user_repository.get_by_username(db, username.strip())
    if user is None or not verify_password(password, user.password_hash):
        return None
    return user


def signup(db: Session, username: str, nickname: str, password: str, password_confirm: str) -> User:
    username = username.strip()
    nickname = nickname.strip()

    if not USERNAME_RE.match(username):
        raise ValidationError("아이디는 영문/숫자/밑줄 3~30자여야 합니다.")
    if not 1 <= len(nickname) <= 30:
        raise ValidationError("닉네임은 1~30자여야 합니다.")
    if len(password) < 8:
        raise ValidationError("비밀번호는 8자 이상이어야 합니다.")
    if len(password.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise ValidationError("비밀번호가 너무 깁니다.")
    if password != password_confirm:
        raise ValidationError("비밀번호 확인이 일치하지 않습니다.")
    if user_repository.get_by_username(db, username):
        raise ValidationError("이미 사용 중인 아이디입니다.")

    user = User(username=username, nickname=nickname, password_hash=hash_password(password))
    user_repository.add(db, user)
    db.commit()
    return user
