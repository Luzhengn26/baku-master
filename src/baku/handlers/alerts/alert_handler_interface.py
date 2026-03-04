# Python Standard Library
from abc import ABC, abstractmethod
from typing import AnyStr

# Baku Dependencies
from baku import exceptions


class AlertHandlerInterface(ABC):
    """Interface of a alert handler."""

    def __init__(self, host=None, port=None, **kwargs):
        if host is None and port is None and not kwargs:
            raise exceptions.ProgrammingError("No connection URI")

        self.host = host
        self.port = port
        self.kwargs = kwargs

    @abstractmethod
    def send_success_alert(self, title: AnyStr, message: str, tags: list):
        pass

    @abstractmethod
    def send_failure_alert(self, title: AnyStr, message: str, tags: list):
        pass

    @abstractmethod
    def send_info_alert(self, title: AnyStr, message: str, tags: list):
        pass

    @abstractmethod
    def send_warning_alert(self, title: AnyStr, message: str, tags: list):
        pass
