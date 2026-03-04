# Python Standard Library
import tempfile
from unittest.mock import patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from api.tasks.fetch_table_dependencies import (
    _fetch_dependent_views,
    fetch_table_dependencies,
)


@pytest.mark.parametrize(
    "schema, table, inner_func_result",
    [
        (
            "public",
            "cmd_users",
            {
                "files": {
                    "baku": ["pipelines/My_Pipeline/templates/create_table.sql.jinja2"],
                    "zurich": ["src/My_Model/templates/create_table.sql.jinja2"],
                    "manila": ["src/My_Report/templates/create_table.sql.jinja2"],
                },
                "redshift_dwh_views": ["public.cmd_users_view_rs"],
                "metabase": {},
            },
        ),
    ],
)
def test_fetch_table_dependencies(
    schema,
    table,
    inner_func_result,
    tests_root_path,
):
    """Testing function in "api.tasks.fetch_table_dependencies"

    The integration with Github is mostly made with GitPython library.

    There are no fixtures for repositories or the DWH so this test will not
    try to match results of the query of files in the code base, it just
    test the method calls and the format of the response.
    """
    with (
        tempfile.TemporaryDirectory(
            dir=tests_root_path
        ) as repo_dir,  # Create a temporary directory for the test context.
        patch("api.tasks.clone_github_repo"),  # Mock the repository from GitPython library.
        patch(
            "tempfile.TemporaryDirectory"
        ) as tmp_dir,  # Mock the temporary directory for the execution context and use the same for tests.
        patch("api.tasks.fetch_table_dependencies._fetch_dependent_files", return_value=inner_func_result["files"]),
        patch(
            "api.tasks.fetch_table_dependencies._fetch_dependent_views",
            return_value=inner_func_result["redshift_dwh_views"],
        ),
        patch(
            "api.tasks.fetch_table_dependencies._fetch_metabase_dependencies",
            return_value=inner_func_result["metabase"],
        ),
    ):
        tmp_dir.return_value.__enter__.return_value = repo_dir
        results = fetch_table_dependencies(schema=schema, table=table)

        # Test the format of the results.
        assert results == {
            "metabase": {},
            "redshift_dwh_views": ["public.cmd_users_view_rs"],
            "files": {
                "baku": ["pipelines/My_Pipeline/templates/create_table.sql.jinja2"],
                "zurich": ["src/My_Model/templates/create_table.sql.jinja2"],
                "manila": ["src/My_Report/templates/create_table.sql.jinja2"],
            },
        }


@pytest.mark.parametrize(
    "schema, table, db_credentials, views",
    [
        (
            "public",
            "cmd_users",
            {
                "host": "",
                "port": "",
                "database": "",
                "user": "",
                "password": "",
            },
            [{"schemaname": "public", "viewname": "cmd_users_view_pg"}],
        ),
    ],
)
def test__fetch_dependent_views(schema, table, db_credentials, views, mock_db_connection, mock_db_cursor, logger):
    mock_db_cursor.fetchall.return_value = views

    # Mock DB calls
    with patch("psycopg2.connect", return_value=mock_db_connection):
        dependent_views = _fetch_dependent_views(
            schema=schema,
            table=table,
            db_credentials=db_credentials,
            logger=logger,
        )
        results = {"views": dependent_views}

        # Verify the results match expected output
        assert results == {"views": ["public.cmd_users_view_pg"]}
