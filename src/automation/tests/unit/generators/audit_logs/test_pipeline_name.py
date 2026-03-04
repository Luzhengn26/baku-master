# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator


@pytest.mark.parametrize(
    "database_name, schema_name, table_name, expected_pipeline_name",
    [
        ("testdb", "public", "test_table", "Testdb_Test_Table"),
    ],
)
def test_pipeline_name_success(database_name, schema_name, table_name, expected_pipeline_name):
    audit_logs_pipeline_generator = AuditLogsPipelineGenerator(
        redshift=None,
        data_source=AuditLogsDataSource(
            database_name=database_name,
            table_name=table_name,
            schema_name=schema_name,
        ),
    )

    assert audit_logs_pipeline_generator.pipeline_name == expected_pipeline_name


@pytest.mark.parametrize(
    "database_name, schema_name, table_name, expected_message",
    [
        (None, "public", "test_table", "Provide a valid name for the source database"),
    ],
)
def test_pipeline_name_failure(database_name, schema_name, table_name, expected_message):
    with pytest.raises(ValueError, match=expected_message):
        audit_logs_pipeline_generator = AuditLogsPipelineGenerator(
            redshift=None,
            data_source=AuditLogsDataSource(
                database_name=database_name,
                table_name=table_name,
                schema_name=schema_name,
            ),
        )

        _ = audit_logs_pipeline_generator.pipeline_name
