# Python Standard Library


# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.jobs.extract_mysql_table_job import clean_field_names


@pytest.mark.parametrize(
    "fields, expected_clean_fields",
    [
        (["column0", "column1"], ["column0", "column1"]),
        (["`column0`", "column1"], ["column0", "column1"]),
        (["CAST(`UNIQUE` AS UNSIGNED)", "column1"], ["CAST(`UNIQUE` AS UNSIGNED)", "column1"]),
        (["`case column0 AS column0`", "column1"], ["column0", "column1"]),
        (
            [
                "case when exceetExpressCardDelivery is true then 'true' end AS exceetExpressCardDelivery",
                "column1",
            ],
            ["exceetExpressCardDelivery", "column1"],
        ),
    ],
)
def test_clean_field_names(fields, expected_clean_fields):
    assert expected_clean_fields == clean_field_names(fields)
