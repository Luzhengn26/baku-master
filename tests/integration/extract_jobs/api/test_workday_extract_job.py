"""Test file extraction and transformation."""

# Python Standard Library
import logging
import pathlib
from collections.abc import Callable
from typing import Any

# Third Party Dependencies
import pytest
import requests_mock

# Baku Dependencies
from baku.handlers.catalog import CatalogHandler
from baku.handlers.db import RDBHandlerInterface
from baku.handlers.storage import AWSS3Handler
from baku.pipeline import load_pipeline
from baku.state import SUCCESS
from tests.integration.conftest import read_rows

data_fixture = (
    "https://workday-test.com/ccx/service/customreport2/jupiter/ISU_INT015_DW_NON_PI/INT015_DataWarehouse_JobProfiles_Custom_Report",  # noqa: B950
    """Job_Profile,Job_Code,Compensation_Grade,Job_Family,Job_Family_Group,Pay_Rate_Type_Country,Pay_Rate_Type,Job_Exempt,Management_Level\nCustomer Operations L8 Salary,JOB-00033,Customer Operations L8 Salary,JF Customer Operations,Customer Operations,Germany,Salary,0,L8\nData L1,JOB-00038,Data L1,JF Data,Data,Germany,Salary,0,L1\nBank L9,JOB-00010,Bank L9,JF Bank,Bank,Germany,Salary,0,L9\nCustomer Operations L1 Hour,JOB-00014,Customer Operations L1 Hour,JF Customer Operations,Customer Operations,Germany,Hourly,0,L1\nN26 Inc. US L7,JOB-00176,N26 Inc. US L7,JF N26 Inc US,N26 Inc US,Germany,Salary,0,L7""",  # noqa: B950
    [
        {
            "Compensation_Grade": "Customer Operations L8 Salary",
            "Job_Code": "JOB-00033",
            "Job_Exempt": "0",
            "Job_Family": "JF Customer Operations",
            "Job_Family_Group": "Customer Operations",
            "Job_Profile": "Customer Operations L8 Salary",
            "Management_Level": "L8",
            "Pay_Rate_Type": "Salary",
            "Pay_Rate_Type_Country": "Germany",
        },
        {
            "Compensation_Grade": "Data L1",
            "Job_Code": "JOB-00038",
            "Job_Exempt": "0",
            "Job_Family": "JF Data",
            "Job_Family_Group": "Data",
            "Job_Profile": "Data L1",
            "Management_Level": "L1",
            "Pay_Rate_Type": "Salary",
            "Pay_Rate_Type_Country": "Germany",
        },
        {
            "Compensation_Grade": "Bank L9",
            "Job_Code": "JOB-00010",
            "Job_Exempt": "0",
            "Job_Family": "JF Bank",
            "Job_Family_Group": "Bank",
            "Job_Profile": "Bank L9",
            "Management_Level": "L9",
            "Pay_Rate_Type": "Salary",
            "Pay_Rate_Type_Country": "Germany",
        },
        {
            "Compensation_Grade": "Customer Operations L1 Hour",
            "Job_Code": "JOB-00014",
            "Job_Exempt": "0",
            "Job_Family": "JF Customer Operations",
            "Job_Family_Group": "Customer Operations",
            "Job_Profile": "Customer Operations L1 Hour",
            "Management_Level": "L1",
            "Pay_Rate_Type": "Hourly",
            "Pay_Rate_Type_Country": "Germany",
        },
        {
            "Compensation_Grade": "N26 Inc. US L7",
            "Job_Code": "JOB-00176",
            "Job_Exempt": "0",
            "Job_Family": "JF N26 Inc US",
            "Job_Family_Group": "N26 Inc US",
            "Job_Profile": "N26 Inc. US L7",
            "Management_Level": "L7",
            "Pay_Rate_Type": "Salary",
            "Pay_Rate_Type_Country": "Germany",
        },
    ],
)


@pytest.mark.parametrize(
    "url, expected_response, expected_rows, compression",
    [(*data_fixture, False), (*data_fixture, True)],
)
def test_extract_http_csv_file(
    url: str,
    expected_response: str,
    expected_rows: list[dict[str, Any]],
    compression: bool,
    config,
    logger: logging.Logger,
    baku_db: RDBHandlerInterface,
    reset_baku_db: Callable,
    baku_s3: AWSS3Handler,
    baku_catalog: CatalogHandler,
    setup_and_reset_localstack,
    expected_number_of_files: int = 1,
):
    secrets_handler = config.secrets_handler
    destination_handler = secrets_handler.get_service("baku_s3", config.env_config)

    current_path = pathlib.Path(__file__).parent
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/fixtures/pipelines/test-workday-extract.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    pipeline.pipeline_config["jobs"]["extract-file"]["params"]["input"]["request_query_parameters"] = {"format": "csv"}
    if compression:
        pipeline.pipeline_config["jobs"]["extract-file"]["params"]["output"]["compression"] = "gzip"

    with requests_mock.Mocker() as m:
        m.register_uri("GET", url, text=expected_response)
        pipeline_result = pipeline.run()
    assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result}"

    catalog_output = baku_catalog.get_s3_files_to_process(
        source_pipeline_name=pipeline.name, source_job_name=["extract-file"], max_files_per_batch=1000
    )

    assert (
        len(catalog_output) == expected_number_of_files
    ), f"expected {expected_number_of_files} file written to s3_catalog, got {len(catalog_output)}"

    extracted_rows = list(read_rows(baku_s3, ",", catalog_output))
    extracted_rows_without_batch_id = [{k: v for k, v in r.items() if k != "batch_id"} for r in extracted_rows]

    assert extracted_rows_without_batch_id == expected_rows

    # Remove extracted files from localstack
    [destination_handler.delete(i[2]) for i in catalog_output]
