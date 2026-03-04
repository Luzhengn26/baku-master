# Python Standard Library
import json

# Third Party Dependencies
import pytest


@pytest.mark.parametrize(
    "source_columns, row, expected_packed_row",
    [
        (["a", "b", "c"], [1, 2, 3], {"row_data": json.dumps({"a": 1, "b": 2, "c": 3})}),
        (
            ["source_column_a", "source_column_b", "source_column_c"],
            ["source_column_a_content", "source_column_b_content", "source_column_c_content"],
            {
                "row_data": json.dumps(
                    {
                        "source_column_a": "source_column_a_content",
                        "source_column_b": "source_column_b_content",
                        "source_column_c": "source_column_c_content",
                    }
                )
            },
        ),
    ],
)
def test__pack_columns_into_json(row, source_columns, expected_packed_row, extract_salesforce_table_job):
    actual_packed_row = extract_salesforce_table_job._pack_columns_into_json(source_columns, row)
    assert expected_packed_row == actual_packed_row
