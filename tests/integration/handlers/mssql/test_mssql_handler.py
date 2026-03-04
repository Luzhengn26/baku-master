# Python Standard Library
import datetime as dt
import decimal
import logging
from typing import Any

# Third Party Dependencies
import pyodbc
import pytest

# Baku Dependencies
from baku.handlers.db.mssql_handler import MSSQLHandler
from config import Config
from tests.integration.conftest import _convert_pyodbc_rows_to_list

TEST_CASES_WITH_DICT_OUTPUT = [
    (
        "rides.sql.jinja2",
        [
            {"visit_id": 1, "username": "vik", "phone": "123", "store_id": 11},
            {"visit_id": 2, "username": "vim", "phone": "234", "store_id": 22},
            {"visit_id": 3, "username": "vit", "phone": "567", "store_id": 33},
            {"visit_id": 4, "username": "vil", "phone": "678", "store_id": 44},
        ],
        {"chunksize": 10},
    ),
    (
        "rides.sql.jinja2",
        [
            {"visit_id": 1, "username": "vik", "phone": "123", "store_id": 11},
            {"visit_id": 2, "username": "vim", "phone": "234", "store_id": 22},
            {"visit_id": 3, "username": "vit", "phone": "567", "store_id": 33},
            {"visit_id": 4, "username": "vil", "phone": "678", "store_id": 44},
        ],
        {"chunksize": 3},
    ),
    (
        "rides.sql.jinja2",
        [
            {"visit_id": 1, "username": "vik", "phone": "123", "store_id": 11},
            {"visit_id": 2, "username": "vim", "phone": "234", "store_id": 22},
            {"visit_id": 3, "username": "vit", "phone": "567", "store_id": 33},
            {"visit_id": 4, "username": "vil", "phone": "678", "store_id": 44},
        ],
        {"chunksize": 1},
    ),
]


@pytest.mark.parametrize(
    "input_fixture, expected_rows",
    [
        (
            "various_sql_data_types.sql.jinja2",
            [
                {
                    "nullable_column": None,
                    # exact numerics
                    "bit_column": True,
                    "small_money_column": decimal.Decimal("1.2000"),
                    "money_column": decimal.Decimal("11.2200"),
                    "tinyint_column": 12,
                    "smallint_column": 122,
                    "integer_column": 1333,
                    "bigint_column": 14444444444444,
                    "decimal_column": decimal.Decimal("15.555"),
                    "numeric_column": decimal.Decimal("16.667"),
                    # Date and time
                    "date_column": dt.date(2012, 12, 30),
                    "small_datetime_column": dt.datetime(2012, 12, 31, 0, 0),
                    "datetime_column": dt.datetime(2012, 12, 20, 12, 44, 33),
                    "datetime2_column": dt.datetime(2012, 12, 21, 12, 44, 33),
                    "time_column": dt.time(14, 0),
                    # Character strings
                    "char_column": "a",
                    "varchar_column": "abcde",
                    "text_column": "A common misconception is to think that with",
                    # Unicode character strings
                    "nchar_column": "ö",
                    "nvarchar_column": "äbcdë",
                    "ntext_column": "Ä cömmön miscönception is tö think that with",
                    # Binary strings
                    "binary_column": b"\x01\x00",
                    "varbinary_column": b"\x01\x01",
                    "image_column": b"\x0f\xfb\xb1*\xa6Y",
                    # Other data types
                    "xml_column": "<person><name>John</name><age>30</age></person>",
                    "uniqueidentifier_column": "6F9619FF-8B86-D011-B42D-00C04FC964FF",
                },
                {
                    "nullable_column": 222,
                    # exact numerics
                    "bit_column": True,
                    "small_money_column": decimal.Decimal("222.2000"),
                    "money_column": decimal.Decimal("2222.2200"),
                    "tinyint_column": 12,
                    "smallint_column": 122,
                    "integer_column": 1333,
                    "bigint_column": 14444444444444,
                    "decimal_column": decimal.Decimal("2.555"),
                    "numeric_column": decimal.Decimal("266.333"),
                    # Date and time
                    "date_column": dt.date(2012, 12, 30),
                    "small_datetime_column": dt.datetime(1900, 1, 1, 11, 0),
                    "datetime_column": dt.datetime(2012, 12, 20, 12, 44, 33, 150000),
                    "datetime2_column": dt.datetime(9999, 12, 31, 12, 44, 33, 999999),
                    "time_column": dt.time(00, 00),
                    # Character strings
                    "char_column": "a",
                    "varchar_column": "abcde",
                    "text_column": "A common misconception is to think that with",
                    # Unicode character strings
                    "nchar_column": "ö",
                    "nvarchar_column": "äbcdë",
                    "ntext_column": "Ä cömmön miscönception is tö think that with",
                    # Binary strings
                    "binary_column": b"\x01\x00",
                    "varbinary_column": b"\x01\x01",
                    "image_column": b"\x0f\xfb\xb1*\xa6Y",
                    # Other data types
                    "xml_column": "<person><name>John</name><age>30</age></person>",
                    "uniqueidentifier_column": "6F9619FF-8B86-D011-B42D-00C04FC964FF",
                },
            ],
        )
    ],
)
def test_mssql_handler_execute_method_sql_specific_data_types(
    input_fixture: str,
    expected_rows: list[dict[str, Any]],
    config: Config,
    setup_and_reset_mssql_db,
    random_schema: str,
    logger: logging.Logger,
) -> None:
    """
    Test extraction of various data types
    A list of supported by SQL server data types is provided
    here: https://learn.microsoft.com/en-us/sql/t-sql/data-types/data-types-transact-sql?view=sql-server-ver16

    The types mapping in pyodbc https://github.com/mkleehammer/pyodbc/wiki/Data-Types
    Some of the data types are not
    """

    mssql_handler = config.secrets_handler.get_service("mssql_source_db", config.env_config)
    with setup_and_reset_mssql_db(fixtures_for_setup=[(input_fixture, None)]):
        query = f"select * from {random_schema}.various_sql_data_types"
        result_rows = mssql_handler.execute(query)
        result_list = _convert_pyodbc_rows_to_list(result_rows)
        assert result_list == expected_rows

    mssql_handler.close()


@pytest.mark.parametrize(
    "input_fixture, expected_rows",
    [
        (
            "sales.sql.jinja2",
            [
                {
                    "product_id": 1,
                    "sales": decimal.Decimal("22.20"),
                    "update_date": dt.datetime(2023, 11, 8, 10, 1, 31, 123456),
                },
                {
                    "product_id": 2,
                    "sales": decimal.Decimal("22.20"),
                    "update_date": dt.datetime(2023, 11, 8, 10, 1, 31, 123456),
                },
                {
                    "product_id": 3,
                    "sales": decimal.Decimal("44.40"),
                    "update_date": dt.datetime(2023, 11, 8, 10, 1, 31, 123456),
                },
            ],
        )
    ],
)
def test_verify_if_the_microseconds_precession_is_cut(
    input_fixture: str,
    expected_rows: list[dict[str, Any]],
    config: Config,
    setup_and_reset_mssql_db,
    random_schema: str,
    logger: logging.Logger,
) -> None:
    """
    Test that verifies, that the microseconds precession is cut by pyodbc during the translation of the source
    DATETIME2 field to native python datetime.datetime type
    raw: 2023-11-08 10:01:31.12345678 -> 2023-11-08 10:01:31.123456 (python dt.datetime)
    raw: 2023-11-08 10:01:31.1234567  -> 2023-11-08 10:01:31.123456 (python dt.datetime)
    raw: 2023-11-08 10:01:31.123456   -> 2023-11-08 10:01:31.123456 (python dt.datetime)
    """
    mssql_handler = config.secrets_handler.get_service("mssql_source_db", config.env_config)
    with setup_and_reset_mssql_db(fixtures_for_setup=[(input_fixture, None)]):
        query = f"""SELECT * FROM [{random_schema}].[sales]"""
        result_rows = mssql_handler.execute(query)
        result_list = _convert_pyodbc_rows_to_list(result_rows)
        assert result_list == expected_rows

    mssql_handler.close()


@pytest.mark.parametrize("input_fixture, expected_rows, fetch_method_kwargs", TEST_CASES_WITH_DICT_OUTPUT)
def test_mssql_handler_execute_method(
    input_fixture: str,
    expected_rows: list[dict[str, Any]],
    fetch_method_kwargs: dict[str, Any],
    config: Config,
    setup_and_reset_mssql_db,
    random_schema: str,
    logger: logging.Logger,
) -> None:
    """Test all fetch methods of MSSQLHandler when we request the output as is dict"""
    mssql_handler = config.secrets_handler.get_service("mssql_source_db", config.env_config)

    with setup_and_reset_mssql_db(fixtures_for_setup=[(input_fixture, None)]):
        query = f"select * from {random_schema}.rides"
        result_rows = mssql_handler.execute(query, **fetch_method_kwargs)
        result_list = _convert_pyodbc_rows_to_list(result_rows)
        assert result_list == expected_rows

    mssql_handler.close()


@pytest.mark.parametrize(
    "query, expected_error",
    [
        ("select * from non_existing_table", pyodbc.ProgrammingError),
        ("None", pyodbc.ProgrammingError),
        ("sele * from invalid_query", pyodbc.ProgrammingError),
        (None, ValueError),
        ("", ValueError),
    ],
)
def test_mssql_handler_execute_raises_exception(
    query: str,
    expected_error: type(Exception),
    config: Config,
    logger: logging.Logger,
) -> None:
    """
    Test execute method of MSSQLHandler.
    Ensure that exception is raised when an incorrect sql expression is passed
    """
    mssql_handler = config.secrets_handler.get_service("mssql_source_db", config.env_config)
    with pytest.raises(expected_error):
        list(mssql_handler.execute(query))
    mssql_handler.close()


@pytest.mark.parametrize(
    "input_fixture, expected_rows, fetch_method_kwargs",
    TEST_CASES_WITH_DICT_OUTPUT,
)
def test_mssql_handlers_do_not_affect_each_other(
    input_fixture: str,
    expected_rows: list[dict[str, Any]],
    fetch_method_kwargs: dict[str, Any],
    config: Config,
    setup_and_reset_mssql_db,
    random_schema: str,
    logger: logging.Logger,
) -> None:
    """
    Test that two and more instances of sql server handler do not affect each other,
    namely the connections created in the instances of the handler are different
    """
    mssql_handler_a = config.secrets_handler.get_service("mssql_source_db", config.env_config)
    mssql_handler_b = config.secrets_handler.get_service("mssql_source_db", config.env_config)

    # assert that initially all connections are None
    assert MSSQLHandler.connection is None
    assert mssql_handler_a.connection is None
    assert mssql_handler_b.connection is None
    assert mssql_handler_a.connection == mssql_handler_b.connection

    with setup_and_reset_mssql_db(fixtures_for_setup=[(input_fixture, None)]):
        query = f"select * from {random_schema}.rides"

        result_a = mssql_handler_a.execute(query, **fetch_method_kwargs)
        result_b = mssql_handler_b.execute(query, **fetch_method_kwargs)

        result_list_a = _convert_pyodbc_rows_to_list(result_a)
        result_list_b = _convert_pyodbc_rows_to_list(result_b)

        # check that the handlers return a correct output
        assert result_list_a == expected_rows
        assert result_list_b == expected_rows

        # check that connections between two handlers are independent
        assert MSSQLHandler.connection is None
        assert mssql_handler_a.connection is not None
        assert mssql_handler_b.connection is not None
        assert mssql_handler_a != mssql_handler_b

    mssql_handler_a.close()
    mssql_handler_b.close()


def test_mssql_handlers_open_and_close_connection_method(config: Config, logger: logging.Logger) -> None:
    """
    Test the connect method of MSSQLHandler.
    Ensure that the connection is cached within the instance of MSSQLHandler class.
    Check that the connection is reset properly after calling close method
    """
    mssql_handler = config.secrets_handler.get_service("mssql_source_db", config.env_config)

    assert mssql_handler.connection is None
    con1 = mssql_handler.connect()
    con2 = mssql_handler.connect()
    assert mssql_handler.connection is not None
    assert con1 is not None
    assert con1 == mssql_handler.connection
    assert isinstance(con1, pyodbc.Connection)
    assert con1 == con2
    mssql_handler.close()
    assert mssql_handler.connection is None


def test_mssql_handlers_close_connection_method(config: Config, logger: logging.Logger) -> None:
    """Test the close method of MSSQLHandler"""
    mssql_handler = config.secrets_handler.get_service("mssql_source_db", config.env_config)

    assert mssql_handler.connection is None
    con = mssql_handler.connect()
    assert mssql_handler.connection is not None
    assert con is not None
    assert con == mssql_handler.connection
    assert isinstance(con, pyodbc.Connection)
    mssql_handler.close()
    assert mssql_handler.connection is None
    mssql_handler.close()
