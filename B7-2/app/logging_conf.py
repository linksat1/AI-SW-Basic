"""서버 로그 설정: 콘솔과 파일(logs/app.log)에 같은 형식으로 남긴다.

형식 예) 2026-11-14 10:00:00 INFO  request_received user_id=12 path=/api/chat request_id=abc123
"""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOGGER_NAME = "chatbot"
_FORMAT = "%(asctime)s %(levelname)-5s %(message)s"


def setup_logging(log_file: Path, level: str = "INFO") -> logging.Logger:
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(level.upper())
    logger.propagate = True  # pytest caplog 등 상위 로거도 받을 수 있게 둔다
    if getattr(logger, "_configured_file", None) == str(log_file):
        return logger

    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()

    formatter = logging.Formatter(_FORMAT, datefmt="%Y-%m-%d %H:%M:%S")
    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)

    log_file.parent.mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(log_file, maxBytes=2_000_000, backupCount=3, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    logger._configured_file = str(log_file)  # type: ignore[attr-defined]
    return logger


def kv(**fields) -> str:
    """key=value 형식 문자열. 줄바꿈은 공백으로 바꾸고, 공백이 있는 값은 따옴표로 감싸 한 줄을 유지한다."""
    parts = []
    for key, value in fields.items():
        text = str(value).replace("\n", " ")
        if " " in text:
            text = '"' + text.replace('"', "'") + '"'
        parts.append(f"{key}={text}")
    return " ".join(parts)


def log_event(event: str, level: int = logging.INFO, **fields) -> None:
    logging.getLogger(LOGGER_NAME).log(level, "%s %s", event, kv(**fields))
