# Python Standard Library
import tempfile
import uuid
from unittest.mock import Mock, patch

# Third Party Dependencies
import pytest
from freezegun import freeze_time

# Baku Dependencies
from api.tasks import create_google_sheet_pipeline
from api.tests.conftest import load_fixture


@freeze_time("2022-04-26 01:00:00")
@pytest.mark.parametrize(
    "jira_ticket, sheet_url, tab_name, requester_email, owner_email, github_credentials, sheet_credentials, automation_results",
    [
        (
            "JIR-001",
            "https://docs.google.com/spreadsheets/d/1234abcd/edit?pli=1#gid=0",
            "fake_tab",
            "requester@n26.com",
            "owner@n26.com",
            {
                "username": "baku-github-user",
                "access_token": "fake-token",
            },
            {
                "keyfile_dict": "fake_keyfile_dict",
            },
            {"pipeline_name": "Import_Fake_Tab_Data", "public_view": "/app/pipeline/fake_tab.sql.jinja2"},
        ),
    ],
)
@patch("uuid.uuid4", return_value=uuid.uuid4())
@patch("api.tasks.create_github_pull_request.create_github_pull_request", return_value={})
@patch("api.tasks.get_github_credentials", return_value={})
@patch("api.tasks.get_google_sheet_credentials", return_value={})
def test_create_google_sheet_pipeline(
    get_google_sheet_credentials,
    get_github_credentials,
    create_pr,
    fake_uuid,
    jira_ticket,
    sheet_url,
    tab_name,
    requester_email,
    owner_email,
    github_credentials,
    sheet_credentials,
    automation_results,
    tests_root_path,
):
    """Testing function in "api.tasks.create_google_sheet_pipeline"

    The outcome of this function is a Pull Request on Github and the tests are validating every call
    made to Github to create branches, commits and Pull Requests as well as the call to run the automation.

    The integration with Github is mostly made with GitPython library.
    """

    # Mock objects based on GitPython library
    branch_id = str(fake_uuid()).split("-")[0]
    fake_git_cli = Mock(spec=["add"])
    fake_origin = Mock(spec=["push"])
    fake_index = Mock(spec=["commit"])
    fake_head = Mock(spec=["reset"])
    fake_head.name = f"{jira_ticket}-{tab_name}-{branch_id}"
    fake_repo = Mock(spec=["remote", "create_head"])
    fake_repo.git = fake_git_cli
    fake_repo.head = fake_head
    fake_repo.index = fake_index
    fake_repo.create_head.return_value = fake_head
    fake_repo.remote.return_value = fake_origin
    get_github_credentials.return_value = github_credentials
    get_google_sheet_credentials.return_value = sheet_credentials

    # Create a temporary directory for the test context.
    with tempfile.TemporaryDirectory(prefix=f"{jira_ticket}_", dir=tests_root_path) as repo_dir:
        # Mock the repository from GitPython library.
        with patch("api.tasks.clone_github_repo", return_value=(fake_repo, fake_head)):
            # Mock the temporary directory for the execution context and use the same for tests.
            with patch("tempfile.TemporaryDirectory") as tmp_dir:
                tmp_dir.return_value.__enter__.return_value = repo_dir

                # Mock call to subprocess to run automation.
                with patch(
                    "automation.n26_google_sheets.generate_pipeline", return_value=automation_results
                ) as FakeAutomation:
                    create_google_sheet_pipeline(jira_ticket, sheet_url, tab_name, requester_email, owner_email)

                    # It should run the automation script with custom DB credentials
                    FakeAutomation.assert_called_with(
                        sheet_url,
                        tab_name,
                        "fra",
                        owner_email,
                        creds={
                            "keyfile_dict": "fake_keyfile_dict",
                        },
                        root_path=repo_dir,
                    )

                    # It should commit and push the results from the automation
                    fake_repo.git.add.assert_called_with(all=True)
                    fake_repo.index.commit.assert_called_with(
                        f"[{jira_ticket}] New google sheet extract pipeline for {tab_name}"
                    )
                    fake_repo.remote.assert_called_with(name="origin")
                    fake_origin.push.assert_called_with(refspec=f"{jira_ticket}-{tab_name}-{branch_id}")

                    pr_description = load_fixture("google_sheets_pr_description.md")

                    create_pr.assert_called_with(
                        repo="baku",
                        title=f"[{jira_ticket}] New google sheet extract pipeline for {tab_name}",
                        description=pr_description,
                        head_branch=f"{jira_ticket}-{tab_name}-{branch_id}",
                        base_branch="master",
                    )
