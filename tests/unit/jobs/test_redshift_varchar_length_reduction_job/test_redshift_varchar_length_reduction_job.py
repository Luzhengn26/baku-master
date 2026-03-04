# Third Party Dependencies
import pytest


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "table_name": "some_table_name_current",
            "expected_base_name": "some_table_name",
        },
        {
            "table_name": "some_new_table_name_history",
            "expected_base_name": "some_new_table_name",
        },
        {
            "table_name": "some_another_table_name_landing",
            "expected_base_name": "some_another_table_name",
        },
        {
            "table_name": "some_another_table_name_landing_landing",
            "expected_base_name": "some_another_table_name_landing",
        },
        {
            "table_name": "some_wierd_table_name_history_current",
            "expected_base_name": "some_wierd_table_name_history",
        },
    ],
)
def test_get_base_table_name(test_set, redshift_varchar_length_reduction_job):
    assert (
        redshift_varchar_length_reduction_job._get_base_table_name(test_set["table_name"])
        == test_set["expected_base_name"]
    )


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "table_name": "some_table_name",
        },
        {
            "table_name": "some_table_name_landing_test",
        },
        {
            "table_name": "some_table_name_current_",
        },
        {
            "table_name": "",
        },
    ],
)
def test_get_base_table_name_fail(test_set, redshift_varchar_length_reduction_job):
    with pytest.raises(AttributeError):
        redshift_varchar_length_reduction_job._get_base_table_name(test_set["table_name"])
