# Python Standard Library
from pathlib import Path
from unittest.mock import Mock, patch

# Third Party Dependencies
import pytest
import yaml

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsPipelineGenerator


@pytest.mark.parametrize(
    "pipeline_file,expected_currently_imported_source_columns",
    [
        (
            "pipeline_with_single_import_job.yaml",
            ["column_a"],
        ),
        (
            "pipeline_with_multiple_import_jobs.yaml",
            ["column_a"],
        ),
        (
            "pipeline_with_non_conforming_import_job.yaml",
            [],
        ),
    ],
)
@patch.multiple(
    "automation.generators.audit_logs.AuditLogsPipelineGenerator",
    __abstractmethods__=set(),
    __init__=Mock(return_value=None),
    pipeline_exists=Mock(return_value=True),
)
def test_currently_imported_source_columns_great_success(
    pipeline_file,
    expected_currently_imported_source_columns: list,
):
    # Mock the AuditLogsPipelineGenerator
    mock_pipeline_generator = AuditLogsPipelineGenerator()

    fixture_pipeline_path = Path(
        Path(__file__).parent / "fixtures" / "test_currently_imported_source_columns" / pipeline_file
    )

    with open(fixture_pipeline_path, "r", encoding="utf-8") as f:
        mock_pipeline_generator.pipeline = yaml.safe_load(f)

    if not expected_currently_imported_source_columns:
        with pytest.raises(KeyError):
            _ = mock_pipeline_generator.currently_imported_source_columns
    else:
        assert mock_pipeline_generator.currently_imported_source_columns == expected_currently_imported_source_columns
