"""Integration tests for ExtractZiphqJob."""

# Python Standard Library
import json
from unittest.mock import patch

# Third Party Dependencies
import requests_mock

# Baku Dependencies
from baku.handlers.api import ZiphqHandler
from tests.integration.conftest import read_rows


def test_extract_ziphq_job(
    reset_baku_db,
    extract_ziphq_job,
    mock_ziphq_api_responses,
    logger,
    baku_catalog,
    baku_s3,
):
    """Test successful extraction of Zip Hq data with paginated response."""

    with requests_mock.Mocker() as m:
        # Mock the first page
        m.register_uri(
            "GET",
            "https://api.ziphq.com/approvals",
            json=mock_ziphq_api_responses["first_page_response"],
        )

        # Mock the second page
        m.register_uri(
            "GET",
            "https://api.ziphq.com/approvals?page_token=token_123",
            json=mock_ziphq_api_responses["second_page_response"],
        )

        # Mock the handlers
        with (patch.object(extract_ziphq_job, "_get_ziphq_handler") as mock_get_ziphq,):

            # Create real Zip handler with mocked API
            ziphq_handler = ZiphqHandler(api_token="test_token", host="api.ziphq.com")
            ziphq_handler.logger = logger
            mock_get_ziphq.return_value = ziphq_handler

            # Run the job
            extract_ziphq_job._run()

            # Verify both API calls were made
            assert m.call_count == 2

            catalog_files = baku_catalog.get_s3_files_to_process(
                source_pipeline_name=extract_ziphq_job.pipeline_name,
                source_job_name=[extract_ziphq_job.name],
                max_files_per_batch=1000,
            )

            assert len(catalog_files) == 1, "Expected one file to be written to S3"

            extracted_rows = list(read_rows(baku_s3, ",", catalog_files))
            assert len(extracted_rows) == 4, f"Expected 4 rows, got {len(extracted_rows)}"

            # Verify the extracted rows match the expected data, combine the lists from both respones and
            # create a dictionary since read_rows uses csv.DictReader
            expected_rows = [
                {"row_data": json.dumps(r)}
                for r in mock_ziphq_api_responses["first_page_response"]["list"]
                + mock_ziphq_api_responses["second_page_response"]["list"]
            ]
            assert (
                extracted_rows == expected_rows
            ), f"Expected rows {expected_rows} do not match extracted rows: {extracted_rows}"
