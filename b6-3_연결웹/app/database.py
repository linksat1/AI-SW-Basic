"""SQLAlchemy 엔진/세션 구성과 요청 단위 DB 세션 의존성.

엔진과 세션 팩토리는 create_app()이 만들어 app.state에 보관한다.
그래서 테스트는 임시 DB URL로 앱을 하나 더 만들기만 하면 운영 DB와 완전히 분리된다.
"""

from collections.abc import Iterator

from fastapi import Request
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    pass


def make_session_factory(url: str) -> sessionmaker[Session]:
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    engine = create_engine(url, connect_args=connect_args)

    if url.startswith("sqlite"):
        # SQLite는 기본적으로 외래키 제약을 검사하지 않으므로 연결마다 켠다.
        @event.listens_for(engine, "connect")
        def _fk_on(dbapi_conn, _record):
            dbapi_conn.execute("PRAGMA foreign_keys=ON")

    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db(request: Request) -> Iterator[Session]:
    """요청마다 세션 1개를 열고, 응답 후 반드시 닫는다 (FastAPI Depends용)."""
    db = request.app.state.session_factory()
    try:
        yield db
    finally:
        db.close()
