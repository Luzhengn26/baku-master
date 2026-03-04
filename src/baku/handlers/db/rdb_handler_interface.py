# Python Standard Library
from abc import abstractmethod
from collections.abc import Callable

# Baku Dependencies
from baku.handlers.db import DBHandlerInterface


class RDBHandlerInterface(DBHandlerInterface):
    """Interface of a relational database handler"""

    @abstractmethod
    def commit(self):
        pass

    @abstractmethod
    def rollback(self):
        pass

    @abstractmethod
    def execute(self, query: str, vars=None, **kwargs):
        pass

    @abstractmethod
    def copy_from(
        self,
        file_path: str,
        dest_table: str,
        sep: str = "\t",
        format: str | None = None,
        quote: str = "",
        null: str = "\\N",
        escape: str = "\\",
        header: bool = True,
        encoding: str = "UTF8",
        compression: str | None = None,
        size: int = 8192,
        truncate: bool = False,
        columns: tuple[str] | None = None,
        autocommit: bool = True,
        open_fn: Callable = open,
        copy_args: list[str] | None = None,
    ):
        pass

    @abstractmethod
    def duplicate_table(self, table_name, new_table_name, autocommit=True):
        pass

    @abstractmethod
    def append_from(
        self,
        source_table: str,
        dest_table: str,
        cols: list[str] | None = None,
        col_exprs: list[str] | None = None,
        autocommit: bool = True,
    ):
        pass
