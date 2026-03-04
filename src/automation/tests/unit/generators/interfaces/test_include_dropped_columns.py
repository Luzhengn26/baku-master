# Python Standard Library
from unittest.mock import Mock, PropertyMock, patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators import AbstractDataSource, AbstractPipelineGenerator


@pytest.mark.parametrize(
    "currently_imported_source_columns, source_columns, new_columns, dropped_columns, expected_ordered_columns",
    [
        (
            ["old_column", "dropped_column"],
            [
                {
                    "column_name": "old_column",
                    "column_type": "VARCHAR(64)",
                    "column_default": "ABC",
                    "column_indent": 42,
                },
                {
                    "column_name": "new_column",
                    "column_type": "VARCHAR(64)",
                    "column_default": "ABC",
                    "column_indent": 42,
                },
            ],
            ["new_column"],
            ["dropped_column"],
            [
                {
                    "column_name": "old_column",
                    "column_type": "VARCHAR(64)",
                    "column_default": "ABC",
                    "column_indent": 42,
                },
                {
                    "column_name": "dropped_column",
                    "column_type": None,
                    "column_default": None,
                    "column_indent": None,
                },
                {
                    "column_name": "new_column",
                    "column_type": "VARCHAR(64)",
                    "column_default": "ABC",
                    "column_indent": 42,
                },
            ],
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
def test_include_dropped_columns(
    currently_imported_source_columns: list,
    source_columns: list,
    new_columns: list,
    dropped_columns: list,
    expected_ordered_columns: list[dict],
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
                "automation.generators.AbstractPipelineGenerator.new_columns",
                new_callable=PropertyMock,
                return_value=new_columns,
            ) as _:
                with patch(
                    "automation.generators.AbstractPipelineGenerator.dropped_columns",
                    new_callable=PropertyMock,
                    return_value=dropped_columns,
                ) as _:

                    abstract_data_source = AbstractDataSource()

                    abstract_pipeline_generator = AbstractPipelineGenerator()

                    abstract_pipeline_generator.data_source = abstract_data_source

                    assert expected_ordered_columns == abstract_pipeline_generator.include_dropped_columns()
