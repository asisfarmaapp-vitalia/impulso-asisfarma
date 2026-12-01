"""Structured logging setup avoiding sensitive PII or credentials."""

import logging
import sys

from app.core.config import get_settings


def configure_logging() -> logging.Logger:
    settings = get_settings()
    level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)

    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
        force=True,
    )
    logger = logging.getLogger("impulso")
    logger.setLevel(level)
    return logger


def get_logger(name: str = "impulso") -> logging.Logger:
    return logging.getLogger(name)
