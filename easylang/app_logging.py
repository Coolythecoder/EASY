from __future__ import annotations

import logging
from pathlib import Path

from .user_paths import logs_dir


LOGGER_NAME = "easylang"


def log_file_path() -> Path:
    return logs_dir(create=True) / "easy.log"


def configure_logging() -> logging.Logger:
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)
    path = log_file_path()
    resolved = str(path.resolve())
    for handler in logger.handlers:
        if isinstance(handler, logging.FileHandler) and Path(handler.baseFilename).resolve() == path.resolve():
            return logger
    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    logger.propagate = False
    logger.info("E@SY logging started at %s", resolved)
    return logger


def log_info(message: str, *args: object) -> None:
    configure_logging().info(message, *args)


def log_error(message: str, *args: object) -> None:
    configure_logging().error(message, *args)


def log_exception(message: str, *args: object) -> None:
    configure_logging().exception(message, *args)
