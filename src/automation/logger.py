"""Logging module configuration."""

# Python Standard Library
import logging
import logging.config
import os

# Third Party Dependencies
from pydantic import BaseModel


class LoggerConfig(BaseModel):
    """Logging configuration."""

    LOG_FORMAT: str = "[n26/baku] [%(asctime)s] [%(levelname)s] [%(threadName)s] [%(name)s] %(message)s"
    LOG_LEVEL: str = os.getenv("BAKU_LOG_LEVEL", "INFO")

    # Logging config
    version: int = 1
    exc_info: bool = True
    disable_existing_loggers: bool = False
    formatters: dict = {
        "default": {"format": LOG_FORMAT},
    }
    handlers: dict = {
        "default": {
            "formatter": "default",
            "class": "logging.StreamHandler",
            "stream": "ext://sys.stdout",
        },
    }
    loggers: dict = {
        "app": {"handlers": ["default"], "level": LOG_LEVEL},
        "permissions": {"handlers": ["default"], "level": LOG_LEVEL},
        "test": {"handlers": ["default"], "level": "DEBUG"},
    }


def get_logger(logger_name: str) -> logging.Logger:
    """Get logger by name.

    Args:
        logger_name (str): name of the logger

    Returns:
        logging.Logger: logger
    """
    logging.config.dictConfig(LoggerConfig().dict())
    return logging.getLogger(logger_name)
