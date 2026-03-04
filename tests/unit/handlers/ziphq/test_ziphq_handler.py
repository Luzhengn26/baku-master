# Python Standard Library
from unittest.mock import MagicMock, patch

# Third Party Dependencies
import pytest
import requests

# Baku Dependencies
from baku import exceptions
from baku.handlers.api.ziphq_handler import ZiphqHandler


@pytest.fixture
def handler():
    return ZiphqHandler(api_token="dummy_token", host="test.ziphq.com")


def test_init_sets_attributes(handler):
    assert handler.host == "test.ziphq.com"
    assert handler.api_token == "dummy_token"
    assert handler.session.headers["Zip-Api-Key"] == "dummy_token"
    assert handler.session.headers["accept"] == "application/json"


@patch("baku.handlers.api.ziphq_handler.ZiphqHandler._get_with_retry")
def test_yield_records_single_page(mock_get_with_retry, handler):
    mock_response = {"list": [{"id": 1, "name": "foo"}], "next_page_token": None}
    mock_get_with_retry.return_value = mock_response

    records = list(handler.yield_records("approvals"))
    assert len(records) == 1
    assert records[0] == [{"id": 1, "name": "foo"}]
    mock_get_with_retry.assert_called_once()


@patch("baku.handlers.api.ziphq_handler.ZiphqHandler._get_with_retry")
def test_yield_records_multiple_pages(mock_get_with_retry, handler):
    # First call returns a next_page_token, second does not
    first_response = {"list": [{"id": 1}], "next_page_token": "token123"}
    second_response = {"list": [{"id": 2}], "next_page_token": None}
    mock_get_with_retry.side_effect = [first_response, second_response]

    records = list(handler.yield_records("budgets"))
    assert records == [[{"id": 1}], [{"id": 2}]]
    assert mock_get_with_retry.call_count == 2


@patch("baku.handlers.api.ziphq_handler.requests.Session.get")
def test_get_with_retry_success(mock_get, handler):
    expected_result = {"list": [], "next_page_token": None}
    mock_response = MagicMock()
    mock_response.ok = True
    mock_response.json.return_value = expected_result
    mock_get.return_value = mock_response

    result = handler._get_with_retry("https://test.ziphq.com/approvals", {})
    assert result == expected_result
    mock_get.assert_called_once()


@patch("time.sleep", return_value=None)
@patch("baku.handlers.api.ziphq_handler.requests.Session.get")
def test_get_with_retry_raises_api_error_on_exception(mock_get, mock_sleep, handler):
    mock_get.side_effect = requests.exceptions.RequestException("Network error")
    with pytest.raises(exceptions.ApiError) as excinfo:
        handler._get_with_retry("https://test.ziphq.com/approvals", {})
    assert "API call failed" in str(excinfo.value)


@patch("time.sleep", return_value=None)
@patch("baku.handlers.api.ziphq_handler.requests.Session.get")
def test_get_with_retry_raises_api_error_on_bad_status(mock_get, mock_sleep, handler):
    mock_response = MagicMock()
    mock_response.ok = False
    mock_response.status_code = 500
    mock_response.text = "Internal Server Error"
    mock_response.reason = "Server Error"
    mock_get.return_value = mock_response

    with pytest.raises(exceptions.ApiError) as excinfo:
        handler._get_with_retry("https://test.ziphq.com/approvals", {})
    assert "API responded with status code 500" in str(excinfo.value)


@patch("time.sleep", return_value=None)
@patch("baku.handlers.api.ziphq_handler.requests.Session.get")
def test_get_with_retry_recovers_from_api_error_on_bad_status(mock_get, mock_sleep, handler):
    mock_response_429 = MagicMock()
    mock_response_429.ok = False
    mock_response_429.status_code = 429
    mock_response_429.text = "Rate limit reached"
    mock_response_429.reason = "Rate limit reached"

    expected_response = {"list": [], "next_page_token": None}
    mock_response_200 = MagicMock()
    mock_response_200.ok = True
    mock_response_200.status_code = 200
    mock_response_200.text = ""
    mock_response_200.reason = ""
    mock_response_200.json.return_value = expected_response

    # Simulate two 429 responses followed by a successful 200 response
    mock_get.side_effect = [mock_response_429] * 2 + [mock_response_200]

    assert expected_response == handler._get_with_retry("https://test.ziphq.com/approvals", {})
