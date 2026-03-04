# Python Standard Library
from pathlib import Path
from unittest.mock import Mock, PropertyMock, call, patch

# Baku Dependencies
from api.logger import get_logger
from automation.generators import AbstractPipelineGenerator

automation_logger = get_logger("test")


@patch.multiple(
    "automation.generators.AbstractPipelineGenerator",
    __abstractmethods__=set(),
    __init__=Mock(return_value=None),
    pipeline_folder_path=PropertyMock(return_value=Path()),
)
def test_remove_outdated_jinja_templates():

    abstract_pipeline_generator = AbstractPipelineGenerator()
    abstract_pipeline_generator.logger = automation_logger

    # Replace the real get_outdated_jinja_files with the mock
    mock_get_outdated_jinja_files = Mock(return_value=[Path("template1.jinja"), Path("template2.jinja")])
    abstract_pipeline_generator.get_outdated_jinja_files = mock_get_outdated_jinja_files

    # Mock Path.unlink to prevent actual file deletions
    with patch("pathlib.Path.unlink", autospec=True) as mock_unlink:
        # Call the method under test
        abstract_pipeline_generator.remove_outdated_jinja_templates()

        # Assert that Path.unlink was called for both files
        expected_calls = [call(Path("template1.jinja")), call(Path("template2.jinja"))]
        mock_unlink.assert_has_calls(expected_calls, any_order=True)

        # Ensure that unlink was called exactly twice
        assert mock_unlink.call_count == 2
