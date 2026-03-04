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
    "pipeline_path",
    [
        ("standard_pipeline.yaml"),
        ("pipeline_with_peculiar_parameters.yaml"),
    ],
)
@patch.multiple(
    "automation.generators.AbstractPipelineGenerator",
    __abstractmethods__=set(),
    __init__=Mock(return_value=None),
    table_file_path=PropertyMock(return_value=Path("create_test_db_test_table_20231231235900_table.sql.jinja2")),
    table_name=PropertyMock(return_value="test_db_test_table_20231231235900_audit_log"),
    get_outdated_jinja_files=Mock(return_value=["create_test_db_test_table_table.sql.jinja2"]),
)
def test_persist_old_parameters_in_new_create_table_job(interfaces_unit_tests_path, pipeline_path):

    with open(
        Path(
            interfaces_unit_tests_path
            / "fixtures"
            / "test_persist_old_parameters_in_new_create_table_job"
            / pipeline_path
        ),
        "r",
        encoding="utf-8",
    ) as f:
        fixture_pipeline = yaml.safe_load(f)

    with open(
        Path(
            interfaces_unit_tests_path
            / "expectations"
            / "test_persist_old_parameters_in_new_create_table_job"
            / pipeline_path
        ),
        "r",
        encoding="utf-8",
    ) as f:
        expectation_pipeline = yaml.safe_load(f)

    abstract_pipeline_generator = AbstractPipelineGenerator()
    abstract_pipeline_generator.logger = automation_logger
    abstract_pipeline_generator.pipeline = fixture_pipeline

    abstract_pipeline_generator.persist_old_parameters_in_new_create_table_job()

    assert abstract_pipeline_generator.pipeline == expectation_pipeline
