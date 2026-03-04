# Python Standard Library
import subprocess
from unittest.mock import patch

# Baku Dependencies
from scripts.iam_automation.config import USER_GROUPS_YAML_PATH
from scripts.iam_automation.github_pr import (
    create_pr,
    format_branch_name,
    format_commit_message,
    format_pr_body,
)
from scripts.iam_automation.models import RoleAssignment, UserProvisionRequest


class TestFormatBranchName:
    def test_returns_ticket_key_and_username(self, sample_user_request):
        result = format_branch_name(sample_user_request)

        assert result.startswith("DWH-6354-add-jane-doe-reader-")
        assert len(result) == len("DWH-6354-add-jane-doe-reader-") + 6

    def test_uses_first_ticket_key(self):
        request = UserProvisionRequest(
            email="test@example.com",
            redshift_username="test_user",
            roles=[
                RoleAssignment(role="group_a", ticket_key="DWH-1111"),
                RoleAssignment(role="group_b", ticket_key="DWH-2222"),
            ],
        )

        result = format_branch_name(request)

        assert result.startswith("DWH-1111-add-test-user-")
        assert len(result) == len("DWH-1111-add-test-user-") + 6


class TestFormatCommitMessage:
    def test_single_group(self, sample_user_request):
        result = format_commit_message(sample_user_request, ["n26_users"])

        assert result == "[DWH-6354] Add jane_doe_reader to n26_users"

    def test_multiple_groups(self, sample_user_request):
        result = format_commit_message(sample_user_request, ["n26_users", "credit_risk"])

        assert result == "[DWH-6354] Add jane_doe_reader to n26_users, credit_risk"


class TestFormatPrBody:
    def test_contains_markdown_header(self, sample_user_request):
        result = format_pr_body(sample_user_request)

        assert "### :gem: Redshift User Group Provisioning" in result

    def test_contains_user_info(self, sample_user_request):
        result = format_pr_body(sample_user_request)

        assert ":bust_in_silhouette: **User**: jane.doe@example.com (`jane_doe_reader`)" in result

    def test_contains_table_with_jira_links(self, sample_user_request):
        result = format_pr_body(sample_user_request)

        assert "| `n26_users` | [DWH-6354](https://number26-jira.atlassian.net/browse/DWH-6354) |" in result
        assert "| `credit_risk` | [DWH-6355](https://number26-jira.atlassian.net/browse/DWH-6355) |" in result

    def test_table_header_present(self, sample_user_request):
        result = format_pr_body(sample_user_request)

        assert "| Group | Ticket |" in result
        assert "|-------|--------|" in result

    def test_contains_tasks_section(self, sample_user_request):
        result = format_pr_body(sample_user_request)

        assert "#### :butterfly: Tasks" in result
        assert "- [ ] Review group membership is correct" in result
        assert "- [ ] Merge this PR" in result
        assert "- [ ] Verify user can connect to Redshift after deploy" in result

    def test_contains_notes_section(self, sample_user_request):
        result = format_pr_body(sample_user_request)

        assert "#### :page_with_curl: Notes" in result
        assert "pipelines/maintenance/redshift/security/redshift-manage-user-groups-eu.yaml" in result
        assert "This PR was created automatically by the IAM automation script." in result


class TestCreatePr:
    @patch("scripts.iam_automation.github_pr.shutil.rmtree")
    @patch("scripts.iam_automation.github_pr.tempfile.mkdtemp")
    @patch("scripts.iam_automation.github_pr.subprocess.run")
    def test_uses_temporary_worktree(self, mock_run, mock_mkdtemp, mock_rmtree, sample_user_request, tmp_path):
        # Given: a repo dir with the YAML file present
        repo_dir = tmp_path / "repo"
        yaml_file = repo_dir / USER_GROUPS_YAML_PATH
        yaml_file.parent.mkdir(parents=True, exist_ok=True)
        yaml_file.write_text("modified yaml content")

        tmp_wt = tmp_path / "worktree"
        tmp_wt.mkdir()
        mock_mkdtemp.return_value = str(tmp_wt)

        # Make the worktree YAML path exist for write_text
        wt_yaml = tmp_wt / USER_GROUPS_YAML_PATH
        wt_yaml.parent.mkdir(parents=True, exist_ok=True)
        wt_yaml.write_text("placeholder")

        pr_url = "https://github.com/n26/baku/pull/14500"
        mock_run.return_value = subprocess.CompletedProcess(args=[], returncode=0, stdout=f"{pr_url}\n", stderr="")

        # When
        result = create_pr(repo_dir, sample_user_request, ["n26_users", "credit_risk"])

        # Then: PR URL is returned
        assert result == pr_url

        # And: the worktree YAML was written with modified content
        assert wt_yaml.read_text() == "modified yaml content"

        # And: key commands were called
        commands = [c[0][0] for c in mock_run.call_args_list]

        # fetch, worktree add, add, commit, push, gh pr create, worktree remove, branch -D
        assert commands[0] == ["git", "fetch", "origin", "master"]
        assert commands[1][0:3] == ["git", "worktree", "add"]
        assert "-b" in commands[1]
        assert commands[2] == ["git", "add", USER_GROUPS_YAML_PATH]
        assert commands[3][0:2] == ["git", "commit"]
        assert commands[4][0:2] == ["git", "push"]
        assert commands[5][0:3] == ["gh", "pr", "create"]

    @patch("scripts.iam_automation.github_pr.shutil.rmtree")
    @patch("scripts.iam_automation.github_pr.tempfile.mkdtemp")
    @patch("scripts.iam_automation.github_pr.subprocess.run")
    def test_cleans_up_worktree_on_success(self, mock_run, mock_mkdtemp, mock_rmtree, sample_user_request, tmp_path):
        # Given
        repo_dir = tmp_path / "repo"
        yaml_file = repo_dir / USER_GROUPS_YAML_PATH
        yaml_file.parent.mkdir(parents=True, exist_ok=True)
        yaml_file.write_text("content")

        tmp_wt = tmp_path / "worktree"
        tmp_wt.mkdir()
        mock_mkdtemp.return_value = str(tmp_wt)

        wt_yaml = tmp_wt / USER_GROUPS_YAML_PATH
        wt_yaml.parent.mkdir(parents=True, exist_ok=True)
        wt_yaml.write_text("")

        mock_run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="https://github.com/n26/baku/pull/1\n", stderr=""
        )

        # When
        create_pr(repo_dir, sample_user_request, ["n26_users"])

        # Then: cleanup commands were called (worktree remove + branch -D)
        commands = [c[0][0] for c in mock_run.call_args_list]
        assert any("worktree" in cmd and "remove" in cmd for cmd in commands)
        assert any("branch" in cmd and "-D" in cmd for cmd in commands)

    @patch("scripts.iam_automation.github_pr.shutil.rmtree")
    @patch("scripts.iam_automation.github_pr.tempfile.mkdtemp")
    @patch("scripts.iam_automation.github_pr.subprocess.run")
    def test_cleans_up_worktree_on_failure(self, mock_run, mock_mkdtemp, mock_rmtree, sample_user_request, tmp_path):
        # Given: the commit step fails
        repo_dir = tmp_path / "repo"
        yaml_file = repo_dir / USER_GROUPS_YAML_PATH
        yaml_file.parent.mkdir(parents=True, exist_ok=True)
        yaml_file.write_text("content")

        tmp_wt = tmp_path / "worktree"
        tmp_wt.mkdir()
        mock_mkdtemp.return_value = str(tmp_wt)

        wt_yaml = tmp_wt / USER_GROUPS_YAML_PATH
        wt_yaml.parent.mkdir(parents=True, exist_ok=True)
        wt_yaml.write_text("")

        call_count = 0

        def side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            # Fail on the 4th call (git commit)
            if call_count == 4:
                raise subprocess.CalledProcessError(1, "git commit")
            return subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")

        mock_run.side_effect = side_effect

        # When / Then: error propagates
        try:
            create_pr(repo_dir, sample_user_request, ["n26_users"])
        except subprocess.CalledProcessError:
            pass

        # And: cleanup still runs (worktree remove + branch -D)
        commands = [c[0][0] for c in mock_run.call_args_list]
        assert any("worktree" in cmd and "remove" in cmd for cmd in commands)
        assert any("branch" in cmd and "-D" in cmd for cmd in commands)

    @patch("scripts.iam_automation.github_pr.shutil.rmtree")
    @patch("scripts.iam_automation.github_pr.tempfile.mkdtemp")
    @patch("scripts.iam_automation.github_pr.subprocess.run")
    def test_raises_on_empty_gh_output(self, mock_run, mock_mkdtemp, mock_rmtree, sample_user_request, tmp_path):
        # Given: gh pr create returns empty output
        repo_dir = tmp_path / "repo"
        yaml_file = repo_dir / USER_GROUPS_YAML_PATH
        yaml_file.parent.mkdir(parents=True, exist_ok=True)
        yaml_file.write_text("content")

        tmp_wt = tmp_path / "worktree"
        tmp_wt.mkdir()
        mock_mkdtemp.return_value = str(tmp_wt)

        wt_yaml = tmp_wt / USER_GROUPS_YAML_PATH
        wt_yaml.parent.mkdir(parents=True, exist_ok=True)
        wt_yaml.write_text("")

        mock_run.return_value = subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")

        # When / Then: RuntimeError is raised
        try:
            create_pr(repo_dir, sample_user_request, ["n26_users"])
            assert False, "Expected RuntimeError"
        except RuntimeError as exc:
            assert "empty output" in str(exc)
