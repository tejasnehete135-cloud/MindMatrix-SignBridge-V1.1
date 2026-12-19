import logging
from logging.handlers import RotatingFileHandler

from backend.config import DEBUG
from backend.infra.paths import app_data_dir


def configure_logging() -> logging.Logger:
    logger = logging.getLogger("mindmatrix-signbridge")
    if not logger.handlers:
        formatter = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(message)s",
        )
        file_handler = RotatingFileHandler(
            app_data_dir() / "signbridge.log",
            maxBytes=2_000_000,
            backupCount=2,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(formatter)
        logger.addHandler(stream_handler)
    logger.setLevel(logging.DEBUG if DEBUG else logging.INFO)
    return logger
