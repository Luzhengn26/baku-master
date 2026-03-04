# Python Standard Library
from pathlib import Path
from unittest.mock import Mock, PropertyMock, patch

# Third Party Dependencies
import pytest
import yaml

# Baku Dependencies
from api.logger import get_logger
from automation.generators import AbstractPipelineGenerator

automation_logger = get_logger("test")


@pytest.mark.parametrize(
    "fixture_pipeline_path, version, expected_pipeline_path",
    [
        ("pipeline_with_versioned_jobs.yaml", "20231231235900", "pipeline_with_versioned_jobs.yaml"),
        ("pipeline_without_versioned_jobs.yaml", "20231231235900", "pipeline_without_versioned_jobs.yaml"),
    ],
)
@patch.multiple(
    "automation.generators.AbstractPipelineGenerator",
    __abstractmethods__=set(),
    __init__=Mock(return_value=None),
    table_name=PropertyMock(return_value="test_db_test_table_20231231235900_audit_log"),
    table_file_path=PropertyMock(return_value=Path("create_test_db_test_table_20231231235900_table.sql.jinja2")),
)
def test_add_newly_versioned_create_table_job(
    interfaces_unit_tests_path,
    fixture_pipeline_path,
    version,
    expected_pipeline_path,
):

    fixture_pipeline_path = Path(
        interfaces_unit_tests_path / "fixtures" / "test_add_newly_versioned_create_table_job" / fixture_pipeline_path
    )

    with open(fixture_pipeline_path, "r", encoding="utf-8") as f:
        fixture_pipeline = yaml.safe_load(f)

    expectation_pipeline_path = Path(
        interfaces_unit_tests_path
        / "expectations"
        / "test_add_newly_versioned_create_table_job"
        / expected_pipeline_path
    )

    with open(expectation_pipeline_path, "r", encoding="utf-8") as f:
        expectation_pipeline = yaml.safe_load(f)

    abstract_pipeline_generator = AbstractPipelineGenerator()
    abstract_pipeline_generator.logger = automation_logger
    abstract_pipeline_generator.version = version
    abstract_pipeline_generator.pipeline = fixture_pipeline

    abstract_pipeline_generator.add_newly_versioned_create_table_job()

    assert abstract_pipeline_generator.pipeline == expectation_pipeline
