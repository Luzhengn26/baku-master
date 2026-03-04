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
    "pipeline_filename",
    [
        ("standard_pipeline.yaml"),
        ("pipeline_with_odd_job_versions.yaml"),
        ("pipeline_with_versioned_jobs.yaml"),
        ("pipeline_with_partially_versioned_jobs.yaml"),
    ],
)
@patch.multiple(
    "automation.generators.AbstractPipelineGenerator",
    __abstractmethods__=set(),
    __init__=Mock(return_value=None),
)
def test_remove_old_set_of_jobs(
    interfaces_unit_tests_path,
    pipeline_filename,
):

    with open(
        Path(
            interfaces_unit_tests_path,
            "expectations",
            "test_remove_old_set_of_jobs",
            pipeline_filename,
        ),
        "r",
        encoding="utf-8",
    ) as f:
        expected_pipeline = yaml.safe_load(f)

    with patch(
        "automation.generators.AbstractPipelineGenerator.pipeline_yaml_file_path",
        new_callable=PropertyMock,
        return_value=Path(
            interfaces_unit_tests_path,
            "fixtures",
            "test_remove_old_set_of_jobs",
            pipeline_filename,
        ),
    ) as _:

        abstract_pipeline_generator = AbstractPipelineGenerator()

        # Gotta define these as we are patching the __init__
        abstract_pipeline_generator.logger = automation_logger
        abstract_pipeline_generator.version = "20231231235900"
        abstract_pipeline_generator.pipeline = None

        abstract_pipeline_generator.remove_old_set_of_jobs()

        assert expected_pipeline == abstract_pipeline_generator.pipeline
