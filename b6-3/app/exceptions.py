"""서비스 전용 예외. main.py의 전역 예외 처리기가 이 예외들을 일관된 화면으로 바꾼다.

서비스 계층은 HTTP를 모른 채 "무엇이 잘못됐는지"만 예외로 던지고,
"어떤 상태코드/화면으로 보여줄지"는 전역 처리기 한 곳에서 결정한다.
"""


class AppError(Exception):
    status_code = 400
    title = "요청을 처리할 수 없습니다"

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NotFoundError(AppError):
    status_code = 404
    title = "찾을 수 없습니다"


class PermissionDeniedError(AppError):
    """로그인은 했지만 이 자원에 대한 권한이 없는 경우 (예: 남의 물품 대여 승인)."""

    status_code = 403
    title = "권한이 없습니다"


class InvalidStateError(AppError):
    """허용되지 않은 상태 전이 (예: 이미 반납된 대여를 다시 승인)."""

    status_code = 409
    title = "지금 상태에서는 할 수 없는 작업입니다"


class ValidationError(AppError):
    status_code = 400
    title = "입력값을 확인해 주세요"


class LoginRequiredError(Exception):
    """비로그인 사용자가 보호 경로에 접근. 전역 처리기가 /login으로 리다이렉트한다."""

    def __init__(self, next_path: str = "/app"):
        super().__init__("login required")
        self.next_path = next_path
