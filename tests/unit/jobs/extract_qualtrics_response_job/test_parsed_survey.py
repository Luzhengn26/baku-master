# Python Standard Library
import json
import uuid

# Third Party Dependencies
import pytest
from freezegun import freeze_time
from requests.models import Response

# Baku Dependencies
from baku.jobs import ExtractQualtricsResponseJob


@pytest.mark.parametrize(
    "expected_input, expected_output",
    [
        (
            {
                "meta": {"httpStatus": "200 - OK", "requestId": "6a2c0c09-4c5c-4739-bb03-e89ccf7b21bc"},
                "result": {
                    "Questions": {
                        "QID10": {
                            "QuestionText": "And finally, we'd like to understand how you feel about managing your money.&nbsp;<div>Below are some statements people have made about their attitudes to their finances. How much do you agree or disagree with each statement?</div>",  # noqa: B950
                            "Choices": {
                                "5": {"Display": "I am knowledgeable about how to manage my money/ finances"},
                                "6": {
                                    "Display": "I am very happy to take calculated risks with my money (i.e. in investments)"
                                },
                                "8": {"Display": "I would love more support to learn about managing my finances"},
                                "10": {"Display": "I often spend more money than I plan to/ budget for"},
                                "11": {
                                    "Display": "I regularly need to use my overdraft/ borrow money at the end of the month"
                                },
                                "12": {"Display": "I sometimes waste money and make poor purchase decisions"},
                                "14": {
                                    "Display": "I like to research different financial providers/ services/ products to find the best one for me"  # noqa: B950
                                },
                                "15": {"Display": "Having all of my finances with one bank is important to me"},
                            },
                        },
                        "QID1": {
                            "QuestionText": "How likely is it that you would recommend N26 to a friend or colleague?",
                            "Choices": [
                                {"Display": "0"},
                                {"Display": "1"},
                                {"Display": "2"},
                                {"Display": "3"},
                                {"Display": "4"},
                                {"Display": "5"},
                                {"Display": "6"},
                                {"Display": "7"},
                                {"Display": "8"},
                                {"Display": "9"},
                                {"Display": "10"},
                            ],
                            "ChoiceOrder": ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10"],
                        },
                    }
                },
            },
            [
                {
                    "question": {
                        "Questions": [
                            {
                                "QID10": {
                                    "description": "And finally, we'd like to understand how you feel about managing your money.&nbsp;<div>Below are some statements people have made about their attitudes to their finances. How much do you agree or disagree with each statement?</div>",  # noqa: B950
                                    "choices": [
                                        {5: "I am knowledgeable about how to manage my money/ finances"},
                                        {
                                            6: "I am very happy to take calculated risks with my money (i.e. in investments)"
                                        },
                                        {8: "I would love more support to learn about managing my finances"},
                                        {10: "I often spend more money than I plan to/ budget for"},
                                        {
                                            11: "I regularly need to use my overdraft/ borrow money at the end of the month"
                                        },
                                        {12: "I sometimes waste money and make poor purchase decisions"},
                                        {
                                            14: "I like to research different financial providers/ services/ products to find the best one for me"  # noqa: B950
                                        },
                                        {15: "Having all of my finances with one bank is important to me"},
                                    ],
                                }
                            },
                            {
                                "QID1": {
                                    "description": "How likely is it that you would recommend N26 to a friend or colleague?",
                                    "choices": [
                                        {0: "0"},
                                        {1: "1"},
                                        {2: "2"},
                                        {3: "3"},
                                        {4: "4"},
                                        {5: "5"},
                                        {6: "6"},
                                        {7: "7"},
                                        {8: "8"},
                                        {9: "9"},
                                        {10: "10"},
                                    ],
                                }
                            },
                        ]
                    }
                }
            ],
        ),
    ],
)
@pytest.mark.parametrize("mock_uuid", [uuid.uuid4()])
@freeze_time("2020-11-11 01:00:15")
def test_parse_survey(
    metadata_handler,
    secrets_handler,
    catalog_handler,
    s3_handler,
    qualtrics_handler,
    env_config,
    logger,
    job_params,
    mock_uuid,
    expected_input,
    expected_output,
    mocker,
):
    job_params["params"]["input"] = {
        "survey_id": "SV_XXXXXXXXXX",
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

    response = Response()
    response._content = json.dumps(expected_input).encode("utf-8")
    response.status_code = 200

    assert list(job._parse_survey(response)) == expected_output
