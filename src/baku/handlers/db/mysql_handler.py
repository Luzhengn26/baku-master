"""
Minimal MySQL handler so we can use connection and cursor directly in a job

"""

# Third Party Dependencies
import MySQLdb
from MySQLdb import cursors

# Baku Dependencies
from baku import exceptions
from baku.handlers.db import DBHandlerInterface


class MySQLHandler(DBHandlerInterface):
    driver = "MySQL"

    def connect(self):
        try:
            # dsn is a dict of connection options here
            # SSDictCursor is a server side cursor
            connection = MySQLdb.connect(**self.dsn, cursorclass=cursors.SSDictCursor, multi_statements=True)
        except Exception as err:
            raise exceptions.ConnectionError(f"Can't connect to database: {err}") from err
        return connection

    def close(self):
        # will close manually but this method is required by the interface
        pass
