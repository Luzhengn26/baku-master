# Python Standard Library
from pathlib import Path
from unittest.mock import PropertyMock, patch

# Third Party Dependencies
import pytest
import yaml

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator


@pytest.mark.parametrize(
    "pipeline_filename",
    [
        (Path("standard_pipeline.yaml")),
        (Path("pipeline_with_odd_dependencies.yaml")),
        (Path("pipeline_without_dependencies.yaml")),
    ],
)
def test_remove_dependencies_on_old_version_of_jobs(
    audit_logs_unit_tests_path,
    pipeline_filename,
):

    expected_pipeline_yaml_file_path = Path(
        audit_logs_unit_tests_path,
        "expectations",
        "test_remove_dependencies_on_old_version_of_jobs",
        pipeline_filename,
    )

    with open(expected_pipeline_yaml_file_path, "r", encoding="utf-8") as f:
        expected_pipeline = yaml.safe_load(f)

    fixture_pipeline_yaml_file_path = Path(
        audit_logs_unit_tests_path,
        "fixtures",
        "test_remove_dependencies_on_old_version_of_jobs",
        pipeline_filename,
    )

    with patch(
        "automation.generators.audit_logs.AuditLogsPipelineGenerator.pipeline_yaml_file_path",
        new_callable=PropertyMock,
        return_value=fixture_pipeline_yaml_file_path,
    ) as _:

        audit_logs_pipeline_generator = AuditLogsPipelineGenerator(
            redshift=None,
            data_source=AuditLogsDataSource(database_name="testdb", schema_name="public", table_name="test_table"),
        )
        audit_logs_pipeline_generator.version = "20231231235900"
        audit_logs_pipeline_generator.remove_dependencies_on_old_version_of_jobs()

        assert expected_pipeline == audit_logs_pipeline_generator.pipeline
