# Python Standard Library
from abc import ABC, abstractmethod

# Baku Dependencies
from baku import exceptions


class DBHandlerInterface(ABC):
    """Interface of a database handler"""

    CHUNKSIZE = 100000
    STATEMENT_TIMEOUT = 300000

    def __init__(self, dsn=None, **kwargs):
        if dsn is None and not kwargs:
            raise exceptions.ProgrammingError("No connection URI")

        self.dsn = dsn
        self.kwargs = kwargs

    @abstractmethod
    def connect(self):
        pass

    @abstractmethod
    def close(self):
        pass
