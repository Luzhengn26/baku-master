# Python Standard Library
import re
import uuid

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.exceptions import BakuError
from baku.jobs.transform_raw_file.readers.csv_raw_file_reader import _decode, read


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "line": [1, "abc", "", "2021-12-31"],
            "nullchar": "",
            "fields": ["id", "name", "null_col", "dt"],
            "expected_result_decoded": {"id": 1, "name": "abc", "null_col": None, "dt": "2021-12-31"},
        }
    ],
)
def test_csv_raw_file_decode(test_set):
    decoded, _ = _decode(test_set["line"], test_set["nullchar"], test_set["fields"])
    assert decoded == test_set["expected_result_decoded"]


@pytest.mark.parametrize(
    "test_set",
    [
        # (1) Standard multi-row source file. Input has priority over 'header' to define schema.
        {
            "file_uri": "source_file.csv",
            "file_data": "id\tname\tnull_col\tdt\n" "1\tabc\t\t2021-12-31\n" "2\tdef\t\t2022-01-01\n",
            "header": True,
            "fields": ["id", "name", "null_col", "date"],
            "input_config": {"delimiter": "\t", "quotechar": '"', "quoting": 0, "nullchar": "", "strict_schema": True},
            "expected_result_decoded": [
                {"id": "1", "name": "abc", "null_col": None, "date": "2021-12-31"},
                {"id": "2", "name": "def", "null_col": None, "date": "2022-01-01"},
            ],
        },
        # (2) Source file with include_source column option
        {
            "file_uri": "source_file.csv",
            "file_data": "id\tname\tnull_col\tdt\n" "1\tabc\t\t2021-12-31\n",
            "header": True,
            "fields": ["id", "name", "null_col", "dt"],
            "input_config": {"delimiter": "\t", "quotechar": '"', "quoting": 0, "nullchar": "", "include_source": True},
            "expected_result_decoded": [{"id": "1", "name": "abc", "null_col": None, "dt": "2021-12-31"}],
        },
        # (3) Source file with a header
        {
            "file_uri": "source_file.csv",
            "file_data": "id\tname\tnull_col\tdt\n" "1\tabc\t\t2021-12-31\n" "2\tdef\t\t2022-01-01\n",
            "header": True,
            "fields": [],
            "input_config": {"delimiter": "\t", "quotechar": '"', "quoting": 0, "nullchar": "", "include_source": True},
            "expected_result_decoded": [
                {"id": "1", "name": "abc", "null_col": None, "dt": "2021-12-31"},
                {"id": "2", "name": "def", "null_col": None, "dt": "2022-01-01"},
            ],
        },
        # (4) Source file without a header
        {
            "file_uri": "source_file.csv",
            "file_data": "1\tabc\t\t2021-12-31\n" "2\tdef\t\t2022-01-01\n",
            "header": False,
            "fields": ["id", "name", "null_col", "dt"],
            "input_config": {"delimiter": "\t", "quotechar": '"', "quoting": 0, "nullchar": "", "include_source": True},
            "expected_result_decoded": [
                {"id": "1", "name": "abc", "null_col": None, "dt": "2021-12-31"},
                {"id": "2", "name": "def", "null_col": None, "dt": "2022-01-01"},
            ],
        },
        # (5) Source file with quoted field containing delimiter
        {
            "file_uri": "source_file.csv",
            "file_data": "id\tname\tnull_col\tdt\n" '1\t"ab\tc"\t\t2021-12-31\n',
            "header": True,
            "fields": ["id", "name", "null_col", "dt"],
            "input_config": {"delimiter": "\t", "quotechar": '"', "quoting": 0, "nullchar": "", "include_source": True},
            "expected_result_decoded": [{"id": "1", "name": "ab\tc", "null_col": None, "dt": "2021-12-31"}],
        },
        # (6) Source file with single quoted text field - switch off quoting ("quoting": 3 # csv.QUOTE_NONE)
        {
            "file_uri": "source_file.csv",
            "file_data": "id\tname\tnull_col\tdt\n" '1\t"abc\t\t2021-12-31\n',
            "header": True,
            "fields": ["id", "name", "null_col", "dt"],
            "input_config": {"delimiter": "\t", "quotechar": '"', "quoting": 3, "nullchar": "", "include_source": True},
            "expected_result_decoded": [{"id": "1", "name": '"abc', "null_col": None, "dt": "2021-12-31"}],
        },
        # (7) Empty file
        {
            "file_uri": "source_file.csv",
            "file_data": "",
            "header": True,
            "fields": ["id", "name", "null_col", "dt"],
            "input_config": {"delimiter": "\t", "quotechar": '"', "quoting": 3, "nullchar": "", "include_source": True},
            "expected_result_decoded": [],
        },
        # (8) File with NULL byte
        {
            "file_uri": "source_file.csv",
            "file_data": "id\tname\tnull_col\tdt\n" "1\tabc\x00\t\t2021-12-31\n",
            "header": True,
            "fields": ["id", "name", "null_col", "dt"],
            "input_config": {
                "delimiter": "\t",
                "quotechar": '"',
                "quoting": 3,
                "nullchar": "",
                "ignore_null_byte": True,
            },
            "expected_result_decoded": [{"id": "1", "name": "abc ", "null_col": None, "dt": "2021-12-31"}],
        },
        # (9) Source file with less columns than input fields
        {
            "file_uri": "source_file.csv",
            "file_data": "id\tname\tnull_col\n" "1\tabc\t\n" "2\tdef\t\n",
            "header": True,
            "fields": ["id", "name", "null_col", "dt"],
            "input_config": {"delimiter": "\t", "quotechar": '"', "quoting": 0, "nullchar": "", "include_source": True},
            "expected_result_decoded": [
                {"id": "1", "name": "abc", "null_col": None},
                {"id": "2", "name": "def", "null_col": None},
            ],
        },
        # (10) Source file with more columns than input fields
        {
            "file_uri": "source_file.csv",
            "file_data": "id\tname\tnull_col\tdt\n" "1\tabc\t\t2021-12-31\n" "2\tdef\t\t2022-01-01\n",
            "header": True,
            "fields": ["id", "name", "null_col"],
            "input_config": {"delimiter": "\t", "quotechar": '"', "quoting": 0, "nullchar": "", "include_source": True},
            "expected_result_decoded": [
                {"id": "1", "name": "abc", "null_col": None},
                {"id": "2", "name": "def", "null_col": None},
            ],
        },
        # (11) Source file with quote inside quotes escaped by escapechar
        {
            "file_uri": "source_file.csv",
            "file_data": """id\tname\tnull_col\tdt\n""" """1\tabc\"\t\t2021-12-31\n""",
            "header": True,
            "fields": ["id", "name", "null_col"],
            "input_config": {
                "delimiter": "\t",
                "quotechar": '"',
                "quoting": 1,
                "nullchar": "",
                "escapechar": "\\",
                "include_source": True,
            },
            "expected_result_decoded": [
                {"id": "1", "name": """abc\"""", "null_col": None},
            ],
        },
    ],
)
def test_csv_raw_file_read(test_set, storage_handler, logger):
    storage_handler.read_data = test_set["file_data"]
    batch_id = str(uuid.uuid4())
    decoded = [
        decoded
        for decoded, _ in read(
            test_set["file_uri"],
            storage_handler,
            lambda _: None,
            batch_id,
            logger,
            test_set["header"],
            test_set["fields"],
            **test_set["input_config"],
        )
    ]

    # Add dynamic columns to expected result
    for item in test_set["expected_result_decoded"]:
        item["batch_id"] = batch_id
        if test_set["input_config"].get("include_source"):
            item["etl_source_file"] = test_set["file_uri"]

    assert decoded == test_set["expected_result_decoded"]


@pytest.mark.parametrize(
    "test_set",
    [
        # (1) Source file with less columns than input fields
        {
            "file_uri": "source_file.csv",
            "file_data": "id\tname\tnull_col\n" "1\tabc\t\n" "2\tdef\t\n",
            "header": True,
            "fields": ["id", "name", "null_col", "dt"],
            "input_config": {"delimiter": "\t", "quotechar": '"', "quoting": 0, "nullchar": "", "strict_schema": True},
        },
        # (2) Source file with more columns than input fields
        {
            "file_uri": "source_file.csv",
            "file_data": "id\tname\tnull_col\tdt\n" "1\tabc\t\t2021-12-31\n" "2\tdef\t\t2022-01-01\n",
            "header": True,
            "fields": ["id", "name", "null_col"],
            "input_config": {"delimiter": "\t", "quotechar": '"', "quoting": 0, "nullchar": "", "strict_schema": True},
        },
    ],
)
def test_csv_raw_file_read_strict_schema_exception(test_set, storage_handler, logger):
    storage_handler.read_data = test_set["file_data"]
    expected_error_message = f"CSV source file doesn't match the schema: {test_set['fields']}"
    with pytest.raises(BakuError, match=re.escape(expected_error_message)):
        _ = next(
            read(
                test_set["file_uri"],
                storage_handler,
                lambda _: None,
                str(uuid.uuid4()),
                logger,
                test_set["header"],
                test_set["fields"],
                **test_set["input_config"],
            )
        )
