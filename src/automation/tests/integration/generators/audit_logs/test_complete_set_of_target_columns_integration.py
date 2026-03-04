# Python Standard Library
from pathlib import Path
from unittest.mock import PropertyMock, patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator
from automation.handlers.redshift import Redshift


@pytest.mark.parametrize(
    "scenario, fixture_db_filenames, redshift_table_name, expected_complete_set_of_target_columns",
    [
        (
            "just_new_columns",
            [
                Path("0018_create_table_ab.sql"),
                Path("0020_create_table_abd.sql"),
            ],
            "table_ab",
            [
                {
                    "column_default": None,
                    "column_indent": 11,
                    "column_name": "column_a",
                    "column_type": "INTEGER",
                },
                {
                    "column_default": None,
                    "column_indent": 11,
                    "column_name": "column_b",
                    "column_type": "VARCHAR(8)",
                },
                {
                    "column_default": None,
                    "column_indent": 11,
                    "column_name": "column_d",
                    "column_type": "BOOLEAN",
                },
            ],
        ),
        (
            "with_dropped_columns",
            [
                Path("0019_create_table_abc.sql"),
                Path("0020_create_table_abd.sql"),
            ],
            "table_abc",
            [
                {
                    "column_name": "column_a",
                    "column_type": "INTEGER",
                    "column_default": None,
                    "column_indent": 11,
                },
                {
                    "column_name": "column_b",
                    "column_type": "VARCHAR(8)",
                    "column_default": None,
                    "column_indent": 11,
                },
                {
                    "column_name": "column_c",
                    "column_type": "BOOLEAN",
                    "column_default": "false",
                    "column_indent": 11,
                },
                {
                    "column_name": "column_d",
                    "column_type": "BOOLEAN",
                    "column_default": None,
                    "column_indent": 11,
                },
            ],
        ),
    ],
)
@patch("automation.generators.audit_logs.AuditLogsPipelineGenerator.pipeline_exists", return_value=True)
def test_complete_set_of_target_columns(
    patched_pipeline_exists,
    fixtures_db_credentials: dict[str, str],
    setup_and_reset_db: callable,
    random_schema: str,
    scenario: str,
    fixture_db_filenames: list[Path],
    redshift_table_name: str,
    expected_complete_set_of_target_columns: list,
):

    fixture_pipeline_folder_path = Path(
        Path(__file__).parent / "fixtures" / "test_complete_set_of_target_columns" / scenario
    )

    with setup_and_reset_db(fixtures_for_setup=fixture_db_filenames):
        with patch(
            "automation.generators.audit_logs.AuditLogsDataSource._get_db_credentials",
            new_callable=PropertyMock,
            return_value=fixtures_db_credentials,
        ) as _:
            with patch(
                "automation.handlers.redshift.Redshift._get_db_credentials",
                new_callable=PropertyMock,
                return_value=fixtures_db_credentials,
            ) as _:
                with patch(
                    "automation.generators.audit_logs.AuditLogsPipelineGenerator.pipeline_folder_path",
                    new_callable=PropertyMock,
                    return_value=fixture_pipeline_folder_path,
                ) as _:
                    with patch(
                        "automation.generators.audit_logs.AuditLogsPipelineGenerator.get_current_redshift_schema_and_table",
                        return_value=(random_schema, redshift_table_name),
                    ) as _:
                        data_source = AuditLogsDataSource(
                            database_name="test26", schema_name=random_schema, table_name="table_abd"
                        )
                        audit_log_pipeline_generator = AuditLogsPipelineGenerator(
                            data_source=data_source,
                            redshift=Redshift(),
                        )

                        assert (
                            audit_log_pipeline_generator.complete_set_of_target_columns
                            == expected_complete_set_of_target_columns
                        )
