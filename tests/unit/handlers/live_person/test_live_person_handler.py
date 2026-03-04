# Python Standard Library
import json

# Third Party Dependencies
import pytest
import requests_mock
from requests import Response

# Baku Dependencies
from baku.exceptions import ApiError, LivePersonError
from baku.handlers.live_person import (
    LIVE_PERSON_DOMAIN_API_TO_SERVICE_MAPPING,
    LivePersonHandler,
)


@pytest.mark.parametrize(
    "domain_api_name, expected_json, expected_domain",
    [
        (
            "Agent Metrics API",
            {"service": "test", "baseURI": "lp.test.com", "account": 11111},
            "lp.test.com",
        ),
    ],
)
def test_get_domain_uri(
    domain_api_name: str,
    expected_json: dict,
    expected_domain: str,
    live_person_handler: LivePersonHandler,
):
    """Test verifies that handler returns expected domain"""
    # Construct the expected URL from handler's host and path
    expected_url = f"{live_person_handler.host}{live_person_handler.domain_retrieval_path}".format(
        account_id=live_person_handler.account_id,
        service=LIVE_PERSON_DOMAIN_API_TO_SERVICE_MAPPING[domain_api_name],
    )
    with requests_mock.Mocker() as m:
        m.register_uri(
            "GET",
            expected_url,
            json=expected_json,
        )
        domain_uri = live_person_handler.get_domain_uri(domain_api_name=domain_api_name)

    assert domain_uri == expected_domain


@pytest.mark.parametrize(
    "domain_api_name, expected_json, expected_domain",
    [
        (
            "INVALID DOMAIN NAME",
            {"service": "test", "baseURI": "lp.test.com", "account": 11111},
            "lp.test.com",
        ),
    ],
)
def test_get_domain_uri_negative_scenario(
    domain_api_name: str,
    expected_json: dict,
    expected_domain: str,
    live_person_handler: LivePersonHandler,
):
    """Test verifies that handler fails when a provided domain isn't defined in the mapping"""
    with pytest.raises(
        LivePersonError,
        match=f"Domain name '{domain_api_name}' does not exist in the domain-to-service mapping dictionary",
    ):
        live_person_handler.get_domain_uri(domain_api_name=domain_api_name)


@pytest.mark.parametrize(
    "response_status_code, response_body",
    [
        # 1. Positive test case
        (200, {"success": True}),
        # 2. Positive test case - Check if the method can process response with the positive hidden status code
        (200, {"some_key": "some_value", "meta": {"responseCode": 200}}),
    ],
)
def test_process_response(
    response_status_code: int,
    response_body: dict,
    live_person_handler: LivePersonHandler,
    mocker,
):
    """Test verifies that handler successfully processes valid responses"""
    response = Response()
    response.status_code = response_status_code
    response._content = json.dumps(response_body).encode("utf-8")
    mocker.patch.object(response, "request", spec=True)
    live_person_handler.process_response(response)


@pytest.mark.parametrize(
    "response_status_code, response_body, expected_exception",
    [
        # 1. Expects function to Fail because of status code 400 hidden in the response. Raises LivePersonError
        (200, {"some_key": "some_value", "meta": {"responseCode": 400}}, LivePersonError),
        # 2. Expects function to Fail because of 403 status code in response. Raises LivePersonError
        (403, {}, LivePersonError),
        # 3. Expects function to Fail because of 502 status code in response. Raises ApiError
        (502, {}, ApiError),
    ],
)
def test_process_response_negative_scenario(
    response_status_code: int,
    response_body: dict,
    expected_exception: Exception,
    live_person_handler: LivePersonHandler,
    mocker,
):
    """Test verifies that handler fails on processioning invalid responses"""
    response = Response()
    response.status_code = response_status_code
    response._content = json.dumps(response_body).encode("utf-8")
    mocker.patch.object(response, "request", spec=True)
    with pytest.raises(expected_exception):
        live_person_handler.process_response(response)
