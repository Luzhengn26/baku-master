# Python Standard Library
import os
from unittest.mock import patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.handlers.github import GithubRepo


@pytest.mark.parametrize(
    "app_id, app_name, private_key, expected_credentials",
    [
        (
            "test_app_id",
            "test_app_name",
            "test_private_key",
            {
                "app_name": "test_app_name",
                "access_token": "dummy_access_token",
            },
        ),
    ],
)
@patch("requests.get")
@patch("requests.post")
@patch("jwt.encode")
def test_get_db_credentials(
    mock_jwt_encode, mock_requests_post, mock_requests_get, app_id, app_name, private_key, expected_credentials
):
    # Mock the JWT token generation
    mock_jwt_encode.return_value = "dummy_jwt_token"

    # Mock the GET request to fetch installation ID
    mock_requests_get.return_value.json.return_value = [{"id": 12345}]
    mock_requests_get.return_value.status_code = 200

    # Mock the POST request to generate installation access token
    mock_requests_post.return_value.json.return_value = {"token": "dummy_access_token"}
    mock_requests_post.return_value.status_code = 201

    # Call the function under test
    mock_time_value = 1630000000
    with patch("time.time", return_value=mock_time_value):
        patch.object(
            GithubRepo,
            "__init__",
            return_value=None,
        )
        with patch.dict(
            os.environ,
            {
                "GITHUB_APP_ID": app_id,
                "GITHUB_APP_NAME": app_name,
                "GITHUB_PRIVATE_KEY": private_key,
            },
        ):
            test_repository = GithubRepo("test_repository")
            output_credentials = test_repository._get_github_credentials()
            assert output_credentials == expected_credentials
