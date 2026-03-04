# Python Standard Library
from pathlib import Path
from unittest.mock import Mock, PropertyMock, patch

# Third Party Dependencies
import pytest
import yaml

# Baku Dependencies
from api.logger import get_logger
from automation.generators import AbstractDataSource, AbstractPipelineGenerator

automation_logger = get_logger("test")


@pytest.mark.parametrize(
    "fixture_pipeline_path, source_primary_keys, expected_pipeline_path",
    [
        (
            "pipeline.yaml",
            ["column_a", "column_b"],
            "pipeline.yaml",
        ),
    ],
)
@patch.multiple(
    "automation.generators.AbstractPipelineGenerator",
    __abstractmethods__=set(),
    __init__=Mock(return_value=None),
    table_name=PropertyMock(return_value="test_db_test_table_20231231235959"),
)
@patch.multiple(
    "automation.generators.AbstractDataSource",
    __abstractmethods__=set(),
    __init__=Mock(return_value=None),
)
def test_add_newly_versioned_merge_job(
    interfaces_unit_tests_path,
    fixture_pipeline_path,
    source_primary_keys: list,
    expected_pipeline_path,
):

    fixture_pipeline_path = Path(
        interfaces_unit_tests_path / "fixtures" / "test_add_newly_versioned_merge_job" / fixture_pipeline_path
    )

    with open(fixture_pipeline_path, "r", encoding="utf-8") as f:
        fixture_pipeline = yaml.safe_load(f)

    expectation_pipeline_path = Path(
        interfaces_unit_tests_path / "expectations" / "test_add_newly_versioned_merge_job" / expected_pipeline_path
    )

    with open(expectation_pipeline_path, "r", encoding="utf-8") as f:
        expectation_pipeline = yaml.safe_load(f)

    with patch(
        "automation.generators.AbstractDataSource.get_primary_key_columns",
        return_value=source_primary_keys,
    ) as _:

        abstract_data_source = AbstractDataSource()
        abstract_data_source.logger = automation_logger

        abstract_pipeline_generator = AbstractPipelineGenerator()
        abstract_pipeline_generator.logger = automation_logger

        abstract_pipeline_generator.data_source = abstract_data_source
        abstract_pipeline_generator.pipeline = fixture_pipeline
        abstract_pipeline_generator.version = "20231231235959"

        abstract_pipeline_generator.add_newly_versioned_merge_job()

        assert abstract_pipeline_generator.pipeline == expectation_pipeline
