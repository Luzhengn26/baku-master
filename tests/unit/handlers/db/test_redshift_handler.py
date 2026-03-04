# Python Standard Library
from unittest.mock import call

# Baku Dependencies
from baku.handlers.db import RedshiftHandler


def test_custom_statement_timeout(connection, cursor, mocker):
    handler = RedshiftHandler("test_dsn")
    handler.connection = connection

    handler.execute("select * from foo;", statement_timeout=10)
    cursor.execute.assert_has_calls(
        [
            call("SET statement_timeout = 10;"),
            call("select * from foo;", vars=None),
        ]
    )


def test_default_statement_timeout(connection, cursor, mocker):
    handler = RedshiftHandler("test_dsn")
    handler.connection = connection

    handler.execute("select * from foo;")
    cursor.execute.assert_has_calls(
        [
            call("select * from foo;", vars=None),
        ]
    )


def test_no_statement_timeout(connection, cursor, mocker):
    handler = RedshiftHandler("test_dsn")
    handler.connection = connection

    handler.execute("select * from foo;", statement_timeout=None)
    cursor.execute.assert_has_calls(
        [
            call("select * from foo;", vars=None),
        ]
    )
