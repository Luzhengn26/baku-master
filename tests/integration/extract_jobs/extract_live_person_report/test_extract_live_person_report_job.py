"""Test file extraction and transformation."""

# Python Standard Library
import logging
import pathlib
import re
from collections.abc import Callable

# Third Party Dependencies
import pytest
import requests_mock

# Baku Dependencies
from baku.handlers.catalog import CatalogHandler
from baku.handlers.db import RDBHandlerInterface
from baku.handlers.live_person import LivePersonHandler
from baku.handlers.storage import AWSS3Handler
from baku.pipeline import load_pipeline
from baku.state import SUCCESS
from tests.integration.conftest import read_rows

AGENT_ACTIVITY_GET_STATUS_CHANGES_FIXTURE = {
    "1st_response": {
        "_metadata": {
            "references": [
                {"rel": "next", "href": "https://fake_domain_url.com/api/v2/account/12345/status-changes?offset=3"}
            ]
        },
        "stateChanges": [
            {"name": "Ross", "status": "on a break"},
            {"name": "Rachel", "status": "not on a break"},
            {"name": "Gunther", "status": "coffee break"},
        ],
    },
    "2nd_response": {
        "_metadata": {"references": []},  # disable pagination
        "stateChanges": [
            {"name": "Joe", "status": "lunch break"},
        ],
    },
}


@pytest.mark.parametrize(
    "expected_responses",
    [
        AGENT_ACTIVITY_GET_STATUS_CHANGES_FIXTURE,
    ],
)
def test_extract_live_person_agent_activity_report(
    expected_responses,
    config,
    logger: logging.Logger,
    baku_db: RDBHandlerInterface,
    reset_baku_db: Callable,
    baku_s3: AWSS3Handler,
    baku_catalog: CatalogHandler,
    setup_and_reset_localstack,
    mocker,
):
    """
    Test scenario:
        Do an api call to Agent Activity / Get Status Changes endpoint and process paginated (2 pages)
        response. Results are stored in the S3 and expected num rows matches with actual.
    """
    secrets_handler = config.secrets_handler
    destination_handler = secrets_handler.get_service("baku_s3", config.env_config)

    current_path = pathlib.Path(__file__).parent
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/fixtures/pipelines/test-lp-agent-activity-status-changes.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    with requests_mock.Mocker() as m:
        # mocking a domain retrieval
        mocker.patch.object(LivePersonHandler, "get_domain_uri", return_value="fake_domain_url.com")

        # mocking api method response for 1st call
        m.register_uri(
            "GET",
            re.compile(r"https://fake_domain_url\.com/api/v2/account/\d+/status-changes"),
            json=expected_responses["1st_response"],
        )

        # mocking api method response for 2nd call (next page)
        m.register_uri(
            "GET",
            re.compile(r"https://fake_domain_url\.com/api/v2/account/\d+/status-changes\?offset=\d+"),
            json=expected_responses["2nd_response"],
        )

        # run pipeline
        pipeline_result = pipeline.run()

    assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result}"

    # check if file has been written to s3
    catalog_output = baku_catalog.get_s3_files_to_process(
        source_pipeline_name=pipeline.name, source_job_name=["extract-lp-data"], max_files_per_batch=1000
    )
    assert len(catalog_output) == 1, f"expected 1 file written to s3_catalog, got {len(catalog_output)}"

    # check if all records extracted
    extracted_rows = list(read_rows(baku_s3, ",", catalog_output))
    assert len(extracted_rows) == len(
        expected_responses["1st_response"]["stateChanges"] + expected_responses["2nd_response"]["stateChanges"]
    )

    # check if num_records correctly written to the api catalog
    assert len(extracted_rows) == (
        baku_catalog.run_query("select metadata -> 'num_records' as num_records from baku_catalog.api_catalog;")[0][0]
    )

    # Remove extracted files from localstack
    [destination_handler.delete(i[2]) for i in catalog_output]
