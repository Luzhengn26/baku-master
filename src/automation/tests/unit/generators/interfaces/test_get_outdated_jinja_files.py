# Python Standard Library
from pathlib import Path
from unittest.mock import PropertyMock, patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators import AbstractPipelineGenerator


@pytest.mark.parametrize(
    "fixture_foldername, outdated_jinja_files",
    [
        (
            "folder_with_multiple_ddl",
            ["create_database_table_table.sql.jinja2", "create_database_table_202201010001_table.sql.jinja2"],
        ),
    ],
)
@patch("automation.generators.AbstractPipelineGenerator.__init__", return_value=None)
@patch.multiple(AbstractPipelineGenerator, __abstractmethods__=set())
def test_get_outdated_jinja_files_success(
    mock_abstract_pipeline_generator_init, interfaces_unit_tests_path, fixture_foldername, outdated_jinja_files
):

    # Mock the necessary properties
    with patch(
        "automation.generators.AbstractPipelineGenerator.pipeline_folder_path", new_callable=PropertyMock
    ) as mock_pipeline_folder_path:

        fixture_pipeline_folder = Path(
            interfaces_unit_tests_path,
            "fixtures",
            "test_get_outdated_jinja_files",
            fixture_foldername,
        )
        mock_pipeline_folder_path.return_value = fixture_pipeline_folder

        with patch(
            "automation.generators.AbstractPipelineGenerator.table_file_path", new_callable=PropertyMock
        ) as mock_pipeline_table_file_path:

            mock_pipeline_table_file_path.return_value = Path("create_database_table_202212312359_table.sql.jinja2")

            abstract_pipeline_generator = AbstractPipelineGenerator()

            assert set(abstract_pipeline_generator.get_outdated_jinja_files()) == set(outdated_jinja_files)


@pytest.mark.parametrize(
    "fixture_foldername, exception_type, exception_message",
    [
        (
            "folder_with_single_ddl",
            ValueError,
            """Only one jinja2 script has been found""",
        ),
    ],
)
@patch("automation.generators.AbstractPipelineGenerator.__init__", return_value=None)
@patch.multiple(AbstractPipelineGenerator, __abstractmethods__=set())
def test_get_outdated_jinja_files_failure(
    mock_abstract_pipeline_generator_init,
    interfaces_unit_tests_path,
    fixture_foldername,
    exception_type,
    exception_message,
):
    # Mock the necessary properties
    with patch(
        "automation.generators.AbstractPipelineGenerator.pipeline_folder_path", new_callable=PropertyMock
    ) as mock_pipeline_folder_path:

        fixture_pipeline_folder = Path(
            interfaces_unit_tests_path,
            "fixtures",
            "test_get_outdated_jinja_files",
            fixture_foldername,
        )
        mock_pipeline_folder_path.return_value = fixture_pipeline_folder

        with patch(
            "automation.generators.AbstractPipelineGenerator.table_file_path", new_callable=PropertyMock
        ) as mock_pipeline_table_file_path:

            mock_pipeline_table_file_path.return_value = Path("create_database_table_202212312359_table.sql.jinja2")

            abstract_pipeline_generator = AbstractPipelineGenerator()

            with pytest.raises(exception_type) as exc_info:
                abstract_pipeline_generator.get_outdated_jinja_files()
            assert str(exc_info.value).startswith(exception_message)
