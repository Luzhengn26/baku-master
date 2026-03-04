# Python Standard Library
from contextlib import suppress as does_not_raise

# Third Party Dependencies
import psycopg2.extras
import pytest
from pytest import raises

# Baku Dependencies
from baku import exceptions, state
from baku.jobs import ExportToSalesforceJob
from baku.jobs.export_to_salesforce_job import _build_csv_string, _render_upload_query


@pytest.mark.parametrize(
    "upload_query,file_contents,expected_query,open_side_effect,expectation",
    [
        ({"template_string": "test_query"}, None, "test_query", None, does_not_raise()),
        (
            {
                "template_string": "test_query {{ test_variable }}",
                "template_variables": {"test_variable": "test_value"},
            },
            None,
            "test_query test_value",
            None,
            does_not_raise(),
        ),
        (
            {"template_file": "test_file", "template_variables": {"test_variable": "test_value"}},
            "test_query {{ test_variable }}",
            "test_query test_value",
            None,
            does_not_raise(),
        ),
        ({}, None, None, None, raises(exceptions.InvalidArgumentError)),
        (
            {"template_string": "test_query", "template_file": "test_file"},
            None,
            None,
            None,
            raises(exceptions.InvalidArgumentError),
        ),
        (
            {"template_file": "test_file", "template_variables": {"test_variable": "test_value"}},
            "test_query {{ test_variable }}",
            "test_query test_value",
            FileNotFoundError,
            raises(exceptions.InvalidArgumentError),
        ),
        (
            {"template_file": "test_file", "template_variables": {"test_variable": "test_value"}},
            "test_query {{ test_variable }}",
            "test_query test_value",
            OSError,
            raises(exceptions.InvalidArgumentError),
        ),
    ],
)
def test_render_upload_query(upload_query, file_contents, expected_query, open_side_effect, expectation, mocker):
    # patch open function and file contents
    mock_open = mocker.mock_open(read_data=file_contents)
    mocker.patch("builtins.open", mock_open)
    mock_open.side_effect = open_side_effect

    with expectation:
        actual_query = _render_upload_query(upload_query, "")
        assert actual_query == expected_query


def test_build_csv_string():
    input_data = [[{"col1": "test1", "col2": "test1"}, {"col1": "test2", "col2": "test2"}]]
    expected = ("col1,col2\ntest1,test1\ntest2,test2\n", 2)
    actual = _build_csv_string(input_data)

    assert actual == expected


@pytest.mark.parametrize(
    "custom_envs,upsert_result,upsert_job_info,expected_job_result,expected_event_info",
    [
        (
            {
                "DB_USER": "user",
                "DB_PASSWORD": "password",
                "SF_USER": "sf_user",
                "SF_PASSWORD": "password",
                "SF_SECURITY_TOKEN": "token",
                "SF_CONSUMER_KEY": "consumer_key",
                "SF_CONSUMER_SECRET": "consumer_secret",
            },
            ("test_job_id", "JobComplete"),
            {
                "numberRecordsProcessed": 2,
                "numberRecordsFailed": 0,
                "totalProcessingTime": 1,
                "apexProcessingTime": 1,
                "apiActiveProcessingTime": 1,
            },
            {
                "pipeline_id": "test_pipeline_id",
                "job_id": "test_job_id",
                "job_type": "export-to-salesforce",
                "name": "test_job",
                "state": state.SUCCESS,
                "exception": None,
            },
            {
                "salesforce_job_id": "test_job_id",
                "num_rows_uploaded": 2,
                "num_rows_processed": 2,
                "num_rows_failed": 0,
                "total_processing_time": 1,
                "apex_processing_time": 1,
                "api_active_processing_time": 1,
            },
        ),
        (
            {
                "DB_USER": "user",
                "DB_PASSWORD": "password",
                "SF_USER": "sf_user",
                "SF_PASSWORD": "password",
                "SF_SECURITY_TOKEN": "token",
                "SF_CONSUMER_KEY": "consumer_key",
                "SF_CONSUMER_SECRET": "consumer_secret",
            },
            ("test_job_id", "JobComplete"),
            {
                "numberRecordsProcessed": 2,
                "numberRecordsFailed": 1,
                "totalProcessingTime": 1,
                "apexProcessingTime": 1,
                "apiActiveProcessingTime": 1,
            },
            {
                "pipeline_id": "test_pipeline_id",
                "job_id": "test_job_id",
                "job_type": "export-to-salesforce",
                "name": "test_job",
                "state": state.FAILED,
                "exception": exceptions.ResourceQueryError(),
            },
            {
                "salesforce_job_id": "test_job_id",
                "num_rows_uploaded": 2,
                "num_rows_processed": 2,
                "num_rows_failed": 1,
                "total_processing_time": 1,
                "apex_processing_time": 1,
                "api_active_processing_time": 1,
            },
        ),
        (
            {
                "DB_USER": "user",
                "DB_PASSWORD": "password",
                "SF_USER": "sf_user",
                "SF_PASSWORD": "password",
                "SF_SECURITY_TOKEN": "token",
                "SF_CONSUMER_KEY": "consumer_key",
                "SF_CONSUMER_SECRET": "consumer_secret",
            },
            ("test_job_id", "JobComplete"),
            {
                "numberRecordsProcessed": 1,
                "numberRecordsFailed": 0,
                "totalProcessingTime": 1,
                "apexProcessingTime": 1,
                "apiActiveProcessingTime": 1,
            },
            {
                "pipeline_id": "test_pipeline_id",
                "job_id": "test_job_id",
                "job_type": "export-to-salesforce",
                "name": "test_job",
                "state": state.FAILED,
                "exception": exceptions.ResourceQueryError(),
            },
            {
                "salesforce_job_id": "test_job_id",
                "num_rows_uploaded": 2,
                "num_rows_processed": 1,
                "num_rows_failed": 0,
                "total_processing_time": 1,
                "apex_processing_time": 1,
                "api_active_processing_time": 1,
            },
        ),
        (
            {
                "DB_USER": "user",
                "DB_PASSWORD": "password",
                "SF_USER": "sf_user",
                "SF_PASSWORD": "password",
                "SF_SECURITY_TOKEN": "token",
                "SF_CONSUMER_KEY": "consumer_key",
                "SF_CONSUMER_SECRET": "consumer_secret",
            },
            ("test_job_id", "Failed"),
            {
                "numberRecordsProcessed": 2,
                "numberRecordsFailed": 0,
                "totalProcessingTime": 1,
                "apexProcessingTime": 1,
                "apiActiveProcessingTime": 1,
            },
            {
                "pipeline_id": "test_pipeline_id",
                "job_id": "test_job_id",
                "job_type": "export-to-salesforce",
                "name": "test_job",
                "state": state.FAILED,
                "exception": exceptions.ResourceQueryError(),
            },
            {
                "salesforce_job_id": "test_job_id",
                "num_rows_uploaded": 2,
                "num_rows_processed": 2,
                "num_rows_failed": 0,
                "total_processing_time": 1,
                "apex_processing_time": 1,
                "api_active_processing_time": 1,
            },
        ),
    ],
)
def test_run(
    env_config,
    secrets_handler,
    metadata_handler,
    custom_envs,
    upsert_result,
    upsert_job_info,
    expected_job_result,
    expected_event_info,
    customize_envs,
    mocker,
):
    job_name = "test_job"
    job_params = {
        "job_type": "ExportToSalesforceJob",
        "dependencies": [],
        "params": {
            "upload_query": {"template_string": "test_query"},
            "salesforce_object": "test_object",
            "external_id_field_name": "test_field",
            "timeout": 60,
            "polling_interval": 3,
        },
        "source": {"type": "service", "service_name": "test_db_service"},
        "destination": {"type": "service", "service_name": "test_sf_service"},
    }

    input_data = [[{"col_a": "a", "col_b": "b", "col_c": "c"}, {"col_a": "d", "col_b": "e", "col_c": "f"}]]

    expected_upload_query = "test_query"
    expected_csv = "col_a,col_b,col_c\na,b,c\nd,e,f\n"
    expected_upsert_call = {
        "data": expected_csv,
        "object_name": job_params["params"]["salesforce_object"],
        "external_id_field_name": job_params["params"]["external_id_field_name"],
        "line_ending": "\n",
        "timeout": job_params["params"]["timeout"],
        "polling_interval": job_params["params"]["polling_interval"],
    }

    # patch return value of RDBHandlerInterface.execute()
    rdb_handler_mock = mocker.patch("baku.handlers.db.PostgreSQLHandler.execute")
    rdb_handler_mock.return_value = input_data

    # patch any methods from SalesforceHandler that do external calls here. for now this is
    # `login`, `get_job_info` and `upsert`.
    #
    # any new functions that perform external calls should also be patched here.
    #
    # patch SalesforceHandler.login to make sure no external calls are made
    sf_handler_login_mock = mocker.patch("baku.handlers.salesforce.SalesforceHandler.login")
    sf_handler_login_mock.side_effect = lambda: None
    # patch SalesforceHandler.upsert to ensure expected parameters are passed to it
    sf_handler_info_mock = mocker.patch("baku.handlers.salesforce.SalesforceHandler.get_job_info")
    sf_handler_info_mock.return_value = upsert_job_info
    sf_handler_upsert_mock = mocker.patch("baku.handlers.salesforce.SalesforceHandler.upsert")
    sf_handler_upsert_mock.return_value = upsert_result
    sf_handler_get_mock = mocker.patch("baku.handlers.salesforce.SalesforceHandler.get_job_failures")
    sf_handler_get_mock.return_value = []

    with customize_envs(custom_envs):
        job = ExportToSalesforceJob(
            job_name,
            "test_pipeline_id",
            "test_pipeline",
            "test_pipeline",
            job_params,
            env_config,
            secrets_handler,
            metadata_handler,
            pipeline_base_directory="",
            logger=mocker.Mock(),
            id="test_job_id",
        )

        if expected_job_result["exception"] is not None:
            try:
                result = job.run()
            except Exception as err:
                assert isinstance(err, type(expected_job_result["exception"]))
        else:
            result = job.run()
            result_compare_keys = ["pipeline_id", "job_id", "job_type", "name", "state"]
            assert {k: result[k] for k in result_compare_keys} == {
                k: expected_job_result[k] for k in result_compare_keys
            }

        assert job.type == "export-to-salesforce"

        rdb_handler_mock.assert_called_once_with(
            expected_upload_query, cursor_factory=psycopg2.extras.DictCursor, statement_timeout=None
        )
        sf_handler_upsert_mock.assert_called_once_with(**expected_upsert_call)
