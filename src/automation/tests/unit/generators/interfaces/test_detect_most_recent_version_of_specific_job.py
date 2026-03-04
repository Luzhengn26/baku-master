# Python Standard Library
from pathlib import Path
from unittest.mock import Mock, patch

# Third Party Dependencies
import pytest
import yaml

# Baku Dependencies
from automation.generators import AbstractPipelineGenerator


@pytest.mark.parametrize(
    "fixture_filename, most_recent_version_expected",
    [
        (
            "pipeline_mulitple_versions_of_import_job.yaml",
            "import-to-redshift-20220101000000",
        ),
        (
            "pipeline_single_import_job.yaml",
            "import-to-redshift-20220101000000",
        ),
        (
            "pipeline_mulitple_versions_of_versioned_import_job.yaml",
            "import-to-redshift-20231231000000",
        ),
    ],
)
@patch.multiple(
    "automation.generators.AbstractPipelineGenerator",
    __abstractmethods__=set(),
    __init__=Mock(return_value=None),
)
def test_detect_most_recent_version_of_specific_job_success(
    interfaces_unit_tests_path, fixture_filename, most_recent_version_expected
):
    fixture_path = Path(
        interfaces_unit_tests_path,
        "fixtures",
        "test_detect_most_recent_version_of_specific_job",
        fixture_filename,
    )

    with open(fixture_path, "r", encoding="utf-8") as f:
        fixture_pipeline = yaml.safe_load(f)

    abstract_pipeline_generator = AbstractPipelineGenerator()
    abstract_pipeline_generator.pipeline = fixture_pipeline

    assert (
        abstract_pipeline_generator.detect_most_recent_version_of_specific_job("import-to-redshift")
        == most_recent_version_expected
    )


@pytest.mark.parametrize(
    "fixture_filename, exception_expected, exception_message",
    [
        (
            "pipeline_without_import_job.yaml",
            Exception,
            "No jobs found starting with",
        ),
    ],
)
@patch("automation.generators.AbstractPipelineGenerator.pipeline_name", return_value=None)
@patch("automation.generators.AbstractPipelineGenerator.__init__", return_value=None)
@patch.multiple(AbstractPipelineGenerator, __abstractmethods__=set())
def test_detect_most_recent_version_of_specific_job_failure(
    mock_abstract_pipeline_generator_init,
    mocked_pipeline_name,
    interfaces_unit_tests_path,
    fixture_filename,
    exception_expected,
    exception_message,
):
    pipeline_before_path = Path(
        interfaces_unit_tests_path,
        "fixtures",
        "test_detect_most_recent_version_of_specific_job",
        fixture_filename,
    )

    with open(pipeline_before_path, "r", encoding="utf-8") as f:
        pipeline_before = yaml.safe_load(f)

    abstract_pipeline_generator = AbstractPipelineGenerator()
    abstract_pipeline_generator.pipeline = pipeline_before

    with pytest.raises(exception_expected) as exc_info:
        abstract_pipeline_generator.detect_most_recent_version_of_specific_job("import-to-redshift")
    assert str(exc_info.value).startswith(exception_message)
