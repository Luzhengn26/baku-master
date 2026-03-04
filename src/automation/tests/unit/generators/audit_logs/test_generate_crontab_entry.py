# Python Standard Library
from unittest.mock import Mock, PropertyMock, patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs import AuditLogsPipelineGenerator


@pytest.mark.parametrize(
    "pipeline_name, frequency_hours, frequency_minutes, expected_crontab",
    [
        ("Test_Pipeline", 0, 30, "7-59/30 * * * *"),
        ("Test_Pipeline", 1, 30, "7-59/30 */1 * * *"),
        ("Test_Pipeline", 0, 3, "1-59/3 * * * *"),
    ],
)
@patch.multiple(
    "automation.generators.audit_logs.AuditLogsPipelineGenerator",
    __init__=Mock(return_value=None),
)
def test_generate_crontab_entry(pipeline_name, frequency_hours, frequency_minutes, expected_crontab):
    with patch(
        "automation.generators.audit_logs.AuditLogsPipelineGenerator.pipeline_name", new_callable=PropertyMock
    ) as mock_pipeline_name:
        mock_pipeline_name.return_value = pipeline_name
        abstract_pipeline_generator = AuditLogsPipelineGenerator()
        assert (
            abstract_pipeline_generator.generate_crontab_entry(frequency_hours, frequency_minutes) == expected_crontab
        )
