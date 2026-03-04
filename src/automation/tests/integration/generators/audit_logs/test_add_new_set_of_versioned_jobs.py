# Python Standard Library
import tempfile
from pathlib import Path
from shutil import copytree
from unittest.mock import PropertyMock, patch

# Third Party Dependencies
import pytest
import yaml
from freezegun import freeze_time

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator
from automation.handlers.redshift import Redshift


@pytest.mark.parametrize(
    "scenario, fixture_db_filenames",
    [
        (
            "just_new_columns",
            [
                Path("0001_create_device_table.sql"),
                Path("0016_create_device_just_new_columns_table.sql"),
            ],
        ),
        (
            "with_dropped_columns",
            [
                Path("0001_create_device_table.sql"),
                Path("0017_create_device_with_dropped_columns_table.sql"),
            ],
        ),
    ],
)
@freeze_time("2024-12-31 23:59:59")  # 20241231235959
def test_add_new_set_of_versioned_jobs(
    audit_logs_generators_integration_tests_path,
    fixtures_db_credentials: dict[str, str],
    setup_and_reset_db: callable,
    random_schema: str,
    scenario: str,
    fixture_db_filenames: str,
):
    with tempfile.TemporaryDirectory(dir=audit_logs_generators_integration_tests_path) as temp_path:

        # Replicate folder structure from fixtures to the temporary path
        # copy_tree accepts strings as input, does not accept PosixPath
        fixture_pipeline_folder_path = Path(temp_path, "fixtures", "test_add_new_set_of_versioned_jobs", scenario)
        copytree(
            str(
                Path(
                    audit_logs_generators_integration_tests_path,
                    "fixtures",
                    "test_add_new_set_of_versioned_jobs",
                    scenario,
                )
            ),
            str(fixture_pipeline_folder_path),
        )

        with setup_and_reset_db(fixtures_for_setup=fixture_db_filenames):
            with patch(
                "automation.generators.audit_logs.AuditLogsDataSource._get_db_credentials",
                new_callable=PropertyMock,
                return_value=fixtures_db_credentials,
            ) as _:

                with patch(
                    "automation.generators.audit_logs.AuditLogsPipelineGenerator.pipeline_folder_path",
                    new_callable=PropertyMock,
                    return_value=fixture_pipeline_folder_path,
                ) as _:
                    with patch(
                        "automation.handlers.redshift.Redshift._get_db_credentials",
                        new_callable=PropertyMock,
                        return_value=fixtures_db_credentials,
                    ) as _:
                        with patch(
                            "automation.generators.audit_logs.AuditLogsPipelineGenerator.get_current_redshift_schema_and_table",
                            return_value=(random_schema, f"device_{scenario}"),
                        ) as _:

                            data_source = AuditLogsDataSource(
                                database_name="test26", schema_name=random_schema, table_name="device"
                            )

                            audit_log_pipeline_generator = AuditLogsPipelineGenerator(
                                data_source=data_source, redshift=Redshift()
                            )

                            audit_log_pipeline_generator.add_new_set_of_versioned_jobs()

                            expected_pipeline_yaml_file_path = Path(
                                audit_logs_generators_integration_tests_path,
                                "expectations",
                                "test_add_new_set_of_versioned_jobs",
                                scenario,
                                "test26-device.yaml",
                            )

                            with open(expected_pipeline_yaml_file_path, "r", encoding="utf-8") as f:
                                expected_pipeline = yaml.safe_load(f)

                            with open(audit_log_pipeline_generator.pipeline_yaml_file_path, "r", encoding="utf-8") as f:
                                output_pipeline = yaml.safe_load(f)

                            assert expected_pipeline == audit_log_pipeline_generator.pipeline
                            assert expected_pipeline == output_pipeline
