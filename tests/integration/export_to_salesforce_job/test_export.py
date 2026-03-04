# Python Standard Library
import pathlib
from unittest.mock import patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import state
from baku.pipeline import load_pipeline


@pytest.mark.parametrize(
    "upsert_response, job_info, job_failures, expected_blacklist, expected_pipeline_state",
    [
        (("job_id-123", "JobComplete"), {"numberRecordsProcessed": 1, "numberRecordsFailed": 0}, [], [], state.SUCCESS),
        (
            ("job_id-456", "JobComplete"),
            {"numberRecordsProcessed": 1, "numberRecordsFailed": 1},
            [
                {
                    "sf__Id": "11000ob1AAs00kQ0nQ",
                    "sf__Error": "INVALID_EMAIL_ADDRESS:Email: invalid email address: john.wick@_.com:PersonEmail --",
                },
                {
                    "sf__Id": "11000ob1AAs00kQ0n2",
                    "sf__Error": "UNKOWN_ERROR:",
                },
            ],
            [("john.wick@_.com", "INVALID_EMAIL_ADDRESS")],
            state.FAILED,
        ),
        (
            ("job_id-789", "JobComplete"),
            {"numberRecordsProcessed": 1, "numberRecordsFailed": 1},
            [
                {
                    "sf__Id": "k001AA0nQQb1os1000",
                    "sf__Error": "INVALID_FIELD_FOR_INSERT_UPDATE:Account: bad field names on insert/update call: UserID__pc",
                }
            ],
            [(None, "INVALID_FIELD_FOR_INSERT_UPDATE")],
            state.SUCCESS,
        ),
    ],
)
@patch("baku.handlers.salesforce.SalesforceHandler.upsert")
@patch("baku.handlers.salesforce.SalesforceHandler.get_job_info")
@patch("baku.handlers.salesforce.SalesforceHandler.get_job_failures")
def test_export(
    sf_job_failures,
    sf_get_job_info,
    sf_upsert,
    upsert_response,
    job_info,
    job_failures,
    expected_blacklist,
    expected_pipeline_state,
    redshift_dwh,
    config,
    logger,
    setup_and_reset_db,
    reset_baku_db,
):
    sf_upsert.return_value = upsert_response
    sf_get_job_info.return_value = job_info
    sf_job_failures.return_value = job_failures

    with setup_and_reset_db(redshift_dwh, schema="salesforce_exports"):
        current_dir = pathlib.Path(__file__).parent
        pipeline = load_pipeline(
            pipeline_path=current_dir / "fake_export_sf_pipeline.yaml",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )
        pipeline_result = pipeline.run()

        # Gather results
        blacklist = list(
            redshift_dwh.execute("SELECT invalid_email, notes FROM salesforce_exports.sf_account_export_blacklist;")
        )
        blacklist = [item for chunk in blacklist for item in chunk]

        # Assertions
        sf_upsert.assert_called_with(
            data="test_data\n1\n",
            object_name="Account",
            external_id_field_name="UserID__c",
            line_ending="\n",
            timeout=3600,
            polling_interval=3,
        )
        sf_get_job_info.assert_called_with(upsert_response[0])
        assert blacklist == expected_blacklist
        assert (
            pipeline_result["state"] == expected_pipeline_state
        ), f"Unexpected pipeline result: {pipeline_result['state']}"
