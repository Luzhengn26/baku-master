# Python Standard Library
from pathlib import Path
from unittest.mock import patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator


@pytest.mark.parametrize(
    "source_primary_keys, expected_sortkeys",
    [
        (["test_column_a", "test_column_b"], ["test_column_a", "audit_rev_timestamp"]),
        ([], "auto"),
    ],
)
def test__pick_table_sortkeys_unit(source_primary_keys, expected_sortkeys):
    audit_log_data_source = AuditLogsDataSource(
        database_name="test", schema_name="test_schema", table_name="test_table"
    )

    with patch(
        "automation.generators.audit_logs.AuditLogsDataSource.get_primary_key_columns",
        return_value=source_primary_keys,
    ) as _:

        # Mock the AuditLogsPipelineGenerator
        mock_pipeline_generator = AuditLogsPipelineGenerator(
            redshift=None,
            data_source=audit_log_data_source,
            pipeline_owner_email="test@test.test",
            region="test_region",
            root_path=Path(),
        )

        assert expected_sortkeys == mock_pipeline_generator._pick_table_sortkeys()
