# Python Standard Library
from collections.abc import Callable
from pathlib import Path
from unittest import mock
from unittest.mock import PropertyMock

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator


@pytest.mark.parametrize(
    "source_file,table_name,expected_result",
    [
        (Path("0007_create_single_primary_key.sql"), "single_primary_key", ["column_a", "audit_rev_timestamp"]),
        (Path("0008_create_multiple_primary_key.sql"), "multiple_primary_key", ["column_a", "audit_rev_timestamp"]),
        (Path("0009_create_no_primary_key.sql"), "no_primary_key", "auto"),
    ],
)
def test__pick_table_sortkeys_integration(
    fixtures_db_credentials: dict[str, str],
    setup_and_reset_db: Callable,
    random_schema: str,
    source_file: str,
    table_name: str,
    expected_result: bool,
):
    with setup_and_reset_db(fixtures_for_setup=[source_file]):
        with mock.patch(
            "automation.generators.audit_logs.AuditLogsDataSource._get_db_credentials",
            new_callable=PropertyMock,
            return_value=fixtures_db_credentials,
        ) as _:
            audit_log_data_source = AuditLogsDataSource(
                database_name="test26", schema_name=random_schema, table_name=table_name
            )
            # Mock the AuditLogsPipelineGenerator
            mock_pipeline_generator = AuditLogsPipelineGenerator(
                redshift=None,
                data_source=audit_log_data_source,
                pipeline_owner_email="test@test.test",
                region="test_region",
                root_path=Path(),
            )

            assert mock_pipeline_generator._pick_table_sortkeys() == expected_result
