"""
XAU MANIA - Centralized Logging
Production-grade logging with file rotation and console output.
"""

import logging
import sys
from logging.handlers import RotatingFileHandler
from config import LOG_DIR


def setup_logger(name: str = "xau_mania") -> logging.Logger:
    """Create and return a configured logger instance."""
    logger = logging.getLogger(name)

    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)

    # ── Console Handler (INFO+) ──────────────────────────
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_fmt = logging.Formatter(
        "%(asctime)s │ %(levelname)-7s │ %(name)-20s │ %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    console_handler.setFormatter(console_fmt)

    # ── File Handler (DEBUG+, rotated at 5MB, keep 5 files) ─
    file_handler = RotatingFileHandler(
        LOG_DIR / "xau_mania.log",
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_fmt = logging.Formatter(
        "%(asctime)s │ %(levelname)-7s │ %(name)-20s │ %(funcName)s:%(lineno)d │ %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler.setFormatter(file_fmt)

    logger.addHandler(console_handler)
    logger.addHandler(file_handler)

    return logger
