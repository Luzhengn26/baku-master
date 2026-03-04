# Python Standard Library
import pathlib

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.pipeline import load_pipeline
from baku.state import FAILED, SUCCESS


@pytest.mark.parametrize(
    "test_set",
    [
        # Test case #1.
        #   - Check if all queries finished successfully with transaction_scope=sql_query
        #   - Check if both created objects (table and view) exist since no exceptions expected
        {
            "transaction_scope": "sql_query",
            "expected_state": SUCCESS,
            "template_variables": {
                "table_name": "transaction_scope_test",
                "view_name": "transaction_scope_test_v",
                "object_to_select": "transaction_scope_test_v",
                "schema": "transaction_scope",
            },
            "expected_if_exist": {
                "transaction_scope_test": True,
                "transaction_scope_test_v": True,
            },
        },
        # Test case #2.
        #   - Check if a pipeline failed because of last template querying view which doesn't exist
        #   - Check if both created objects (table and view) DON'T exist because transaction_scope=sql_query
        {
            "transaction_scope": "sql_query",
            "expected_state": FAILED,
            "template_variables": {
                "table_name": "transaction_scope_test",
                "view_name": "transaction_scope_test_v",
                "object_to_select": "transaction_scope_test_v_not_exist",
                "schema": "transaction_scope",
            },
            "expected_if_exist": {
                "transaction_scope_test": False,
                "transaction_scope_test_v": False,
            },
        },
        # Test case #3.
        #   - Check if all queries finished successfully with transaction_scope=sql_template
        #   - Check if both created objects (table and view) exist
        {
            "transaction_scope": "sql_template",
            "expected_state": SUCCESS,
            "template_variables": {
                "table_name": "transaction_scope_test",
                "view_name": "transaction_scope_test_v",
                "object_to_select": "transaction_scope_test_v",
                "schema": "transaction_scope",
            },
            "expected_if_exist": {
                "transaction_scope_test": True,
                "transaction_scope_test_v": True,
            },
        },
        # Test case #4.
        #   - Check if a pipeline failed because of last template querying view which doesn't exist
        #   - Check if both created objects (table and view) exist because transaction_scope=sql_template and creation
        #     happened before the exception appear
        {
            "transaction_scope": "sql_template",
            "expected_state": FAILED,
            "template_variables": {
                "table_name": "transaction_scope_test",
                "view_name": "transaction_scope_test_v",
                "object_to_select": "transaction_scope_test_v_not_exist",  # querying this view raises an exception
                "schema": "transaction_scope",
            },
            "expected_if_exist": {
                "transaction_scope_test": True,
                "transaction_scope_test_v": True,
            },
        },
        # Test case #5.
        #   - Check if all queries finished successfully with transaction_scope=no_transaction
        #   - Check if both created objects (table and view) exist since no exceptions expected
        {
            "transaction_scope": "no_transaction",
            "expected_state": SUCCESS,
            "template_variables": {
                "table_name": "transaction_scope_test",
                "view_name": "transaction_scope_test_v",
                "object_to_select": "transaction_scope_test_v",
                "schema": "transaction_scope",
            },
            "expected_if_exist": {
                "transaction_scope_test": True,
                "transaction_scope_test_v": True,
            },
        },
        # Test case #6.
        #   - Check if a pipeline failed because of last template querying view which doesn't exist
        #   - Check if both created objects (table and view) DON'T exist because transaction_scope=off
        {
            "transaction_scope": "no_transaction",
            "expected_state": FAILED,
            "template_variables": {
                "table_name": "transaction_scope_test",
                "view_name": "transaction_scope_test_v",
                "object_to_select": "transaction_scope_test_v_not_exist",
                "schema": "transaction_scope",
            },
            "expected_if_exist": {
                "transaction_scope_test": False,
                "transaction_scope_test_v": False,
            },
        },
    ],
)
def test_transaction_scope(test_set, config, logger, redshift_dwh, setup_and_reset_db, reset_baku_db):
    """
    Tests validates different results of running a RunSQLJob with different `transaction_scope` values
    """
    pipeline = load_pipeline(
        pipeline_path=pathlib.Path(__file__).parent / "test-transaction-scope-pipeline.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    pipeline.pipeline_config["jobs"]["run-query"]["params"]["sql_template_paths"] = [
        "templates/create_table.sql.jinja2",
        "templates/create_view.sql.jinja2",
        "templates/select_query.sql.jinja2",
    ]
    pipeline.pipeline_config["jobs"]["run-query"]["params"]["transaction_scope"] = test_set["transaction_scope"]
    pipeline.pipeline_config["jobs"]["run-query"]["params"]["template_variables"] = test_set["template_variables"]
    with setup_and_reset_db(redshift_dwh, schema="transaction_scope"):
        pipeline_result = pipeline.run()
        assert pipeline_result["state"] == test_set["expected_state"], f"Unexpected pipeline result: {pipeline_result}"

        # check if objects exist
        for obj, exist_state in test_set["expected_if_exist"].items():
            result = list(
                redshift_dwh.execute(
                    f"SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = '{obj}');"
                )
            )[0][0][0]
            assert result == exist_state, f"Expected `{obj}` exist={exist_state}, but got exist={result}"


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "transaction_scope": "sql_template",
            "expected_state": FAILED,
        },
        {
            "transaction_scope": "sql_query",
            "expected_state": FAILED,
        },
        {
            "transaction_scope": "no_transaction",
            "expected_state": SUCCESS,
        },
    ],
)
def test_run_vacuum_sql_job(test_set, config, logger, reset_baku_db):
    """Test if a RunSQLJob runs the VACUUM command with the transaction_scope="auto" """
    pipeline = load_pipeline(
        pipeline_path=pathlib.Path(__file__).parent / "run-vacuum-sql-test.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    pipeline.pipeline_config["jobs"]["run-vacuum-redshift-query"]["params"]["transaction_scope"] = test_set[
        "transaction_scope"
    ]
    pipeline_result = pipeline.run()
    assert pipeline_result["state"] == test_set["expected_state"], f"Unexpected pipeline result: {pipeline_result}"
