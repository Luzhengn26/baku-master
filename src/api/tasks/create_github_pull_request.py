# Python Standard Library
import json

# Third Party Dependencies
import requests

# Baku Dependencies
from api import tasks
from api.logger import get_logger

logger = get_logger("api")

GITHUB_PR_API = "https://api.github.com/repos/n26/{repo}/pulls"


def create_github_pull_request(repo: str, title: str, description: str, head_branch: str, base_branch: str) -> dict:
    """Creates the pull request on Github using the API directly.
    It tries to autenticate in the API using a Github APP.
    """
    access_token = tasks.get_github_credentials()["access_token"]
    headers = {"Content-Type": "application/json", "Accept": "application/vnd.github.v3+json"}

    if access_token is not None:
        headers["Authorization"] = f"Bearer {access_token}"

    payload = {
        "title": title,
        "body": description,
        "head": head_branch,
        "base": base_branch,
    }

    r = requests.post(GITHUB_PR_API.format(repo=repo), headers=headers, data=json.dumps(payload))

    if r.ok:
        return r.json()
    else:
        err = Exception(f"Failed to open Pull Request: {r.status_code} {r.text}")
        logger.debug(str(err))

        raise err
