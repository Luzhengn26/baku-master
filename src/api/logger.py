"""Logging module configuration."""

# Python Standard Library
import logging
import logging.config

# Third Party Dependencies
from pydantic import BaseModel


class LoggerConfig(BaseModel):
    """Logging configuration."""

    LOG_FORMAT: str = "[n26/baku-api] [%(asctime)s] [%(levelname)s] [%(threadName)s] [%(name)s] %(message)s"
    LOG_LEVEL: str = "INFO"

    # Logging config
    version: int = 1
    exc_info: bool = True
    # disable_existing_loggers: bool = False
    formatters: dict[str, dict[str, str]] = {
        "default": {"format": LOG_FORMAT},
    }
    handlers: dict[str, dict[str, str]] = {
        "default": {
            "formatter": "default",
            "class": "logging.StreamHandler",
            "stream": "ext://sys.stdout",
        },
    }
    loggers: dict[str, dict[str, list[str] | str | bool]] = {
        "api": {"handlers": ["default"], "level": LOG_LEVEL, "propagate": False},
        "permissions": {"handlers": ["default"], "level": LOG_LEVEL, "propagate": False},
    }


def get_logger(logger_name: str) -> logging.Logger:
    """Get logger by name.

    Args:
        logger_name (str): name of the logger

    Returns:
        logging.Logger: logger
    """
    logging.config.dictConfig(LoggerConfig().model_dump())
    return logging.getLogger(logger_name)
