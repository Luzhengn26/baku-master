# Python Standard Library
from pathlib import Path
from unittest.mock import PropertyMock, patch

# Third Party Dependencies
import pytest
import yaml

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator


@pytest.mark.parametrize(
    "fixture_pipeline_path, expected_pipeline_path",
    [
        (
            "pipeline.yaml",
            "pipeline.yaml",
        ),
    ],
)
@patch("automation.generators.audit_logs.AuditLogsPipelineGenerator.view_file_path", new_callable=PropertyMock)
def test_pipeline_specific_adjustments_audit_logs(mocked_view_file_path, fixture_pipeline_path, expected_pipeline_path):
    # Mock the view file path property to a dummy file
    mocked_view_file_path.return_value = Path(
        Path(__file__).parent / "fixtures" / "test_pipeline_specific_adjustments_audit_logs" / "public_view.sql.jinja2"
    )

    fixture_pipeline_path = Path(
        Path(__file__).parent / "fixtures" / "test_pipeline_specific_adjustments_audit_logs" / fixture_pipeline_path
    )

    with open(fixture_pipeline_path, "r", encoding="utf-8") as f:
        fixture_pipeline = yaml.safe_load(f)

    expectation_pipeline_path = Path(
        Path(__file__).parent
        / "expectations"
        / "test_pipeline_specific_adjustments_audit_logs"
        / expected_pipeline_path
    )

    with open(expectation_pipeline_path, "r", encoding="utf-8") as f:
        expectation_pipeline = yaml.safe_load(f)

    with patch(
        "automation.generators.audit_logs.AuditLogsPipelineGenerator.get_outdated_jinja_files",
        return_value=["create_test26_device_table.sql.jinja2"],
    ) as _:
        audit_logs_data_source = AuditLogsDataSource(
            database_name="test26", schema_name="test_schema", table_name="device"
        )
        audit_log_pipeline_generator = AuditLogsPipelineGenerator(redshift=None, data_source=audit_logs_data_source)
        audit_log_pipeline_generator.pipeline = fixture_pipeline
        audit_log_pipeline_generator.version = "20241231235959"

        audit_log_pipeline_generator.pipeline_specific_adjustments()

        assert audit_log_pipeline_generator.pipeline == expectation_pipeline
