# Third Party Dependencies
import pytest


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "records": [
                {
                    "column0": "value0",
                    "column1": "value1",
                    "column2": "value2",
                    "attributes": "this should not make it",
                },
                {
                    "column0": "value10",
                    "column1": "value11",
                    "column2": "value12",
                    "attributes": "this should not make it",
                },
            ],
            "expected_result": [("value0", "value1", "value2"), ("value10", "value11", "value12")],
        },
        {
            "records": [],
            "expected_result": [],
        },
    ],
)
def test_records_to_list_of_tuples(test_set, salesforce_handler):
    actual_result = salesforce_handler._records_to_list_of_tuples(test_set["records"])
    assert test_set["expected_result"] == actual_result
