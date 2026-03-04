# Python Standard Library
from pathlib import Path
from unittest.mock import Mock, patch

# Third Party Dependencies
import pytest
import yaml

# Baku Dependencies
from automation.generators import AbstractPipelineGenerator


@pytest.mark.parametrize(
    "fixture_filename, expected_has_merge_job",
    [
        ("unversioned_pipeline_with_merge_job.yaml", True),
        ("unversioned_pipeline_without_merge_job.yaml", False),
        ("versioned_pipeline_with_merge_job.yaml", True),
        ("versioned_pipeline_without_merge_job.yaml", False),
    ],
)
@patch.multiple(
    "automation.generators.AbstractPipelineGenerator",
    __abstractmethods__=set(),
    __init__=Mock(return_value=None),
)
def test_pipeline_has_merge_job(interfaces_unit_tests_path, fixture_filename, expected_has_merge_job):
    fixture_path = Path(
        interfaces_unit_tests_path,
        "fixtures",
        "test_pipeline_has_merge_job",
        fixture_filename,
    )

    with open(fixture_path, "r", encoding="utf-8") as f:
        fixture_pipeline = yaml.safe_load(f)

    abstract_pipeline_generator = AbstractPipelineGenerator()
    abstract_pipeline_generator.pipeline = fixture_pipeline

    assert abstract_pipeline_generator.pipeline_has_merge_job() == expected_has_merge_job
