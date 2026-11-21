"""서비스 공통 오류. 모든 API 오류는 {"error": {"code", "message"}} 형식으로 응답한다."""
from __future__ import annotations


class AppError(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
