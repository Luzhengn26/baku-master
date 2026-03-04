# Python Standard Library
from pathlib import Path
from unittest.mock import PropertyMock, patch

# Third Party Dependencies
import pytest
import yaml

# Baku Dependencies
from api.logger import get_logger
from automation.generators import AbstractPipelineGenerator

automation_logger = get_logger("test")


@pytest.mark.parametrize(
    "fixture_pipeline_path, view_file_path, view_schema, version, expected_pipeline_path",
    [
        (
            "pipeline_without_view.yaml",
            "non_existing_view_ddl.sql.jinja2",
            None,
            "20231231235900",
            "pipeline_without_view.yaml",
        ),
        (
            "pipeline_without_create_view_job.yaml",
            "create_public_unit_test_view.sql.jinja2",
            "public",
            "20231231235900",
            "pipeline_without_create_view_job.yaml",
        ),
        (
            "pipeline_with_create_view_job.yaml",
            "create_private_unit_test_view.sql.jinja2",
            "private",
            "20231231235900",
            "pipeline_with_create_view_job.yaml",
        ),
    ],
)
@patch("automation.generators.AbstractPipelineGenerator.__init__", return_value=None)
@patch.multiple(AbstractPipelineGenerator, __abstractmethods__=set())
def test_add_newly_versioned_create_view_job(
    mock_abstract_pipeline_generator_init,
    interfaces_unit_tests_path,
    fixture_pipeline_path,
    view_file_path,
    view_schema,
    version,
    expected_pipeline_path,
):

    fixture_pipeline_path = Path(
        interfaces_unit_tests_path / "fixtures" / "test_add_newly_versioned_create_view_job" / fixture_pipeline_path
    )

    with open(fixture_pipeline_path, "r", encoding="utf-8") as f:
        fixture_pipeline = yaml.safe_load(f)

    expectation_pipeline_path = Path(
        interfaces_unit_tests_path
        / "expectations"
        / "test_add_newly_versioned_create_view_job"
        / expected_pipeline_path
    )

    with open(expectation_pipeline_path, "r", encoding="utf-8") as f:
        expectation_pipeline = yaml.safe_load(f)

    with patch(
        "automation.generators.AbstractPipelineGenerator.view_file_path", new_callable=PropertyMock
    ) as mock_pipeline_view_file_path:

        mock_pipeline_view_file_path.return_value = Path(
            interfaces_unit_tests_path / "fixtures" / "test_add_newly_versioned_create_view_job" / view_file_path
        )

        abstract_pipeline_generator = AbstractPipelineGenerator()
        abstract_pipeline_generator.logger = automation_logger
        abstract_pipeline_generator.version = version
        abstract_pipeline_generator.view_schema = view_schema
        abstract_pipeline_generator.pipeline = fixture_pipeline

        abstract_pipeline_generator.add_newly_versioned_create_view_job()

        assert abstract_pipeline_generator.pipeline == expectation_pipeline
