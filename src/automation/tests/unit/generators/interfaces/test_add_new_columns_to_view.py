# Python Standard Library
import shutil
from pathlib import Path
from unittest.mock import Mock, PropertyMock, patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from api.logger import get_logger
from automation.generators import AbstractPipelineGenerator

automation_logger = get_logger("test")


@pytest.mark.parametrize(
    "view_schema, view_file_path, new_columns",
    [
        (
            "private",
            Path("private_view_with_no_etl_updated.sql.jinja2"),
            ["column_d", "column_e", "column_f"],
        ),
        (
            "private",
            Path("public_view_with_correct_etl_updated.sql.jinja2"),
            ["column_d", "column_e", "column_f"],
        ),
        (
            "public",
            Path("public_view_with_random_etl_updated.sql.jinja2"),
            ["column_d", "column_e", "column_f"],
        ),
    ],
)
@patch.multiple(
    "automation.generators.AbstractPipelineGenerator",
    __abstractmethods__=set(),
    view_name=PropertyMock(return_value="test_db_test_table"),
    __init__=Mock(return_value=None),
)
def test_add_new_columns_to_view(
    interfaces_unit_tests_path,
    tmp_path,
    view_schema,
    view_file_path,
    new_columns,
):
    # Since add_new_columns_to_view overwrites the view,
    # we copy the fixtures file to a temporary path that is scoped to just this test
    fixtures_view_file_path = Path(
        interfaces_unit_tests_path, "fixtures", "test_add_new_columns_to_view", view_file_path
    )

    shutil.copyfile(fixtures_view_file_path, Path(tmp_path, view_file_path))

    with patch(
        "automation.generators.AbstractPipelineGenerator.view_file_path",
        new_callable=PropertyMock,
        return_value=Path(tmp_path, view_file_path),
    ) as _:

        with patch(
            "automation.generators.AbstractPipelineGenerator.new_columns",
            new_callable=PropertyMock,
            return_value=new_columns,
        ) as _:

            abstract_pipeline_generator = AbstractPipelineGenerator()

            abstract_pipeline_generator.logger = automation_logger
            abstract_pipeline_generator.view_schema = view_schema

            abstract_pipeline_generator.add_new_columns_to_view()

            expectations_public_view_file_path = Path(
                interfaces_unit_tests_path,
                "expectations",
                "test_add_new_columns_to_view",
                view_file_path,
            )

            assert list(open(f"{tmp_path}/{view_file_path}")) == list(open(expectations_public_view_file_path))
