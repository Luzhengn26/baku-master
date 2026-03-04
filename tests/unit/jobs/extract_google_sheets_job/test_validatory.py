# Python Standard Library
from copy import deepcopy

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.jobs.extract_google_sheets_job.validator import (
    verify_column_names,
    verify_constraint_types,
    verify_header_types,
    verify_input_columns,
    verify_record_by_record_types,
    verify_records_by_null_constraints,
    verify_records_by_pk_constraints,
)

records = [
    {
        "wizard_id": "int",
        "wizard_type": "text",
        "wizard": "text",
        "opening_date": "date",
        "closing_date": "date",
        "wands": "int",
    },
    {
        "wizard_id": "PRIMARY KEY",
        "wizard_type": "NOT NULL",
        "wizard": "NOT NULL",
        "opening_date": "NOT NULL",
        "closing_date": "NOT NULL",
        "wands": "",
    },
    {
        "wizard_id": "Wizard ID",
        "wizard_type": "Wizard Type",
        "wizard": "Wizard Name",
        "opening_date": "Arrival",
        "closing_date": "Departure",
        "wands": "Wands",
    },
    {
        "wizard_id": 1,
        "wizard_type": "Pure Blood",
        "wizard": "Harry Potter",
        "opening_date": "2021-07-31",
        "closing_date": "2021-08-01",
        "wands": 4,
    },
    {
        "wizard_id": 2,
        "wizard_type": "Pure Blood",
        "wizard": "Ron Weasley",
        "opening_date": "2021-07-31",
        "closing_date": "2021-08-01",
        "wands": "",
    },
    {
        "wizard_id": 3,
        "wizard_type": "Mud Blood",
        "wizard": "Hermione Granger",
        "opening_date": "2021-07-31",
        "closing_date": "2021-08-01",
        "wands": None,
    },
    {
        "wizard_id": 4,
        "wizard_type": "Pure Blood",
        "wizard": "Albus Dumbledor",
        "opening_date": "2021-07-31",
        "closing_date": "2021-08-01",
        "wands": None,
    },
    {
        "wizard_id": 5,
        "wizard_type": "Half Blood",
        "wizard": "Severus Snape",
        "opening_date": "2021-07-31",
        "closing_date": "2021-08-01",
        "wands": 2,
    },
]

# table structure looks like:
"""
---------------------------------------------------------------------------------------------
|'wizard_id'  |'wizard_type'|'wizard'          |'opening_date'|'closing_date'|'wands'       |
|'int'        |'text'       |'text'            |'date'        |'date'        |'int'         |
|'PRIMARY KEY'|'NOT NULL'   |'NOT NULL'        |'NOT NULL'    |'NOT NULL'    |              |
|'Wizard ID'  |'Wizard Type'|'Wizard Name'.    |'Arrival'     |'Departure'   |'Wands'       |
|-------------|-------------|------------------|--------------|--------------|--------------|
|1            |'Pure Blood' |'Harry Potter'.   |'2021-07-31'  |'2021-08-01'  |              |
|2            |'Pure Blood' |'Ron Weasley'.    |'2021-07-31'  |'2021-08-01'  |1             |
|3            |'Mud Blood'  |'Hermione Granger'|'2021-07-31'  |'2021-08-01'  |              |
|4            |'Pure Blood' |'Albus Dumbledor' |'2021-07-31'  |'2021-08-01'  |              |
|5            |'Half Blood' |'Severus Snape'   |'2021-07-31'  |'2021-08-01'  |2             |
---------------------------------------------------------------------------------------------
"""


@pytest.mark.parametrize(
    "records, num_header_rows",
    [(records, 4)],
)
def test_verify_records_by_null_constraints_none(records, num_header_rows):
    """Testing null constraints."""
    records_copy_1 = deepcopy(records)
    records_copy_1[-1]["wizard_id"] = None
    test_null_constraint_results = verify_records_by_null_constraints(records_copy_1, num_header_rows)
    # because the error is at 9th row and 1st column
    assert test_null_constraint_results == {"verified": False, "wrong_values": [(9, 1)]}


@pytest.mark.parametrize(
    "records, num_header_rows",
    [(records, 4)],
)
def test_verify_records_by_null_constraints_empty(records, num_header_rows):
    """Testing null constraints."""
    records_copy_1 = deepcopy(records)
    records_copy_1[-1]["wizard_id"] = ""
    test_null_constraint_results = verify_records_by_null_constraints(records_copy_1, num_header_rows)
    # because the error is at 9th row and 1st column
    assert test_null_constraint_results == {"verified": False, "wrong_values": [(9, 1)]}


@pytest.mark.parametrize(
    "records, num_header_rows",
    [(records, 4)],
)
def test_verify_records_by_pk_constraints(records, num_header_rows):
    """Testing primary key constraints."""
    records_copy_1 = deepcopy(records)
    records_copy_1[-1]["wizard_id"] = None
    test_pk_constraint_results = verify_records_by_pk_constraints(records_copy_1, num_header_rows)
    # because the error is at 9th row and 1st column
    assert test_pk_constraint_results == {"verified": False, "wrong_values": [(9, 1)]}


@pytest.mark.parametrize(
    "records, num_header_rows",
    [(records, 4)],
)
def test_verify_record_by_record_types_1(records, num_header_rows):
    """Testing records by record types."""
    records_copy_1 = deepcopy(records)
    records_copy_1[-1]["opening_date"] = 3434
    test_record_by_record_types_results = verify_record_by_record_types(records_copy_1, num_header_rows)
    # because the error is at 9th row and 4th column
    assert test_record_by_record_types_results == {"verified": False, "wrong_values": [(9, 4)]}


@pytest.mark.parametrize(
    "records, num_header_rows",
    [(records, 4)],
)
def test_verify_record_by_record_types_2(records, num_header_rows):
    """Testing records by record types."""
    records_copy_1 = deepcopy(records)
    records_copy_1[-1]["wands"] = 10737418246
    test_record_by_record_types_results = verify_record_by_record_types(records_copy_1, num_header_rows)
    # because the error is at 9th row and 4th column
    assert test_record_by_record_types_results == {"verified": False, "wrong_values": [(9, 6)]}


@pytest.mark.parametrize(
    "records",
    [records],
)
def test_verify_column_names(records):
    """Testing column names."""
    records_copy_1 = deepcopy(records)
    for record in records_copy_1:
        record["0wizard__id"] = record.pop("wizard_id")
    test_column_names_results = verify_column_names(records_copy_1)
    # because the new column is added as the last key in the dictionary
    assert test_column_names_results == {"verified": False, "wrong_values": [6]}


@pytest.mark.parametrize(
    "records, tab_columns",
    [(records, ["wizard_id", "wizard_type", "wizard", "opening_date", "closing_date", "wands"])],
)
def test_verify_input_columns_1(records, tab_columns):
    """Testing input columns (missing columns)."""
    records_copy_1 = deepcopy(records)
    for record in records_copy_1:
        record.pop("opening_date", None)
    test_input_columns_results = verify_input_columns(records_copy_1, tab_columns)
    # because the dropped column is no where to be found
    assert test_input_columns_results == {"verified": False, "wrong_values": []}


@pytest.mark.parametrize(
    "records, tab_columns",
    [(records, ["wizard_id", "wizard_type", "wizard", "opening_date", "closing_date", "wands"])],
)
def test_verify_input_columns_2(records, tab_columns):
    """Testing input columns 2 (new columns)."""
    records_copy_1 = deepcopy(records)
    for record in records_copy_1:
        record["bank_name"] = "Gringotts Wizarding Bank"
    test_input_columns_results = verify_input_columns(records_copy_1, tab_columns)
    # because the new column is the last key of the dictionary
    assert test_input_columns_results == {"verified": False, "wrong_values": [7]}


@pytest.mark.parametrize(
    "records",
    [records],
)
def test_verify_constraint_types(records):
    """Testing constraint types."""
    records_copy_1 = deepcopy(records)
    records_copy_1[1]["wizard_type"] = "The Elder Wand"
    test_input_columns_results = verify_constraint_types(tab_records=records_copy_1)
    # because the new constraint doesn't exist in allowed types
    assert test_input_columns_results == {"verified": False, "wrong_values": [2]}


@pytest.mark.parametrize(
    "records",
    [records],
)
def test_verify_header_types(records):
    """Testing data types."""
    records_copy_1 = deepcopy(records)
    records_copy_1[0]["wizard_type"] = "varchar"
    test_input_columns_results = verify_header_types(tab_records=records_copy_1)
    # because the new type doesn't exist in allowed types
    assert test_input_columns_results == {"verified": False, "wrong_values": [2]}
