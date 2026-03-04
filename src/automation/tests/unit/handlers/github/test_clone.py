# Python Standard Library
from unittest.mock import Mock, patch

# Baku Dependencies
from automation.handlers.github import GithubRepo


@patch(
    "automation.handlers.github.GithubRepo._get_github_credentials",
    return_value={"app_name": "fake-app-name", "access_token": "fake-access-token"},
)
@patch(
    "git.Repo.__init__", return_value=None
)  # Needed because git.Repo.__init__ will check if the repo is a github one
def test_clone_github_repo(mock__get_github_credentials, mock_repo):
    test_repo = GithubRepo("baku-test")
    test_repo.repo_dir.name = "git://baku.com"

    with patch("git.Repo.clone_from", return_value=Mock(spec=["create_head", "head"])) as clone_func:
        test_repo.clone()

        clone_func.assert_called_with(
            "https://fake-app-name:fake-access-token@github.com/n26/baku-test.git", "git://baku.com", depth=1
        )
