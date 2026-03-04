# Python Standard Library
import json
from unittest.mock import Mock, patch

# Third Party Dependencies
import pytest
from requests import Response

# Baku Dependencies
from automation.handlers.github import GithubRepo
from automation.handlers.github.exceptions import GithubPullRequestException


@pytest.mark.parametrize(
    "repo, title, pull_request_description, head_branch_name, base_branch_name, status_code, response_body",
    [
        (
            "baku",
            "JIR-001 New audit log pipeline for db1 public.table1",
            "JIR-001 New audit log pipeline for db1 public.table1",
            "JIR-001-db1-public.table1",
            "master",
            200,
            {"status": "success"},
        ),
        (
            "baku",
            "JIR-002 New audit log pipeline for db2 public.table2",
            "JIR-002 New audit log pipeline for db2 public.table2",
            "JIR-002-db2-public.table2",
            "Invalid Base Branch",
            422,
            {"status": "failed"},
        ),
    ],
)
@patch(
    "automation.handlers.github.GithubRepo._get_github_credentials",
    return_value={"access_token": "fake-access-token"},
)
@patch(
    "git.Repo.__init__", return_value=None
)  # Needed because git.Repo.__init__ will check if the repo is a github one
def test_create_pull_request(
    mock__get_github_credentials,
    mock_repo,
    repo,
    title,
    pull_request_description,
    head_branch_name,
    base_branch_name,
    status_code,
    response_body,
):
    """The function "create_pull_request" opens a new Pull Request using the Github Rest API.

    It uses the "requests" library to make the API call so the test mocks the "Response" interface from this library
    to test the expected behaviour as well as the params submitted to the request.
    """

    # Mock objects based on GitPython library
    fake_git_cli = Mock(spec=["add", "checkout", "push", "status"])
    fake_origin = Mock(spec=["push"])
    fake_index = Mock(spec=["commit"])
    fake_head = Mock(spec=["reset", "checkout"])
    fake_head.name = head_branch_name
    fake_repo = Mock(spec=["create_head", "remote", "remotes"])
    fake_repo.git = fake_git_cli
    fake_repo.head = fake_head
    fake_repo.index = fake_index
    fake_repo.create_head.return_value = fake_head
    fake_repo.remote.return_value = fake_origin

    test_repo = GithubRepo(repo)
    test_repo.repo = fake_repo

    api_response = Response()
    api_response.status_code = status_code
    api_response._content = json.dumps(response_body).encode("ascii")
    api_response.encoding = "utf-8"

    # Mock call to external API
    with patch("requests.post", return_value=api_response) as api_call:
        # It should return the response body if response is OK.
        if api_response.ok:
            pr = test_repo.create_pull_request(
                title=title,
                pull_request_description=pull_request_description,
                commit_message="commit_message",
                head_branch_name=head_branch_name,
                base_branch_name=base_branch_name,
            )
            assert pr == response_body

        # It should raise an error if response is not OK.
        if not api_response.ok:
            with pytest.raises(
                GithubPullRequestException,
                match=f"Failed to open Pull Request: {status_code} {api_response.text}",
            ):
                test_repo.create_pull_request(
                    title=title,
                    pull_request_description=pull_request_description,
                    commit_message="commit_message",
                    head_branch_name=head_branch_name,
                    base_branch_name=base_branch_name,
                )

        # It should make the request with the correct body and headers.
        api_call.assert_called_with(
            "https://api.github.com/repos/n26/baku/pulls",
            headers={
                "Authorization": f"Bearer {test_repo.credentials['access_token']}",
                "Content-Type": "application/json",
                "Accept": "application/vnd.github.v3+json",
            },
            data=json.dumps(
                {
                    "title": title,
                    "body": pull_request_description,
                    "head": head_branch_name,
                    "base": base_branch_name,
                }
            ),
            timeout=10,
        )
