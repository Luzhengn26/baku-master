# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.exceptions import DataSourceMissingColumnDataTypeException
from automation.handlers.redshift import Redshift


@pytest.mark.parametrize(
    "column_data, expected_redshift_type",
    [
        # character varying
        ({"column_type": "character varying", "character_maximum_length": 100}, "VARCHAR(100)"),
        ({"column_type": "character varying", "character_maximum_length": None}, "VARCHAR(256)"),
        # text
        ({"column_type": "text"}, "VARCHAR(256)"),
        # character
        ({"column_type": "character"}, "VARCHAR(256)"),
        # array
        ({"column_type": "array"}, "VARCHAR(MAX)"),
        # json
        ({"column_type": "json"}, "SUPER"),
        # jsonb
        ({"column_type": "jsonb"}, "SUPER"),
        # uuid
        ({"column_type": "uuid"}, "VARCHAR(36)"),
        # timestamp with time zone
        ({"column_type": "timestamp with time zone"}, "TIMESTAMPTZ"),
        # numeric with precision and scale
        ({"column_type": "numeric", "numeric_precision": 10, "numeric_scale": 2}, "NUMERIC(10, 2)"),
        # numeric with default precision and scale
        ({"column_type": "numeric", "numeric_precision": None, "numeric_scale": None}, "NUMERIC(18, 4)"),
        ({"column_type": "numeric"}, "NUMERIC(18, 4)"),  # Test missing precision/scale keys
        ({"column_type": "numeric", "numeric_precision": 20}, "NUMERIC(20, 4)"),  # Test missing scale key
        ({"column_type": "numeric", "numeric_scale": 3}, "NUMERIC(18, 3)"),  # Test missing precision key
        # user-defined
        ({"column_type": "user-defined"}, "VARCHAR(1024)"),
        # interval
        ({"column_type": "interval"}, "VARCHAR(256)"),
        # Default case - known types that should be uppercased
        ({"column_type": "integer"}, "INTEGER"),
        ({"column_type": "boolean"}, "BOOLEAN"),
        ({"column_type": "date"}, "DATE"),
        ({"column_type": "bigint"}, "BIGINT"),
        ({"column_type": "smallint"}, "SMALLINT"),
        ({"column_type": "double precision"}, "DOUBLE PRECISION"),
        ({"column_type": "real"}, "REAL"),
        # Default case - unknown type, should be uppercased
        ({"column_type": "some_custom_pg_type"}, "SOME_CUSTOM_PG_TYPE"),
    ],
)
def test_cast_column_data_type_to_redshift_valid_cases_redshift(column_data, expected_redshift_type):
    """
    Tests various valid column type mappings to Redshift types.
    """
    redshift = Redshift()

    assert redshift.cast_column_data_type_to_redshift(column_data) == expected_redshift_type


@pytest.mark.parametrize(
    "column_data, expected_error_message",
    [
        ({"column_type": "", "column_name": "test_col_empty"}, "Empty column type encountered for 'test_col_empty'"),
        (
            {"column_name": "test_col_none"},
            "Empty column type encountered for 'test_col_none'",
        ),  # "column_type" key is missing
    ],
)
def test_cast_column_data_type_to_redshift_raises_exception_redshift(column_data, expected_error_message):
    """
    Tests that missing or empty column_type raises DataSourceMissingColumnDataTypeException.
    """
    redshift = Redshift()
    with pytest.raises(DataSourceMissingColumnDataTypeException) as exc_info:
        redshift.cast_column_data_type_to_redshift(column_data)
    assert expected_error_message in str(exc_info.value)
