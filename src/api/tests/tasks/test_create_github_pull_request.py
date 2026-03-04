# Python Standard Library
import json
from unittest.mock import patch

# Third Party Dependencies
import pytest
from requests import Response

# Baku Dependencies
from api.tasks.create_github_pull_request import create_github_pull_request


@pytest.mark.parametrize(
    "repo, title, description, head_branch, base_branch, status_code, response_body, github_credentials",
    [
        (
            "baku",
            "[JIR-001] New audit log pipeline for db1 public.table1",
            "[JIR-001] New audit log pipeline for db1 public.table1",
            "JIR-001-db1-public.table1",
            "master",
            200,
            {"status": "success"},
            {
                "username": "baku-github-user",
                "access_token": "fake-token-1",
            },
        ),
        (
            "baku",
            "[JIR-002] New audit log pipeline for db2 public.table2",
            "[JIR-002] New audit log pipeline for db2 public.table2",
            "JIR-002-db2-public.table2",
            "Invalid Base Branch",
            422,
            {"status": "failed"},
            {
                "username": "baku-github-user",
                "access_token": "fake-token-2",
            },
        ),
    ],
)
@patch("api.tasks.get_github_credentials", return_value={})
def test_create_github_pull_request(
    get_github_credentials,
    repo,
    title,
    description,
    head_branch,
    base_branch,
    status_code,
    response_body,
    github_credentials,
):
    """The function "create_github_pull_request" opens a new Pull Request using the Github Rest API.

    It uses the "requests" library to make the API call so the test mocks the "Response" interface from this library
    to test the expected behaviour as well as the params submitted to the request.
    """

    api_response = Response()
    api_response.status_code = status_code
    api_response._content = json.dumps(response_body).encode("ascii")
    api_response.encoding = "utf-8"
    get_github_credentials.return_value = github_credentials

    # Mock call to external API
    with patch("requests.post", return_value=api_response) as api_call:

        # It should return the response body if response is OK.
        if api_response.ok:
            pr = create_github_pull_request(repo, title, description, head_branch, base_branch)
            assert pr == response_body

        # It should raise an error if response is not OK.
        if not api_response.ok:
            with pytest.raises(Exception, match=f"Failed to open Pull Request: {status_code} {api_response.text}"):
                create_github_pull_request(repo, title, description, head_branch, base_branch)

        # It should make the request with the correct body and headers.
        api_call.assert_called_with(
            "https://api.github.com/repos/n26/baku/pulls",
            headers={
                "Authorization": f"Bearer {github_credentials['access_token']}",
                "Content-Type": "application/json",
                "Accept": "application/vnd.github.v3+json",
            },
            data=json.dumps({"title": title, "body": description, "head": head_branch, "base": base_branch}),
        )
