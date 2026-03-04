"""Validate google sheet."""

# Python Standard Library
import collections
import re
from datetime import datetime

# allowed column name
VALID_REGEX = re.compile(r"[a-z]\w*$")
# allowed variable types
VALID_HEADERS = {"text", "int", "bigint", "numeric", "date", "bool"}
# allowed constraint on variables
VALID_CONSTRAINTS = {"NOT NULL", "PRIMARY KEY"}
# allowed value for booleans
VALID_BOOLEANS = {"TRUE", "FALSE"}


def verify_input_columns(tab_records, tab_columns) -> dict:
    """Verify sheet column names vs pipeline definition column names."""
    sheet_column_names = [x.lower() for x in list(tab_records[0].keys())]
    input_column_names = tab_columns
    verified = True
    wrong_values = []
    wrong_cols = []

    if not input_column_names == sheet_column_names:
        verified = False
        if len(sheet_column_names) > len(input_column_names):
            wrong_values = list(set(sheet_column_names) - set(input_column_names))

        elif len(sheet_column_names) < len(input_column_names):
            wrong_values = list(set(input_column_names) - set(sheet_column_names))

        elif len(sheet_column_names) == len(input_column_names):
            wrong_values = list(set(sheet_column_names) - set(input_column_names))

        for wrong_value in wrong_values:
            indices = [i + 1 for i, val in enumerate(sheet_column_names) if val == wrong_value]
            wrong_cols.extend(indices)

    return {"verified": verified, "wrong_values": sorted(wrong_cols)}


def verify_column_names(tab_records) -> dict:
    """Verify column names."""
    sheet_column_names = list(tab_records[0].keys())
    verified = True
    wrong_values = []

    for col in sheet_column_names:
        if VALID_REGEX.match(col.lower()) is None:
            wrong_values.append(sheet_column_names.index(col) + 1)

    if not len(wrong_values) == 0:
        verified = False

    return {"verified": verified, "wrong_values": sorted(wrong_values)}


def verify_constraint_types(tab_records) -> dict:
    """Verify constraint types."""
    sheet_constraint_types = [v for v in tab_records[1].values() if v != ""]
    verified = True
    wrong_cols = []

    if not set(sheet_constraint_types).issubset(VALID_CONSTRAINTS):
        verified = False
        unlisted_constraints = set(sheet_constraint_types) - set(VALID_CONSTRAINTS)
        wrong_values = list(unlisted_constraints)
        for wrong_value in wrong_values:
            indices = [i + 1 for i, val in enumerate(sheet_constraint_types) if val == wrong_value]
            wrong_cols.extend(indices)

    return {"verified": verified, "wrong_values": sorted(wrong_cols)}


def verify_header_types(tab_records) -> dict:
    """Verify header types."""
    sheet_header_types = list(tab_records[0].values())
    verified = True
    wrong_cols = []

    if not set(sheet_header_types).issubset(VALID_HEADERS):
        verified = False
        unlisted_header_types = set(sheet_header_types) - set(VALID_HEADERS)
        wrong_values = list(unlisted_header_types)
        for wrong_value in wrong_values:
            indices = [i + 1 for i, val in enumerate(sheet_header_types) if val == wrong_value]
            wrong_cols.extend(indices)

    return {"verified": verified, "wrong_values": sorted(wrong_cols)}


def verify_record_by_record_types(tab_records, num_header_rows) -> dict:
    """Verify all column values with column types."""
    meta_values = _get_meta_records(tab_records)
    transposed_records = meta_values["transposed_records"]
    list_of_types = meta_values["list_of_types"]
    verified = True
    wrong_values = []

    # checking the columns based on their assigned types
    for i in range(0, len(list_of_types)):
        results = {"verified": True, "wrong_values": []}
        if list_of_types[i] == "int":
            results = _verify_int(transposed_records, num_header_rows, i, 32)
        elif list_of_types[i] == "bigint":
            results = _verify_int(transposed_records, num_header_rows, i, 64)
        elif list_of_types[i] == "numeric":
            results = _verify_numeric(transposed_records, num_header_rows, i)
        elif list_of_types[i] == "bool":
            results = _verify_boolean(transposed_records, num_header_rows, i)
        elif list_of_types[i] == "date":
            results = _verify_dates(transposed_records, num_header_rows, i)

        if len(results["wrong_values"]) > 0:
            verified = False
            wrong_values.extend(results["wrong_values"])

    if not verified:
        wrong_values = list(set(wrong_values))

    return {"verified": verified, "wrong_values": sorted(wrong_values)}


def verify_records_by_null_constraints(tab_records, num_header_rows) -> dict:
    """Verify all column values with constraint types."""
    headers = list(tab_records[0].keys())
    meta_values = _get_meta_records(tab_records)
    flat_records = meta_values["flat_records"]
    col_constraints = meta_values["col_constraints"]
    verified = True
    wrong_values = []

    for header, values in flat_records.items():
        if col_constraints[header] in ["NOT NULL", "PRIMARY KEY"]:
            if any(val is None or val == "" for val in values):
                verified = False
                wrong_rows = _check_nulls(values, num_header_rows)
                wrong_col = headers.index(header) + 1
                wrong_values.extend([(row, wrong_col) for row in wrong_rows])

    if not verified:
        wrong_values = list(set(wrong_values))

    return {"verified": verified, "wrong_values": sorted(wrong_values)}


def verify_records_by_pk_constraints(tab_records, num_header_rows) -> dict:
    """Verify all column values with constraint types."""
    meta_values = _get_meta_records(tab_records)
    transposed_records = meta_values["transposed_records"]
    col_constraints = tab_records[1].values()
    primary_key_indices = [i for i, x in enumerate(col_constraints) if x == "PRIMARY KEY"]
    verified = True
    wrong_values = []

    primary_key_cols = []
    for index in primary_key_indices:
        primary_key_cols.append(transposed_records[index])

    # if the primary key is composite
    if len(primary_key_cols) > 1:
        list_of_tuples = list(zip(*primary_key_cols, strict=True))

        if not any(all(elem is None for elem in tuple_pk) for tuple_pk in list_of_tuples):
            if not len(list_of_tuples) == len(set(list_of_tuples)):
                if len(list_of_tuples) > len(set(list_of_tuples)):
                    verified = False
                    counter = collections.Counter(list_of_tuples)
                    duplicates = [i for i in counter if counter[i] != 1]
                    indices_of_duplicates = []
                    for val in duplicates:
                        indices_of_duplicates.extend(
                            [i + 1 + num_header_rows for i, e in enumerate(list_of_tuples) if e == val]
                        )
                    wrong_rows = indices_of_duplicates
                    wrong_cols = primary_key_indices
                    wrong_values.extend([(row, col + 1) for row in wrong_rows for col in wrong_cols])
        else:
            verified = False
            wrong_rows = [
                i + 1 + num_header_rows for i, e in enumerate(list_of_tuples) if all(elem is None for elem in e)
            ]
            wrong_col = primary_key_indices[0] + 1
            wrong_values.extend([(row, wrong_col) for row in wrong_rows])

    # if the primary key is only one column
    elif len(primary_key_cols) == 1:
        values = primary_key_cols[0]
        if all(val is not None for val in values):
            if len(values) > len(set(values)):
                verified = False
                counter = collections.Counter(values)
                duplicates = [i for i in counter if counter[i] != 1]
                indices_of_duplicates = []
                for val in duplicates:
                    indices_of_duplicates.extend([i + 1 + num_header_rows for i, e in enumerate(values) if e == val])
                wrong_rows = indices_of_duplicates
                wrong_col = primary_key_indices[0] + 1
                wrong_values.extend([(row, wrong_col) for row in wrong_rows])
        else:
            verified = False
            wrong_rows = [i + 1 + num_header_rows for i, e in enumerate(values) if e is None]
            wrong_col = primary_key_indices[0] + 1
            wrong_values.extend([(row, wrong_col) for row in wrong_rows])

    if not verified:
        wrong_values = list(set(wrong_values))
    return {"verified": verified, "wrong_values": sorted(wrong_values)}


def _get_meta_records(records: list) -> dict:
    """Get different meta values out of records."""
    headers = records[0].keys()
    transposed_records = _get_records_row_col_wise(records)["transposed_records"]
    flat_records = dict(zip(headers, transposed_records, strict=True))
    constraints = records[1].values()
    col_constraints = dict(zip(headers, constraints, strict=True))
    list_of_types = list(records[0].values())

    return {
        "headers": headers,
        "transposed_records": transposed_records,
        "flat_records": flat_records,
        "col_constraints": col_constraints,
        "list_of_types": list_of_types,
    }


def _get_records_row_col_wise(records: list) -> dict:
    """Get all records row-wise and transposed."""
    all_records = []

    num_cols = len(records[0].keys())
    for row in records[3:]:
        all_records.append(list(row.values()))

    # transposing the data
    all_records_transposed = []

    for record in range(0, num_cols):
        all_records_transposed.append([row[record] for row in all_records])

    return {
        "row_wise_records": all_records,
        "transposed_records": all_records_transposed,
    }


# helpers ---------------------------------------------------------------------
def _verify_int(transposed_records, num_header_rows, col, bit_size) -> dict:
    """Verify values against int types."""
    verified = True
    wrong_values = set()
    row_count = 1

    for item in transposed_records[col]:
        if item is not None and item != "":
            if isinstance(item, int):
                if not item.bit_length() <= bit_size:
                    verified = False
                    wrong_values.add((row_count + num_header_rows, col + 1))
            else:
                verified = False
                wrong_values.add((row_count + num_header_rows, col + 1))
        row_count += 1

    return {"verified": verified, "wrong_values": sorted(list(wrong_values))}


def _verify_dates(transposed_records, num_header_rows, col) -> dict:
    """Verify values against date types."""
    verified = True
    wrong_values = set()
    row_count = 1

    for item in transposed_records[col]:
        if item is not None and item != "" and not _validate_date(item):
            verified = False
            wrong_values.add((row_count + num_header_rows, col + 1))
        row_count += 1

    return {"verified": verified, "wrong_values": sorted(list(wrong_values))}


def _verify_boolean(transposed_records, num_header_rows, col) -> dict:
    """Verify values against boolean types."""
    verified = True
    wrong_values = set()
    row_count = 1

    for item in transposed_records[col]:
        if item is not None and item != "" and item not in VALID_BOOLEANS:
            verified = False
            wrong_values.add((row_count + num_header_rows, col + 1))
        row_count += 1

    return {"verified": verified, "wrong_values": sorted(list(wrong_values))}


def _verify_numeric(transposed_records, num_header_rows, col) -> dict:
    """Verify values against numeric types."""
    verified = True
    wrong_values = set()
    row_count = 1

    for item in transposed_records[col]:
        if (
            item is not None
            and item != ""
            and not isinstance(item, float)  # it can be float
            and not isinstance(item, int)  # it can be int too (float without decimals)
        ):
            verified = False
            wrong_values.add((row_count + num_header_rows, col + 1))
        row_count += 1

    return {"verified": verified, "wrong_values": sorted(list(wrong_values))}


def _validate_date(date_text: str):
    """Validate a date format: YYYY-MM-DD."""
    if isinstance(date_text, str):
        try:
            if datetime.strptime(date_text, "%Y-%m-%d"):
                return True
        except ValueError:
            return False
    else:
        return False


def _check_nulls(values: list, num_header_rows) -> list:
    """Return NULL values in NOT NULL columns."""
    indices = [i for i, x in enumerate(values) if x is None or x == ""]
    indices = [x + 1 + num_header_rows for x in indices]
    return indices


def add_timestamp(values: list, timestamp_val: str) -> list:
    """Add timestamp to records."""
    values = _get_records_row_col_wise(values)["row_wise_records"]
    for val in values:
        val.insert(0, timestamp_val)
    return values
