# Python Standard Library
from pathlib import Path
from unittest.mock import PropertyMock, patch

# Third Party Dependencies
import pytest
import yaml

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator


@pytest.mark.parametrize(
    "scenario, complete_set_of_target_columns",
    [
        (
            "pipeline_with_merge_job",
            [
                {"column_name": "column_a", "column_type": "VARCHAR(64)", "column_indent": 9},
                {"column_name": "column_b", "column_type": "TIMESTAMP", "column_indent": 9},
                {"column_name": "column_c", "column_type": "VARCHAR(64)", "column_indent": 9},
            ],
        ),
        (
            "pipeline_without_merge_job",
            [
                {"column_name": "column_a", "column_type": "VARCHAR(64)", "column_indent": 9},
                {"column_name": "column_b", "column_type": "TIMESTAMP", "column_indent": 9},
                {"column_name": "column_c", "column_type": "VARCHAR(64)", "column_indent": 9},
            ],
        ),
    ],
)
def test_add_newly_versioned_import_to_redshift_job(scenario, complete_set_of_target_columns):

    fixture_pipeline_path = Path(
        Path(__file__).parent
        / "fixtures"
        / "test_add_newly_versioned_import_to_redshift_job"
        / scenario
        / "pipeline.yaml"
    )

    with open(fixture_pipeline_path, "r", encoding="utf-8") as f:
        fixture_pipeline = yaml.safe_load(f)

    expectation_pipeline_path = Path(
        Path(__file__).parent
        / "expectations"
        / "test_add_newly_versioned_import_to_redshift_job"
        / scenario
        / "pipeline.yaml"
    )

    with open(expectation_pipeline_path, "r", encoding="utf-8") as f:
        expectation_pipeline = yaml.safe_load(f)

        with patch(
            "automation.generators.audit_logs.AuditLogsPipelineGenerator.complete_set_of_target_columns",
            new_callable=PropertyMock,
            return_value=complete_set_of_target_columns,
        ) as _:

            audit_logs_data_source = AuditLogsDataSource(
                database_name="test_db", schema_name="test_schema", table_name="test_table"
            )
            audit_log_pipeline_generator = AuditLogsPipelineGenerator(redshift=None, data_source=audit_logs_data_source)
            audit_log_pipeline_generator.pipeline = fixture_pipeline
            audit_log_pipeline_generator.version = "20231231235959"

            audit_log_pipeline_generator.add_newly_versioned_import_to_redshift_job()

            assert audit_log_pipeline_generator.pipeline == expectation_pipeline
