# Python Standard Library
from pathlib import Path
from unittest.mock import Mock, PropertyMock, patch

# Third Party Dependencies
import pytest
import yaml

# Baku Dependencies
from api.logger import get_logger
from automation.generators.audit_logs import AuditLogsPipelineGenerator

automation_logger = get_logger("test")


@pytest.mark.parametrize(
    "fixture_pipeline_path, complete_set_of_target_columns, expected_pipeline_path",
    [
        (
            "pipeline.yaml",
            [
                {"column_name": "column_a", "column_type": "VARCHAR(64)", "column_indent": 9},
                {"column_name": "column_b", "column_type": "TIMESTAMP", "column_indent": 9},
                {"column_name": "column_c", "column_type": "VARCHAR(64)", "column_indent": 9},
            ],
            "pipeline.yaml",
        ),
    ],
)
@patch.multiple(
    "automation.generators.audit_logs.AuditLogsPipelineGenerator",
    __abstractmethods__=set(),
    __init__=Mock(return_value=None),
)
def test_add_newly_versioned_transform_job(
    fixture_pipeline_path,
    complete_set_of_target_columns,
    expected_pipeline_path,
):

    fixture_pipeline_path = Path(
        Path(__file__).parent / "fixtures" / "test_add_newly_versioned_transform_job" / fixture_pipeline_path
    )

    with open(fixture_pipeline_path, "r", encoding="utf-8") as f:
        fixture_pipeline = yaml.safe_load(f)

    expectation_pipeline_path = Path(
        Path(__file__).parent / "expectations" / "test_add_newly_versioned_transform_job" / expected_pipeline_path
    )

    with open(expectation_pipeline_path, "r", encoding="utf-8") as f:
        expectation_pipeline = yaml.safe_load(f)

        with patch(
            "automation.generators.audit_logs.AuditLogsPipelineGenerator.complete_set_of_target_columns",
            new_callable=PropertyMock,
            return_value=complete_set_of_target_columns,
        ) as _:

            audit_log_pipeline_generator = AuditLogsPipelineGenerator()
            audit_log_pipeline_generator.logger = automation_logger
            audit_log_pipeline_generator.pipeline = fixture_pipeline
            audit_log_pipeline_generator.version = "20231231235959"

            audit_log_pipeline_generator.add_newly_versioned_transform_job()

            assert audit_log_pipeline_generator.pipeline == expectation_pipeline
