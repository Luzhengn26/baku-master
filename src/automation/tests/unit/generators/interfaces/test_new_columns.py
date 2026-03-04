# Python Standard Library
from unittest.mock import Mock, PropertyMock, patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from api.logger import get_logger
from automation.generators import AbstractDataSource, AbstractPipelineGenerator

automation_logger = get_logger("test")


@pytest.mark.parametrize(
    "source_columns, currently_imported_source_columns, expected_new_columns",
    [
        (
            # There are new column(s)
            [
                {
                    "column_name": "old_column_a",
                    "column_type": "INTEGER",
                    "column_default": None,
                    "column_indent": 11,
                },
                {
                    "column_name": "old_column_b",
                    "column_type": "VARCHAR(8)",
                    "column_default": None,
                    "column_indent": 11,
                },
                {
                    "column_name": "old_column_c",
                    "column_type": "BOOLEAN",
                    "column_default": "False",
                    "column_indent": 11,
                },
                {
                    "column_name": "new_column_a",
                    "column_type": "BOOLEAN",
                    "column_default": None,
                    "column_indent": 11,
                },
                {
                    "column_name": "etl_updated",
                    "column_type": "TIMESTAMP",
                    "column_default": None,
                    "column_indent": 12,
                },
                {
                    "column_name": "batch_id",
                    "column_type": "TIMESTAMP",
                    "column_default": None,
                    "column_indent": 14,
                },
            ],
            ["old_column_a", "old_column_b", "old_column_c"],
            ["new_column_a"],
        ),
        (
            # There are new column(s)
            [
                {
                    "column_name": "old_column_a",
                    "column_type": "INTEGER",
                    "column_default": None,
                    "column_indent": 11,
                },
                {
                    "column_name": "old_column_b",
                    "column_type": "VARCHAR(8)",
                    "column_default": None,
                    "column_indent": 11,
                },
                {
                    "column_name": "old_column_c",
                    "column_type": "BOOLEAN",
                    "column_default": "False",
                    "column_indent": 11,
                },
                {
                    "column_name": "new_column_a",
                    "column_type": "BOOLEAN",
                    "column_default": None,
                    "column_indent": 11,
                },
                {
                    "column_name": "new_column_b",
                    "column_type": "BOOLEAN",
                    "column_default": None,
                    "column_indent": 11,
                },
                {
                    "column_name": "etl_updated",
                    "column_type": "TIMESTAMP",
                    "column_default": None,
                    "column_indent": 12,
                },
                {
                    "column_name": "batch_id",
                    "column_type": "TIMESTAMP",
                    "column_default": None,
                    "column_indent": 14,
                },
            ],
            ["old_column_a", "old_column_b", "old_column_c"],
            ["new_column_a", "new_column_b"],
        ),
        (
            # Source columns and currently imported columns are the same
            [
                {
                    "column_name": "old_column_a",
                    "column_type": "INTEGER",
                    "column_default": None,
                    "column_indent": 11,
                },
                {
                    "column_name": "old_column_b",
                    "column_type": "VARCHAR(8)",
                    "column_default": None,
                    "column_indent": 11,
                },
                {
                    "column_name": "old_column_c",
                    "column_type": "BOOLEAN",
                    "column_default": "False",
                    "column_indent": 11,
                },
                {
                    "column_name": "etl_updated",
                    "column_type": "TIMESTAMP",
                    "column_default": None,
                    "column_indent": 12,
                },
                {
                    "column_name": "batch_id",
                    "column_type": "TIMESTAMP",
                    "column_default": None,
                    "column_indent": 14,
                },
            ],
            ["old_column_a", "old_column_b", "old_column_c"],
            [],
        ),
        (
            # There are dropped column(s)
            [
                {
                    "column_name": "old_column_a",
                    "column_type": "INTEGER",
                    "column_default": None,
                    "column_indent": 11,
                },
                {
                    "column_name": "old_column_b",
                    "column_type": "VARCHAR(8)",
                    "column_default": None,
                    "column_indent": 11,
                },
                {
                    "column_name": "etl_updated",
                    "column_type": "TIMESTAMP",
                    "column_default": None,
                    "column_indent": 12,
                },
                {
                    "column_name": "batch_id",
                    "column_type": "TIMESTAMP",
                    "column_default": None,
                    "column_indent": 14,
                },
            ],
            ["old_column_a", "old_column_b", "dropped_column_a"],
            [],
        ),
    ],
)
@patch.multiple(
    "automation.generators.AbstractPipelineGenerator",
    __abstractmethods__=set(),
    __init__=Mock(return_value=None),
)
@patch.multiple(
    "automation.generators.AbstractDataSource",
    __abstractmethods__=set(),
    __init__=Mock(return_value=None),
)
def test_new_columns(
    source_columns: list,
    currently_imported_source_columns: list,
    expected_new_columns: list,
):
    with patch(
        "automation.generators.AbstractDataSource.get_columns",
        return_value=source_columns,
    ) as _:

        with patch(
            "automation.generators.AbstractPipelineGenerator.currently_imported_source_columns",
            new_callable=PropertyMock,
            return_value=currently_imported_source_columns,
        ) as _:

            with patch(
                "automation.generators.AbstractPipelineGenerator.metadata_columns",
                new_callable=PropertyMock,
                return_value=["etl_updated", "batch_id"],
            ) as _:

                abstract_data_source = AbstractDataSource()

                abstract_pipeline_generator = AbstractPipelineGenerator()
                abstract_pipeline_generator.logger = automation_logger

                abstract_pipeline_generator.data_source = abstract_data_source

                assert set(abstract_pipeline_generator.new_columns) == set(expected_new_columns)
