# Python Standard Library
import logging
from collections.abc import Generator

# Third Party Dependencies
import pyodbc

# Baku Dependencies
from baku import exceptions
from baku.handlers.db import DBHandlerInterface


class MSSQLHandler(DBHandlerInterface):
    driver: str = "MSSQL"
    connection: pyodbc.Connection | None = None
    DEFAULT_QUERY_TIMEOUT: int = 1200  # 20 minutes, default timeout on query, if nothing is provided in _execute method
    DEFAULT_LOGIN_TIMEOUT: int = 600  # 10 minutes, timeout on login

    def __init__(
        self,
        *args,
        login_timeout: int | None = None,
        logger: logging.Logger | None = None,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.logger = logger if logger else logging.getLogger(__name__)

        # An integer login timeout in seconds, used to set the SQL_ATTR_LOGIN_TIMEOUT
        # attribute of the connection.  The default is 0 which means the database's
        # default timeout, if any, is used.
        self.login_timeout = int(login_timeout) if login_timeout is not None else self.DEFAULT_LOGIN_TIMEOUT

    def connect(self):
        if not self.connection:
            try:
                # the timeout during the connection
                self.connection = pyodbc.connect(self.dsn, timeout=self.login_timeout, **self.kwargs)
            except Exception as e:
                self.logger.error(f"Can't connect to the database: {e}", exc_info=True)
                raise exceptions.ConnectionError(f"Can't connect to the database: {e}") from e

        return self.connection

    def execute(
        self,
        query: str,
        query_params: tuple = (),
        autocommit: bool = True,
        query_timeout: int = 1200,
        chunksize: int = 10000,
    ) -> Generator[pyodbc.Row]:
        if not query:
            raise ValueError(f"The query: {query} is empty, nothing to execute")

        conn = self.connect()
        conn.autocommit = autocommit
        # the timeout on the queries is set through an attribute of connection, it is applied to all the
        # cursors within this pipeline
        conn.timeout = query_timeout if query_timeout is not None else self.DEFAULT_QUERY_TIMEOUT

        cur = conn.cursor()
        try:
            cur.execute(query, *query_params)
        except Exception as e:
            self.logger.error(f"Failed to run a query: {e}", exc_info=True)
            self.rollback()
            raise e

        try:
            while True:
                chunk = cur.fetchmany(chunksize)
                if not chunk:
                    break
                yield from chunk
        except pyodbc.ProgrammingError as e:
            self.logger.error("Attempting to fetch results for query with no expected results.", exc_info=True)
            raise exceptions.ProgrammingError("Attempting to fetch results for query with no expected results.") from e
        except pyodbc.Error as e:
            self.logger.error(f"Unexpected error when trying to fetch from cursor: {e}", exc_info=True)
            raise exceptions.SQLQueryError(
                f"Unexpected error when trying to fetch from cursor: {e}", sql_state=e
            ) from e
        except Exception as e:
            self.logger.error(f"Unexpected error when trying to fetch from cursor: {e}", exc_info=True)
            raise exceptions.SQLQueryError(f"Unexpected error when trying to fetch from cursor: {e}") from e

    def close(self):
        if self.connection:
            try:
                if hasattr(self.connection, "connected") and self.connection.connected:
                    self.connection.close()
                else:
                    self.logger.warning("Connection is already closed, nothing to close")
            except Exception as e:
                self.logger.error(f"Failed to close the connection: {e}", exc_info=e)
                raise exceptions.ConnectionError(f"Failed to close the connection: {e}") from e
            finally:
                self.connection = None
        else:
            self.logger.warning("No connection present, nothing to close")

    def commit(self):
        if self.connection:
            try:
                self.connection.commit()
            except Exception as e:
                self.logger.error(f"Failed to commit the connection: {e}", exc_info=True)
                raise exceptions.ConnectionError("Failed to commit the connection") from e
        else:
            self.logger.error("No connection present to commit a transaction")
            raise exceptions.ConnectionError("No connection present to commit a transaction")

    def rollback(self):
        if self.connection:
            try:
                self.connection.rollback()
            except Exception as e:
                self.logger.error(f"Failed to rollback the connection: {e}", exc_info=True)
                raise exceptions.ConnectionError("Failed to rollback the connection") from e
        else:
            self.logger.error("No connection present to rollback a transaction")
            raise exceptions.ConnectionError("No connection present to rollback a transaction")
