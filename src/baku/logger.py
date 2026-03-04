# Python Standard Library
import json
import logging
import logging.config
import os
from datetime import UTC, datetime

# Baku Dependencies
from baku import __version__, exceptions
from baku.utils import yaml


class JSONFormatter(logging.Formatter):
    """Logging formatter used to generate JSON-formatted logging messages"""

    def format(self, record):
        # build log record object with base mandatory params
        message = record.__dict__.copy()
        message.update(
            {
                "service_name": "baku",
                "service_version": __version__,
                "environment": getattr(record, "environment", None),
                "context": getattr(record, "context", None),
                "severity": record.levelname,
                "date": datetime.fromtimestamp(record.created, UTC).replace(tzinfo=None).isoformat(),
                "exception_class": str(record.exc_info[0]) if record.exc_info else None,
                "exception_object": repr(record.exc_info[1]) if record.exc_info else None,
                "exception_message": record.exc_text,
            }
        )

        # remove unwanted/repeated values from record
        key_blacklist = [
            "name",
            "levelname",
            "levelno",
            "asctime",
            "msg",
            "created",
            "exc_info",
            "exc_text",
        ]
        for key in key_blacklist:
            message.pop(key, None)

        # generate minified JSON string
        msg = json.dumps(message, separators=(",", ":"))

        return msg


class BakuLoggerAdapter(logging.LoggerAdapter):
    """
    logging.LoggerAdapter's process method overwrites any preexisting kwargs["extra"] by default,
    not allowing it to be nested while preserving the child logger's extra parameters (present in
    kwargs["extra"]).

    Not sure if a bug or simply a different use-case, but it seems that their intention is for
    these to be nested anyway:
    https://github.com/python/cpython/commit/1bbd482bcf6ea36bfe488f868810ffe110238ae1

    Here we override logging.LoggerAdapter.process(), allowing adapters to be nested without
    overwriting their `extra` kwarg.
    """

    def process(self, msg, kwargs):
        # make sure we don't overwrite kwargs["extra"] if it exists
        kwargs["extra"] = {**self.extra, **kwargs.get("extra", {})}
        return msg, kwargs


class InfoAndDebugFilter(logging.Filter):
    def filter(self, record):
        return record.levelno in (logging.DEBUG, logging.INFO)


def parse_logging_config(config_file: str, log_dir: str | None = None, elk_addr: str | None = None) -> dict:
    # TODO: docstring with logging config specification
    if not os.path.exists(config_file):
        raise exceptions.InvalidArgumentError(f"Provided logging config file does not exist: {config_file}")

    logging_config = yaml.parse_yaml(config_file)

    # replace variables in config
    # we need to replace these:
    # - (RotatingFileHandler) - filename: {log_dir}
    # - (ELKHandler) - port: {elk_port}
    # - (ELKHandler) - host: {elk_host}
    for handler in logging_config["handlers"]:
        if "RotatingFileHandler" in logging_config["handlers"][handler]["class"]:
            filename = logging_config["handlers"][handler]["filename"].format(log_dir=log_dir)
            logging_config["handlers"][handler]["filename"] = os.path.abspath(filename)
        if "ELKHandler" in logging_config["handlers"][handler]["class"]:
            if not elk_addr.split(":")[-1].isnumeric():
                raise exceptions.InvalidArgumentError(f"Invalid value for ELK_ADDR: {elk_addr}")
            elk_host = ":".join(elk_addr.split(":")[:-1])
            elk_port = "".join(elk_addr.split(":")[-1:])
            host = logging_config["handlers"][handler]["host"].format(elk_host=elk_host)
            port = int(logging_config["handlers"][handler]["port"].format(elk_port=elk_port))
            logging_config["handlers"][handler]["host"] = host
            logging_config["handlers"][handler]["port"] = port

    return logging_config


def config_logger(
    config_file: str,
    log_dir: str | None = None,
    elk_addr: str | None = None,
    name: str | None = None,
):
    """Configure the root logger, ensuring the `context` parameter is present.

    Returns a BakuLoggerAdapter instance that wraps the root logger, adding `name` as the `context`
    parameter.
    """

    # configure root logger
    logging_config = parse_logging_config(config_file, log_dir, elk_addr)
    logging.config.dictConfig(logging_config)

    return logging_config


def get_logger(name: str, level: int | None = None):
    if level is None:
        level = logging.root.level

    logger = logging.getLogger(name)
    logger.setLevel(level)

    # add the environment parameter as extra context
    return BakuLoggerAdapter(logger, {"context": name})


def wrap_logger(logger: logging.LoggerAdapter, **kwargs):
    """Wrap an existing logger in a BakuLoggerAdapter with some additional context"""

    return BakuLoggerAdapter(logger, kwargs)
