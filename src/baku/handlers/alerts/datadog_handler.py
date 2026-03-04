"""Wrapper class of statsd from - >https://github.com/DataDog/dogstatsd-python/blob/master/statsd.py."""

# Python Standard Library
from typing import AnyStr

# Third Party Dependencies
from datadog import DogStatsd

# Baku Dependencies
from baku.handlers.alerts import AlertHandlerInterface


class DatadogHandler(DogStatsd, AlertHandlerInterface):
    """Wrapper class."""

    def __init__(self, host: AnyStr, port: AnyStr):
        """Init StatsdMetrics."""
        # Datadog host will be dynamically set via env var DD_AGENT_HOST
        # more info: https://sredocs.tech26.de/datadog/custom-metrics.html
        self.host = host
        self.port = port
        super().__init__(host=self.host, port=self.port)

    def send_success_alert(self, title, msg, tags):
        self._send_alert(title, msg, "success", tags)

    def send_failure_alert(self, title, msg, tags):
        self._send_alert(title, msg, "error", tags)

    def send_info_alert(self, title, msg, tags):
        self._send_alert(title, msg, "info", tags)

    def send_warning_alert(self, title, msg, tags):
        self._send_alert(title, msg, "warning", tags)

    def _send_alert(self, title, msg, alert_level, tags):
        """Log a message for state transition."""
        # send event to DataDog (exception isn't raised even if the host and port is wrong)
        # https://github.com/DataDog/dogstatsd-python/blob/8c6751284a58ffb8aa14fdcae4d19adff1f5d3b8/statsd.py#L244-L245
        self.event(
            title=title,
            message=msg,
            alert_type=alert_level,
            tags=tags,
        )
