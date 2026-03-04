# Python Standard Library
from collections.abc import ByteString

# Third Party Dependencies
import pytest
import requests_mock

# Baku Dependencies
from baku.handlers.api import SimpleHTTPHandler


@pytest.mark.parametrize(
    "host, report_path, allow_http, expected_json, expected_text, expected_content",
    [
        ("https://prod-server.com", "v2/reports/sales.json", False, {"sales": 10}, '{"sales": 10}', b'{"sales": 10}'),
        ("http://test-server.com", "v2/reports/sales.json", True, {"sales": 4}, '{"sales": 4}', b'{"sales": 4}'),
    ],
)
def test_json_response(
    host: str, report_path: str, allow_http: bool, expected_json: dict, expected_text: str, expected_content: ByteString
):
    """Test verifies that handler returns expected data"""
    handler = SimpleHTTPHandler(host=host, allow_insecure_http=allow_http)
    with requests_mock.Mocker() as m:
        url = "/".join([host, report_path])
        m.register_uri("GET", url, json=expected_json)
        resp = handler.get(path=report_path)

    assert resp.ok is True
    assert resp.json() == expected_json
    assert resp.text == expected_text
    assert resp.content == expected_content
