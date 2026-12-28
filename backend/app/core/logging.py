"""Loguru configuration: console plus rotating file under data/logs."""
import sys

from loguru import logger

from app.core.config import settings


def setup_logging() -> None:
    logger.remove()
    logger.add(sys.stderr, level=settings.LOG_LEVEL, backtrace=False, diagnose=False)
    logger.add(settings.DATA_DIR / "logs" / "droneguard.log", level=settings.LOG_LEVEL,
               rotation="5 MB", retention=5, backtrace=False, diagnose=False, enqueue=False)
    if settings.SENTRY_DSN:
        try:
            import sentry_sdk
            sentry_sdk.init(dsn=settings.SENTRY_DSN, send_default_pii=False)
        except ImportError:
            logger.warning("SENTRY_DSN set but sentry-sdk is not installed")
