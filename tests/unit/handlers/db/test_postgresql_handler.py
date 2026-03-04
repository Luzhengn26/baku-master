# Python Standard Library
from unittest.mock import call

# Baku Dependencies
from baku.handlers.db import PostgreSQLHandler


def test_custom_statement_timeout(connection, cursor):
    handler = PostgreSQLHandler("test_dsn")
    handler.connection = connection

    handler.execute("select * from foo;", statement_timeout=10)
    cursor.execute.assert_has_calls(
        [
            call("SET statement_timeout = 10;"),
            call("select * from foo;", vars=None),
        ]
    )


def test_default_statement_timeout(connection, cursor):
    handler = PostgreSQLHandler("test_dsn")
    handler.connection = connection

    handler.execute("select * from foo;")
    cursor.execute.assert_has_calls(
        [
            call("SET statement_timeout = 300000;"),
            call("select * from foo;", vars=None),
        ]
    )


def test_no_statement_timeout(connection, cursor):
    handler = PostgreSQLHandler("test_dsn")
    handler.connection = connection

    handler.execute("select * from foo;", statement_timeout=None)
    cursor.execute.assert_has_calls(
        [
            call("select * from foo;", vars=None),
        ]
    )


def test_labels_in_statements(connection, cursor):
    handler = PostgreSQLHandler("test_dsn")
    handler.connection = connection
    handler.labels = {"team": "dwh", "foo": "bar"}

    handler.execute("select * from foo;", statement_timeout=10)
    cursor.execute.assert_has_calls(
        [
            call("SET statement_timeout = 10;"),
            call('-- {"team": "dwh", "foo": "bar"} \nselect * from foo;', vars=None),
        ]
    )
