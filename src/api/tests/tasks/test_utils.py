# Python Standard Library
import os
from unittest.mock import Mock, call, patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from api.tasks.utils import (
    clone_github_repo,
    get_github_credentials,
    get_google_sheet_credentials,
    get_pipeline_path_by_name,
    github_search_files,
    is_path_excluded,
)


@patch("requests.get")
@patch("requests.post")
@patch("jwt.encode")
def test_get_github_credentials(mock_jwt_encode, mock_requests_post, mock_requests_get):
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
        with patch.dict(
            os.environ,
            {
                "GITHUB_APP_ID": "dummy_app_id",
                "GITHUB_APP_NAME": "dummy_app_name",
                "GITHUB_PRIVATE_KEY": "dummy_private_key",
            },
        ):
            credentials = get_github_credentials()

            # Assert that the final returned access_token is the dummy value
            assert credentials == {"app_name": "dummy_app_name", "access_token": "dummy_access_token"}

            # Validate calls
            mock_jwt_encode.assert_called_once_with(
                {"iat": 1630000000, "exp": 1630000600, "iss": "dummy_app_id"}, "dummy_private_key", algorithm="RS256"
            )
            mock_requests_get.assert_called_once_with(
                "https://api.github.com/app/installations",
                headers={"Authorization": "Bearer dummy_jwt_token", "Accept": "application/vnd.github+json"},
            )
            mock_requests_post.assert_called_once_with(
                "https://api.github.com/app/installations/12345/access_tokens",
                headers={"Authorization": "Bearer dummy_jwt_token", "Accept": "application/vnd.github+json"},
            )


def test_get_google_sheet_credentials(customize_envs):
    fake_envs = {"GOOGLE_SHEETS_KEYFILE_DICT": "fake-keyfile-dict"}
    with customize_envs(fake_envs):
        assert get_google_sheet_credentials() == {"keyfile_dict": "fake-keyfile-dict"}


@patch("uuid.uuid4", return_value="ac90480c")
def test_clone_github_repo(_fake_uuid, customize_envs):
    fake_repo = Mock(spec=["create_head", "head"])
    fake_head = Mock(spec=["reference", "reset"])
    fake_repo.head = fake_head

    with patch("git.Repo.clone_from", return_value=fake_repo) as clone_func:
        with customize_envs({"GITHUB_ACCESS_TOKEN": "fake-access-token"}):
            repo_name = "baku-test"
            github_creds = {"app_name": "dummy_app_name", "access_token": "fake-access-token"}
            jira_ticket = "DWH-000"
            identifier = "test"
            repo_dir = "git://baku.com"

            clone_github_repo(repo_name, github_creds, repo_dir, jira_ticket=jira_ticket, identifier=identifier)

            clone_func.assert_called_with(
                "https://dummy_app_name:fake-access-token@github.com/n26/baku-test.git", "git://baku.com", depth=1
            )
            fake_repo.create_head.assert_called_with("DWH-000-test-ac90480c")
            fake_head.reset.assert_called_with(index=True, working_tree=True)
            assert os.getenv("GITHUB_ACCESS_TOKEN") == "fake-access-token"


def test_github_search_files():
    fake_response = Mock(spec=["text", "headers"])
    fake_response.text = """
        {\"items\":
            [{
                \"repository\": {\"name\": \"baku\"},
                \"path\": \"src/foo.yaml\",
                \"html_url\": \"https://baku.com/foo.yaml\"
            }]
        }
    """
    fake_response.headers = {"Link": '<https://api.github.com/search/code?q=fake_table+org%3An26&page=2>; rel="next"'}

    with patch("requests.get", return_value=fake_response) as fake_get:
        with patch("api.tasks.utils.get_github_credentials", return_value={"access_token": "fake-token"}):
            results = github_search_files("fake_table")
            fake_get.assert_has_calls(
                [
                    call(
                        "https://api.github.com/search/code?per_page=100&q=fake_table%20org%3An26",
                        headers={
                            "Content-Type": "application/json",
                            "Accept": "application/vnd.github.v3+json",
                            "Authorization": "Bearer fake-token",
                        },
                    ),
                    call(
                        "https://api.github.com/search/code?q=fake_table+org%3An26&page=2",
                        headers={
                            "Content-Type": "application/json",
                            "Accept": "application/vnd.github.v3+json",
                            "Authorization": "Bearer fake-token",
                        },
                    ),
                ]
            )
            assert dict(results) == {"baku": [{"path": "src/foo.yaml", "url": "https://baku.com/foo.yaml"}]}


@pytest.mark.parametrize(
    "pipeline_path, current_user, expected_result",
    [
        ("pipelines/consumer-survey/import-customer-survey.yaml", "test@n26.com", False),
        ("pipelines/debugging-demo/debugging-demo.yaml", "test@n26.com", False),
        (
            "pipelines/maintenance/postgres/pg-vacuum-analyze/pg-dwh-vacuum-analyze.yaml",
            "dataengineering-dwh@n26.com",
            False,
        ),
        ("pipelines/consumer-survey/import-customer-survey.yaml", "dataengineering-dwh@n26.com", False),
        ("pipelines/consumer-survey/import-customer-survey.yaml", "excluded@n26.com", True),
        ("pipelines/debugging-demo/debugging-demo.yaml", "excluded@n26.com", True),
        ("pipelines/maintenance/postgres/pg-vacuum-analyze/pg-dwh-vacuum-analyze.yaml", "test@n26.com", True),
    ],
)
def test_exclusion_for_pipeline_triggering(pipeline_path, current_user, expected_result):
    assert is_path_excluded(pipeline_path=pipeline_path, current_user=current_user) is expected_result


@pytest.mark.parametrize(
    "pipeline_name, expected_pipeline_path",
    [
        ("Import_Customer_Survey_Response", "pipelines/consumer-survey/import-customer-survey.yaml"),
        ("Debugging_Demo", "pipelines/debugging-demo/debugging-demo.yaml"),
    ],
)
def test_get_pipeline_path_by_name(pipeline_name, expected_pipeline_path, pipelines_root):
    pipeline_path = get_pipeline_path_by_name(pipeline_name, pipelines_location=str(pipelines_root))
    assert expected_pipeline_path in pipeline_path
    assert pipeline_path.endswith("yaml")


@pytest.mark.parametrize(
    "pipeline_name",
    ["Non-existing_Pipeline"],
)
def test_get_wrong_pipeline_path_by_name(pipeline_name, pipelines_root):
    with pytest.raises(
        FileNotFoundError, match=f"No pipeline can be found for Non-existing_Pipeline in {str(pipelines_root)}"
    ):
        get_pipeline_path_by_name(pipeline_name=pipeline_name, pipelines_location=str(pipelines_root))
