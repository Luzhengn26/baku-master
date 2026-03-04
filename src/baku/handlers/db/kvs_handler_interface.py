# Python Standard Library
from abc import abstractmethod

# Baku Dependencies
from baku.handlers.db import DBHandlerInterface


class KVSHandlerInterface(DBHandlerInterface):
    """Interface of a key-value-store handler"""

    @abstractmethod
    def get(self, *args):
        pass

    @abstractmethod
    def mget(self, *args):
        pass

    @abstractmethod
    def set(self, *args):
        pass

    @abstractmethod
    def mset(self, *args):
        pass
