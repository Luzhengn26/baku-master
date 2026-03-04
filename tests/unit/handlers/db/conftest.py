# Third Party Dependencies
import psycopg2
import pytest


@pytest.fixture
def connection(cursor, mocker):
    connection = mocker.Mock(spec=psycopg2.extensions.connection)
    connection.cursor = lambda *args, **kwargs: cursor
    return connection


@pytest.fixture
def cursor(mocker):
    return mocker.Mock(spec=psycopg2.extensions.cursor)
