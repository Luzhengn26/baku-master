# Python Standard Library
import json
import os
import tempfile
import time
import uuid
from logging import Logger
from pathlib import Path
from typing import Any

# Third Party Dependencies
import git
import jwt
import requests

# Baku Dependencies
from api.logger import get_logger
from automation.handlers.github.exceptions import GithubCredentialsException, GithubPullRequestException

automation_logger = get_logger("api")


class GithubRepo:
    """
    Class that provides a high level interaction with Github
    """

    def __init__(self, repo_name: str, logger: Logger = automation_logger) -> None:
        self.repo_name = repo_name
        self.credentials = self._get_github_credentials()
        self.repo_dir = tempfile.TemporaryDirectory(prefix=f"{str(uuid.uuid4()).split('-')[0]}_")
        self.repo_path = Path(self.repo_dir.name)
        self.repo = None
        self.logger = logger

    def _get_github_credentials(self) -> dict[str, str]:  # noqa: C901
        # GitHub App credentials
        GITHUB_APP_ID = os.getenv("GITHUB_APP_ID")
        GITHUB_APP_NAME = os.getenv("GITHUB_APP_NAME")
        PRIVATE_KEY = os.getenv("GITHUB_PRIVATE_KEY", "").replace("\\n", "\n")

        if not (GITHUB_APP_ID and PRIVATE_KEY):
            raise GithubCredentialsException("There are some credentials missing for Github")

        # GitHub API endpoints
        GITHUB_API = "https://api.github.com"
        INSTALLATIONS_ENDPOINT = f"{GITHUB_API}/app/installations"

        def generate_jwt(app_id: int, private_key: str) -> str:
            """
            Generate a JWT token to authenticate as the GitHub App.
            """
            now = int(time.time())
            payload = {
                "iat": now,
                "exp": now + 600,
                "iss": app_id,
            }  # Issued at  # Expires in 10 minutes  # GitHub App ID

            jwt_encoded = jwt.encode(payload, private_key, algorithm="RS256")
            return jwt_encoded

        def get_installation_id(jwt_token: str) -> int:
            """
            Fetch the installation ID for the GitHub App.
            """
            headers = {"Authorization": f"Bearer {jwt_token}", "Accept": "application/vnd.github+json"}

            try:
                response = requests.get(INSTALLATIONS_ENDPOINT, headers=headers)
                response.raise_for_status()
                installations = response.json()
            except requests.exceptions.HTTPError as exc:
                self.logger.error("Failed to get installation ID.")
                raise GithubCredentialsException("Failed to get installation ID.") from exc

            # Assuming the app has one installation; handle multiple installations as needed.
            try:
                installation_id = installations[0]["id"]
                return installation_id
            except KeyError as exc:
                self.logger.error("Failed to get installation ID.")
                raise KeyError("Failed to get installation ID.") from exc

        def get_installation_access_token(jwt_token: str, installation_id: int) -> str:
            """
            Generate an installation access token for a specific installation ID.
            """
            headers = {"Authorization": f"Bearer {jwt_token}", "Accept": "application/vnd.github+json"}
            url = f"{GITHUB_API}/app/installations/{installation_id}/access_tokens"

            try:
                response = requests.post(url, headers=headers)
                response.raise_for_status()
                return response.json()["token"]
            except requests.exceptions.HTTPError as exc:
                self.logger.error("Failed to get installation access token.")
                raise GithubCredentialsException("Failed to get installation access token.") from exc

        # Step 1: Generate JWT token
        jwt_token = generate_jwt(GITHUB_APP_ID, PRIVATE_KEY)

        # Step 2: Fetch the installation ID
        installation_id = get_installation_id(jwt_token)

        # Step 3: Generate an installation access token
        access_token = get_installation_access_token(jwt_token, installation_id)

        return {
            "app_name": GITHUB_APP_NAME,
            "access_token": access_token,
        }

    def clone(self):
        """Clone the Github repository from the repo URL"""

        self.repo = git.Repo.clone_from(
            f"https://{self.credentials['app_name']}:{self.credentials['access_token']}@github.com/n26/{self.repo_name}.git",
            self.repo_dir.name,
            depth=1,
        )
        self.logger.info(f"[{self.repo_name}] Repo cloned!")

    def create_pull_request(
        self,
        title: str,
        pull_request_description: str,
        commit_message: str,
        head_branch_name: str,
        base_branch_name: str | None = "master",
        checkout_to_master_after_pr_creation: bool = False,
    ) -> Any:
        """Raise a PR related to the provided branch, using "master" as a default base branch"""

        # Create a new branch and checkout
        branch_uuid = str(uuid.uuid4()).split("-", maxsplit=1)[0]
        head_branch = self.repo.create_head(f"{head_branch_name}-{branch_uuid}")
        head_branch.checkout()
        self.logger.info(f"[{self.repo_name}] Checked out to a new branch: {head_branch.name}")

        # Add, commit, and push everything to the new branch
        self.repo.git.add(all=True)
        self.repo.index.commit(commit_message)
        self.repo.git.push("origin", head_branch.name)
        self.logger.info(f"[{self.repo_name}] Added, committed, and pushed to the new branch: {head_branch.name}")

        # Create PR
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/vnd.github.v3+json",
            "Authorization": f"Bearer {self.credentials['access_token']}",
        }

        payload = {
            "title": title,
            "body": pull_request_description,
            "head": head_branch.name,
            "base": base_branch_name,
        }

        r = requests.post(
            f"https://api.github.com/repos/n26/{self.repo_name}/pulls",
            headers=headers,
            data=json.dumps(payload),
            timeout=10,
        )

        if checkout_to_master_after_pr_creation:
            try:
                self.repo.git.checkout("master")
                self.logger.info(f"[{self.repo_name}] Checked out to the master branch.")
            except git.exc.GitCommandError as e:
                self.logger.info(f"[{self.repo_name}] Failed to checkout branch: {e}")

        if r.ok:
            self.logger.info(f"[{self.repo_name}] Successfully raised PR!")
            time.sleep(2)
            return r.json()
        else:
            raise GithubPullRequestException(
                f"[{self.repo_name}] Failed to open Pull Request: {r.status_code} {r.text}"
            )
