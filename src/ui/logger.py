# Python Standard Library
import json
import logging
from datetime import datetime

SERVICE_NAME = "baku_ui"
log_level = "DEBUG"


def get_logger(region, environment, get_user, app_version):
    logger = logging.getLogger(SERVICE_NAME)
    logger.setLevel(log_level)

    stdout_handler = logging.StreamHandler()
    stdout_fmt = JSONFormatter()
    stdout_handler.setFormatter(stdout_fmt)
    logger.addHandler(stdout_handler)

    config = {"region": region, "environment": environment, "get_user": get_user, "app_version": app_version}

    return BakuLogger(logger, config)


class BakuLogger(logging.LoggerAdapter):
    def process(self, msg, kwargs):
        extra = kwargs.setdefault("extra", {})
        extra["region"] = self.extra.get("region")
        extra["environment"] = self.extra.get("environment")
        extra["user"] = self.extra.get("get_user")
        extra["service_version"] = self.extra.get("app_version")
        extra["action"] = kwargs.get("extra", {}).get("action", "Undefined")
        return msg, kwargs


class JSONFormatter(logging.Formatter):
    def format(self, record):
        msg = {
            "service_name": SERVICE_NAME,
            "service_version": record.service_version,
            "region": record.region,
            "environment": record.environment,
            "severity": record.levelname,
            "date": datetime.utcfromtimestamp(record.created).isoformat(),
            "user": record.user.get_id(),
            "action": record.action,
            "message": record.getMessage(),
        }
        return json.dumps(msg)
