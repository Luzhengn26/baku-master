# Python Standard Library
import pathlib
import uuid

# Third Party Dependencies
import pytest
from freezegun import freeze_time

# Baku Dependencies
from baku.jobs import ExtractQualtricsResponseJob


@pytest.mark.parametrize(
    "expected_output",
    [
        [
            {
                "response": {
                    "responseId": "R_1GxjlbRj5EBjD0U",
                    "values": {
                        "startDate": "2022-02-08T17:02:20Z",
                        "endDate": "2022-02-08T17:03:15Z",
                        "status": 0,
                        "ipAddress": "0.0.0.0",
                        "progress": 100,
                        "duration": 55,
                        "finished": 1,
                        "recordedDate": "2022-02-08T17:03:15.987Z",
                        "_recordId": "R_1GxjlbRj5EBjD0U",
                        "locationLatitude": "48.832305908203125",
                        "locationLongitude": "2.407501220703125",
                        "distributionChannel": "form",
                        "userLanguage": "FR",
                        "QID5_NPS_GROUP": 3,
                        "QID5": 10,
                        "QID6_TEXT": "prace que",
                        "QID1": ["10", "8"],
                        "QID7": ["5"],
                        "QID2": 7,
                        "id_value": "[id_value]",
                        "responses": [
                            {"QID5_NPS_GROUP": "3"},
                            {"QID5": "10"},
                            {"QID6_TEXT": "prace que"},
                            {"QID1": "['10', '8']"},
                            {"QID7": "['5']"},
                            {"QID2": "7"},
                        ],
                    },
                    "labels": {
                        "status": "IP Address",
                        "finished": "True",
                        "QID5_NPS_GROUP": "Promoter",
                        "QID1": ["No particular reason, I'll use my account soon", "I don't trust N26 anymore"],
                        "QID7": ["Other (please specify)"],
                        "QID2": "Don't know",
                    },
                    "surveyId": "SV_XXXXXXXXXX",
                }
            }
        ]
    ],
)
@pytest.mark.parametrize("mock_uuid", [uuid.uuid4()])
@pytest.mark.parametrize("survey_id", ["SV_XXXXXXXXXX"])
@freeze_time("2020-11-11 01:00:15")
def test_parse_response(
    metadata_handler,
    secrets_handler,
    catalog_handler,
    s3_handler,
    qualtrics_handler,
    env_config,
    logger,
    job_params,
    survey_id,
    mock_uuid,
    expected_output,
    mocker,
):
    job_params["params"]["input"] = {
        "survey_id": survey_id,
        "timestamp_field_name": "recordedDate",
        "default_start_filter": "2020-11-10T01:00:15",
        "max_batch_hours": 24,
        "error_retry_timeout_in_seconds": 0,
    }

    job_params["params"]["output"] = {
        "format": "csv",
        "delimiter": ",",
        "quotechar": '"',
        "header": True,
        "encoding": "utf8",
        "data_level": "level_3",
    }

    job = ExtractQualtricsResponseJob(
        name="qualtrics_test",
        pipeline_id=str(uuid.uuid4()),
        pipeline_name="qualtrics_pipeline_test",
        pipeline_lock_key="qualtrics_pipeline_test",
        params=job_params,
        env_config=env_config,
        secrets_handler=secrets_handler,
        metadata_handler=metadata_handler,
        logger=logger,
        pipeline_base_directory="",
        id=None,
    )

    # Override handlers to avoid external calls.
    job._get_catalog_handler = lambda: catalog_handler
    job._get_qualtrics_handler = lambda: qualtrics_handler
    job._get_s3_handler = lambda: s3_handler
    job._get_batch_id = lambda: mock_uuid

    assert (
        list(job._parse_response_export(pathlib.Path(__file__).parent.joinpath("expectations"), survey_id))
        == expected_output
    )
