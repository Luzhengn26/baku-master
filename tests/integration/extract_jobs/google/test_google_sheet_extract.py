"""Test file extraction and transformation."""

# Python Standard Library
import logging
import pathlib
from collections.abc import Callable
from unittest.mock import Mock, patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.catalog import CatalogHandler
from baku.handlers.db import RDBHandlerInterface
from baku.handlers.google import GoogleSheetsHandler
from baku.handlers.storage import AWSS3Handler
from baku.pipeline import load_pipeline
from baku.state import SUCCESS
from tests.integration.conftest import read_rows


@pytest.fixture
def google_sheets_handler_mock():
    return Mock(spec=GoogleSheetsHandler)


@pytest.mark.parametrize(
    "tab_name, expected_number_of_files, expected_response,",
    [
        # empty results
        ("transactions_tab", 0, []),
        # transaction_value is NULLABLE, but presented
        (
            "transactions_tab",
            1,
            [
                {"id": "int", "date": "date", "transaction_value": "numeric"},
                {"id": "PRIMARY KEY", "date": "NOT NULL", "transaction_value": ""},
                {"id": "Transaction Id", "date": "Date Of Transaction", "transaction_value": "Transaction Amount"},
                {"id": 1232, "date": "2024-01-01", "transaction_value": 1232.2},
                {"id": 21, "date": "2024-02-01", "transaction_value": 32.2},
                {"id": 11, "date": "2024-03-01", "transaction_value": 2.2},
            ],
        ),
        # transaction_value is NULLABLE and is partially empty in the source sheet
        (
            "transactions_tab",
            1,
            [
                {"id": "int", "date": "date", "transaction_value": "numeric"},
                {"id": "PRIMARY KEY", "date": "NOT NULL", "transaction_value": ""},
                {"id": "Transaction Id", "date": "Date Of Transaction", "transaction_value": "Transaction Amount"},
                {"id": 1, "date": "2025-01-01", "transaction_value": 111.111},
                {"id": 2, "date": "2025-02-01", "transaction_value": ""},
                {"id": 3, "date": "2025-03-01", "transaction_value": ""},
            ],
        ),
    ],
)
def test_extract_google_sheet(
    tab_name: str,
    expected_number_of_files: int,
    expected_response: list[dict],
    config,
    logger: logging.Logger,
    baku_db: RDBHandlerInterface,
    reset_baku_db: Callable,
    baku_s3: AWSS3Handler,
    baku_catalog: CatalogHandler,
    google_sheets_handler_mock: GoogleSheetsHandler,
    setup_and_reset_localstack,
):
    """
    Tests that emulates extraction from Google sheets.
    In order to replicate the API responses the google_sheets_handler_mock Mock object was introduced.
    Bare in mind, Google Sheet pipelines expect a certain structure from the source Google sheet tab:
        1st row first row defines the column names
        2d row defines the data types
        3d row defines the constraints
        4th row defines busines names for the columns
        5th and following - the actual data
    Ex:
    [
        {'id': 'int', 'date': 'date', 'transaction_value': 'numeric'},      # -> data types
        {'id': 'PRIMARY KEY', 'date': 'NOT NULL', 'transaction_value': ''}, # -> constraints
        {'id': 'Transaction Id', 'date': 'Date Of Transaction', 'transaction_value': 'Transaction Amount'}, #-> business name
        {'id': 1, 'date': '2025-01-01', 'transaction_value': 111.111},      # -> actual data
        {'id': 2, 'date': '2025-02-01', 'transaction_value': ''},
        {'id': 3, 'date': '2025-03-01', 'transaction_value': ''},
    ]

    More details  can be found here:
    https://number26-jira.atlassian.net/wiki/spaces/PLE/pages/2589070197/Automated+data+imports+from+Google+Sheets
    """
    sheet_id = "28viHNtM5UgutshkNl0soHbAbw7UZ0neBB4cdeHOSOkw"
    google_sheets_handler_mock.get_tab_records.return_value = expected_response
    google_sheets_handler_mock.get_sheet_tab_names.return_value = [tab_name]
    google_sheets_handler_mock.get_sheet_metadata.return_value = {
        "sheet_id": sheet_id,
        "sheet_title": "Sheet Title",
        "sheet_url": "https://google-test.com/abc",
    }
    google_sheets_handler_mock.get_tab_metadata.return_value = {
        "tab_id": 12345,
        "tab_title": tab_name,
        "row_count": len(expected_response),
        "col_count": len(expected_response[0].keys()) if expected_response else 0,
        "frozen_row_count": 4,
        "frozen_col_count": 0,
    }

    secrets_handler = config.secrets_handler
    destination_handler = secrets_handler.get_service("baku_s3", config.env_config)
    current_path = pathlib.Path(__file__).parent
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/fixtures/pipelines/test-google-sheet-extract.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    pipeline.pipeline_config["jobs"]["extract-gsheets-data"]["params"]["input"]["sheet_id"] = sheet_id
    pipeline.pipeline_config["jobs"]["extract-gsheets-data"]["params"]["input"]["tab_name"] = tab_name

    with patch("baku.jobs.ExtractGoogleSheetsJob._get_google_sheets_handler", return_value=google_sheets_handler_mock):
        pipeline_result = pipeline.run()
        assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result}"

        catalog_output = baku_catalog.get_s3_files_to_process(
            source_pipeline_name=pipeline.name, source_job_name=["extract-gsheets-data"], max_files_per_batch=1000
        )

        assert (
            len(catalog_output) == expected_number_of_files
        ), f"expected {expected_number_of_files} file written to s3_catalog, got {len(catalog_output)}"

        extracted_rows = list(
            read_rows(
                baku_s3,
                ",",
                catalog_output,
                fieldnames=["snapshot_time", "id", "date", "transaction_value", "batch_id"],
            )
        )
        extracted_rows_without_batch_id = [
            {k: v for k, v in r.items() if k not in {"batch_id", "snapshot_time"}} for r in extracted_rows
        ]
        # the first rows (0, 1, 2) contain meta information [data type, constrains business names], not the data itself,
        # so it will not be stored in the s3 output files
        expected_rows = expected_response[3:]
        # all the values in s3 are converted to str -> we shall expect string values
        expected_rows_as_strings = [{k: str(v) for k, v in r.items()} for r in expected_rows]

        assert extracted_rows_without_batch_id == expected_rows_as_strings

        # Remove extracted files from localstack
        [destination_handler.delete(i[2]) for i in catalog_output]


@pytest.mark.parametrize(
    "expected_response",
    [
        [
            {"id": "int", "date": "date", "transaction_value": "numeric"},
            {"id": "PRIMARY KEY", "date": "NOT NULL", "transaction_value": ""},
            {"id": "Transaction Id", "date": "Date Of Transaction", "transaction_value": "Transaction Amount"},
            {"id": 1232, "date": "2024-01-01", "transaction_value": 1232.2},
            {"id": 21, "date": "2024-02-01", "transaction_value": 32.2},
            {"id": 11, "date": "2024-03-01", "transaction_value": 2.2},
        ],
    ],
)
def test_extract_google_sheet_subsequent_run_without_updates(
    expected_response: list[dict],
    config,
    logger: logging.Logger,
    baku_db: RDBHandlerInterface,
    reset_baku_db: Callable,
    baku_s3: AWSS3Handler,
    baku_catalog: CatalogHandler,
    google_sheets_handler_mock: GoogleSheetsHandler,
    setup_and_reset_localstack,
):
    """
    Test emulate the case when there were no changes in the spreadsheet tab ->
    1. the second pipeline run should stop the execution once it finds not changes in the data hash
    2. no files should be generated in s3 by the second pipeline run
    """
    sheet_id = "28viHNtM5UgutshkNl0soHbAbw7UZ0neBB4cdeHOSOkw"
    tab_name = "transactions_tab"
    expected_number_of_files = 1
    google_sheets_handler_mock.get_tab_records.return_value = expected_response
    google_sheets_handler_mock.get_sheet_tab_names.return_value = [tab_name]
    google_sheets_handler_mock.get_sheet_metadata.return_value = {
        "sheet_id": sheet_id,
        "sheet_title": "Sheet Title",
        "sheet_url": "https://google-test.com/abc",
    }
    google_sheets_handler_mock.get_tab_metadata.return_value = {
        "tab_id": 12345,
        "tab_title": tab_name,
        "row_count": len(expected_response),
        "col_count": len(expected_response[0].keys()) if expected_response else 0,
        "frozen_row_count": 4,
        "frozen_col_count": 0,
    }

    secrets_handler = config.secrets_handler
    destination_handler = secrets_handler.get_service("baku_s3", config.env_config)
    current_path = pathlib.Path(__file__).parent

    with patch("baku.jobs.ExtractGoogleSheetsJob._get_google_sheets_handler", return_value=google_sheets_handler_mock):
        # first pipeline run
        pipeline_1 = load_pipeline(
            pipeline_path=f"{current_path}/fixtures/pipelines/test-google-sheet-extract.yaml",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )
        pipeline_1.pipeline_config["jobs"]["extract-gsheets-data"]["params"]["input"]["sheet_id"] = sheet_id
        pipeline_1.pipeline_config["jobs"]["extract-gsheets-data"]["params"]["input"]["tab_name"] = tab_name
        pipeline_result_run_1 = pipeline_1.run()
        assert pipeline_result_run_1["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result_run_1}"

        latest_tab_content_hash, latest_timestamp = baku_catalog.get_latest_api_entry(
            source_pipeline_name=pipeline_1.name,
            source_job_name="extract-gsheets-data",
            select="metadata -> 'tab_content_hash', metadata -> 'latest_timestamp'",
        )
        assert latest_tab_content_hash is not None
        assert latest_timestamp is not None

        # second pipeline run
        pipeline_2 = load_pipeline(
            pipeline_path=f"{current_path}/fixtures/pipelines/test-google-sheet-extract.yaml",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )

        pipeline_2.pipeline_config["jobs"]["extract-gsheets-data"]["params"]["input"]["sheet_id"] = sheet_id
        pipeline_2.pipeline_config["jobs"]["extract-gsheets-data"]["params"]["input"]["tab_name"] = tab_name
        pipeline_result_run_2 = pipeline_2.run()
        assert pipeline_result_run_2["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result_run_2}"

        # both pipelines extracted data
        assert google_sheets_handler_mock.get_tab_records.call_count == 2
        # but only first pipeline proceeded with extraction
        assert google_sheets_handler_mock.get_sheet_tab_names.call_count == 1
        catalog_output = baku_catalog.get_s3_files_to_process(
            source_pipeline_name=pipeline_1.name, source_job_name=["extract-gsheets-data"], max_files_per_batch=1000
        )

        assert (
            len(catalog_output) == expected_number_of_files
        ), f"expected {expected_number_of_files} file written to s3_catalog, got {len(catalog_output)}"

        extracted_rows = list(
            read_rows(
                baku_s3,
                ",",
                catalog_output,
                fieldnames=["snapshot_time", "id", "date", "transaction_value", "batch_id"],
            )
        )
        extracted_rows_without_batch_id = [
            {k: v for k, v in r.items() if k not in {"batch_id", "snapshot_time"}} for r in extracted_rows
        ]
        # the first rows (0, 1, 2) contain meta information [data type, constrains business names], not the data itself,
        # so it will not be stored in the s3 output files
        expected_rows = expected_response[3:]
        # all the values in s3 are converted to str -> we shall expect string values
        expected_rows_as_strings = [{k: str(v) for k, v in r.items()} for r in expected_rows]

        assert extracted_rows_without_batch_id == expected_rows_as_strings

        # Remove extracted files from localstack
        [destination_handler.delete(i[2]) for i in catalog_output]


@pytest.mark.parametrize(
    "expected_response_1, expected_response_2",
    [
        (
            [
                {"id": "int", "date": "date", "transaction_value": "numeric"},
                {"id": "PRIMARY KEY", "date": "NOT NULL", "transaction_value": ""},
                {"id": "Transaction Id", "date": "Date Of Transaction", "transaction_value": "Transaction Amount"},
                {"id": 1232, "date": "2024-01-01", "transaction_value": 1232.2},
                {"id": 21, "date": "2024-02-01", "transaction_value": 32.2},
                {"id": 11, "date": "2024-03-01", "transaction_value": 2.2},
            ],
            [
                {"id": "int", "date": "date", "transaction_value": "numeric"},
                {"id": "PRIMARY KEY", "date": "NOT NULL", "transaction_value": ""},
                {"id": "Transaction Id", "date": "Date Of Transaction", "transaction_value": "Transaction Amount"},
                {"id": 1232, "date": "2024-01-01", "transaction_value": 1232.2},
                {"id": 21, "date": "2024-02-01", "transaction_value": 32.2},
                {"id": 11, "date": "2024-03-01", "transaction_value": 222222222222222222222.2},
            ],
        )
    ],
)
def test_extract_google_sheet_subsequent_run_with_updates(
    expected_response_1: list[dict],
    expected_response_2: list[dict],
    config,
    logger: logging.Logger,
    baku_db: RDBHandlerInterface,
    reset_baku_db: Callable,
    baku_s3: AWSS3Handler,
    baku_catalog: CatalogHandler,
    google_sheets_handler_mock: GoogleSheetsHandler,
    setup_and_reset_localstack,
):
    """
    Test emulate the case when there were no changes in the spreadsheet tab ->
    1. the second pipeline run should stop the execution once it finds not changes in the data hash
    2. no files should be generated in s3 by the second pipeline run
    """
    sheet_id = "28viHNtM5UgutshkNl0soHbAbw7UZ0neBB4cdeHOSOkw"
    tab_name = "transactions_tab"
    expected_number_of_files = 2
    google_sheets_handler_mock.get_tab_records.side_effect = [expected_response_1, expected_response_2]
    google_sheets_handler_mock.get_sheet_tab_names.return_value = [tab_name]
    google_sheets_handler_mock.get_sheet_metadata.return_value = {
        "sheet_id": sheet_id,
        "sheet_title": "Sheet Title",
        "sheet_url": "https://google-test.com/abc",
    }
    google_sheets_handler_mock.get_tab_metadata.return_value = {
        "tab_id": 12345,
        "tab_title": tab_name,
        "row_count": len(expected_response_1),
        "col_count": len(expected_response_1[0].keys()) if expected_response_1 else 0,
        "frozen_row_count": 4,
        "frozen_col_count": 0,
    }

    secrets_handler = config.secrets_handler
    destination_handler = secrets_handler.get_service("baku_s3", config.env_config)
    current_path = pathlib.Path(__file__).parent

    with patch("baku.jobs.ExtractGoogleSheetsJob._get_google_sheets_handler", return_value=google_sheets_handler_mock):
        # first pipeline run
        pipeline_1 = load_pipeline(
            pipeline_path=f"{current_path}/fixtures/pipelines/test-google-sheet-extract.yaml",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )
        pipeline_1.pipeline_config["jobs"]["extract-gsheets-data"]["params"]["input"]["sheet_id"] = sheet_id
        pipeline_1.pipeline_config["jobs"]["extract-gsheets-data"]["params"]["input"]["tab_name"] = tab_name
        pipeline_result_run_1 = pipeline_1.run()
        assert pipeline_result_run_1["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result_run_1}"

        latest_tab_content_hash, latest_timestamp = baku_catalog.get_latest_api_entry(
            source_pipeline_name=pipeline_1.name,
            source_job_name="extract-gsheets-data",
            select="metadata -> 'tab_content_hash', metadata -> 'latest_timestamp'",
        )
        assert latest_tab_content_hash is not None
        assert latest_timestamp is not None

        # second pipeline run
        pipeline_2 = load_pipeline(
            pipeline_path=f"{current_path}/fixtures/pipelines/test-google-sheet-extract.yaml",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )

        pipeline_2.pipeline_config["jobs"]["extract-gsheets-data"]["params"]["input"]["sheet_id"] = sheet_id
        pipeline_2.pipeline_config["jobs"]["extract-gsheets-data"]["params"]["input"]["tab_name"] = tab_name
        pipeline_result_run_2 = pipeline_2.run()
        assert pipeline_result_run_2["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result_run_2}"

        # both pipelines extracted data
        assert google_sheets_handler_mock.get_tab_records.call_count == 2
        # but only first pipeline proceeded with extraction
        assert google_sheets_handler_mock.get_sheet_tab_names.call_count == 2
        catalog_output = baku_catalog.get_s3_files_to_process(
            source_pipeline_name=pipeline_1.name, source_job_name=["extract-gsheets-data"], max_files_per_batch=1000
        )

        assert (
            len(catalog_output) == expected_number_of_files
        ), f"expected {expected_number_of_files} file written to s3_catalog, got {len(catalog_output)}"

        pipline_run_1_file, pipeline_run_2_file = tuple(catalog_output)

        extracted_rows_run_1 = list(
            read_rows(
                baku_s3,
                ",",
                [pipline_run_1_file],
                fieldnames=["snapshot_time", "id", "date", "transaction_value", "batch_id"],
            )
        )
        run_1_extracted_rows_without_batch_id = [
            {k: v for k, v in r.items() if k not in {"batch_id", "snapshot_time"}} for r in extracted_rows_run_1
        ]
        # the first rows (0, 1, 2) contain meta information [data type, constrains business names], not the data itself,
        # so it will not be stored in the s3 output files
        expected_rows_1 = expected_response_1[3:]
        # all the values in s3 are converted to str -> we shall expect string values
        expected_rows_as_strings_1 = [{k: str(v) for k, v in r.items()} for r in expected_rows_1]
        assert run_1_extracted_rows_without_batch_id == expected_rows_as_strings_1

        extracted_rows_run_2 = list(
            read_rows(
                baku_s3,
                ",",
                [pipeline_run_2_file],
                fieldnames=["snapshot_time", "id", "date", "transaction_value", "batch_id"],
            )
        )
        run_2_extracted_rows_without_batch_id = [
            {k: v for k, v in r.items() if k not in {"batch_id", "snapshot_time"}} for r in extracted_rows_run_2
        ]
        # the first rows (0, 1, 2) contain meta information [data type, constrains business names], not the data itself,
        # so it will not be stored in the s3 output files
        expected_rows_2 = expected_response_2[3:]
        # all the values in s3 are converted to str -> we shall expect string values
        expected_rows_as_strings_2 = [{k: str(v) for k, v in r.items()} for r in expected_rows_2]
        assert run_2_extracted_rows_without_batch_id == expected_rows_as_strings_2
        # Remove extracted files from localstack
        [destination_handler.delete(i[2]) for i in catalog_output]
