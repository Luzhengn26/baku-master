# Python Standard Library
import filecmp
import tempfile
from collections.abc import Callable
from pathlib import Path
from unittest import mock
from unittest.mock import PropertyMock

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator


@pytest.mark.parametrize(
    "source_file,table_name,expected_filename",
    [
        (
            Path("0001_create_device_table.sql"),
            "device",
            Path("device.sql.jinja2"),
        ),
        (
            Path("0005_create_file_upload_dropped_table.sql"),
            "file_upload_dropped",
            Path("file_upload_dropped.sql.jinja2"),
        ),
        (
            Path("0012_create_device_with_text_defaults_table.sql"),
            "device_with_text_defaults",
            Path("device_with_text_defaults.sql.jinja2"),
        ),
    ],
)
def test_get_columns_positive_cases(
    audit_logs_integration_tests_path,
    fixtures_db_credentials,
    setup_and_reset_db: Callable,
    random_schema: str,
    source_file: Path,
    table_name: str,
    expected_filename: Path,
):
    with setup_and_reset_db(fixtures_for_setup=[source_file]):
        with mock.patch(
            "automation.generators.audit_logs.AuditLogsDataSource._get_db_credentials",
            new_callable=PropertyMock,
            return_value=fixtures_db_credentials,
        ) as _:
            audit_logs_data_pipeline_generator = AuditLogsPipelineGenerator(
                redshift=None,
                data_source=AuditLogsDataSource(
                    database_name="test26",
                    schema_name=random_schema,
                    table_name=table_name,
                ),
                root_path=audit_logs_integration_tests_path,
            )

            with tempfile.TemporaryDirectory(dir=audit_logs_integration_tests_path) as repo_dir:

                output_file_path = Path(repo_dir, expected_filename)

                audit_logs_data_pipeline_generator.render_table(output_file_path=output_file_path)

                expected_table_file_path = Path(
                    Path(__file__).parent,
                    "expectations",
                    "test_render_table_integration",
                    expected_filename,
                )

                assert filecmp.cmp(
                    expected_table_file_path,
                    output_file_path,
                )
