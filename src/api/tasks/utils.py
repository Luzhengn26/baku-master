# Python Standard Library
import json
import os
import pathlib
import time
import urllib.parse
import uuid
from collections import defaultdict
from typing import Any

# Third Party Dependencies
import git
import jwt
import psycopg2
import psycopg2.extras
import requests
from git import Head, Repo

# Baku Dependencies
from api import api_config, exceptions
from api.logger import get_logger

logger = get_logger("api")


def get_github_credentials() -> dict:
    # GitHub App credentials
    GITHUB_APP_ID = os.getenv("GITHUB_APP_ID")
    GITHUB_APP_NAME = os.getenv("GITHUB_APP_NAME")
    PRIVATE_KEY = os.getenv("GITHUB_PRIVATE_KEY", "").replace("\\n", "\n")

    # GitHub API endpoints
    GITHUB_API = "https://api.github.com"
    INSTALLATIONS_ENDPOINT = f"{GITHUB_API}/app/installations"

    def generate_jwt(app_id: int, private_key: str) -> str:
        """
        Generate a JWT token to authenticate as the GitHub App.
        """
        now = int(time.time())
        payload = {"iat": now, "exp": now + 600, "iss": app_id}  # Issued at  # Expires in 10 minutes  # GitHub App ID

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
            logger.error("Failed to get installations.")
            raise exc

        # Assuming the app has one installation; handle multiple installations as needed.
        try:
            installation_id = installations[0]["id"]
            return installation_id
        except KeyError as exc:
            logger.error("Failed to get installation ID.")
            raise exc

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
            logger.error("Failed to get installation access token.")
            raise exc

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


def get_redshift_credentials() -> dict:
    return {
        "host": os.getenv("REDSHIFT_DWH_HOST", ""),
        "port": os.getenv("REDSHIFT_DWH_PORT", ""),
        "database": os.getenv("REDSHIFT_DWH_DB_NAME", ""),
        "user": os.getenv("REDSHIFT_DWH_USER", ""),
        "password": os.getenv("REDSHIFT_DWH_PASSWORD", ""),
    }


# in staging and local env baku_db is a provisioned instance
def get_baku_db_credentials() -> dict:
    return {
        "host": os.getenv("BAKU_DB_HOST", ""),
        "port": os.getenv("BAKU_DB_PORT", ""),
        "database": os.getenv("BAKU_DB_NAME", ""),
        "user": os.getenv("BAKU_DB_USER", ""),
        "password": os.getenv("BAKU_DB_PASSWORD", ""),
    }


def get_google_sheet_credentials() -> dict[str, Any]:
    return {"keyfile_dict": os.getenv("GOOGLE_SHEETS_KEYFILE_DICT", "")}


def clone_github_repo(
    repo_name: str,
    github_creds: dict[str, Any],
    repo_dir: str,
    jira_ticket: str | None = None,
    identifier: str | None = None,
) -> tuple[Repo, Head]:

    os.environ["GITHUB_ACCESS_TOKEN"] = str(github_creds["access_token"])
    clone_url = (
        api_config["repo_url"]
        .replace("[app_name]", github_creds["app_name"])
        .replace("[access_token]", github_creds["access_token"])
        .replace("[repo_name]", repo_name)
    )
    repo = git.Repo.clone_from(clone_url, repo_dir, depth=1)
    logger.info("Repository cloned")

    # Switch to new branch
    branch_uid = str(uuid.uuid4()).split("-")[0]
    new_branch = repo.create_head(f"{jira_ticket}-{identifier}-{branch_uid}")
    repo.head.reference = new_branch
    repo.head.reset(index=True, working_tree=True)

    return repo, new_branch


def github_search_files(term, repo_name=None, url=None, results=None):
    """Use Github API to search for a term.
    Recursively walk throught the pagination and accumulate results.
    """
    results = defaultdict(list) if results is None else results
    access_token = get_github_credentials()["access_token"]
    headers = {"Content-Type": "application/json", "Accept": "application/vnd.github.v3+json"}

    if access_token is not None:
        headers["Authorization"] = f"Bearer {access_token}"

    # Format URL for first iteraction.
    if not url:
        # @see: https://docs.github.com/en/rest/search#constructing-a-search-query
        filters = [term, "org:n26"]
        filters += [f"repo:{repo_name}"] if repo_name else []
        url = "https://api.github.com/search/code?per_page=100&q=" + urllib.parse.quote(" ".join(filters))

    # Format response and append to results.
    response = requests.get(url, headers=headers)
    items = json.loads(response.text).get("items", [])
    for item in items:
        results[item["repository"]["name"]].append({"path": item["path"], "url": item["html_url"]})

    # Check if there is a next page in the pagination and call itself with next page.
    # @see: https://docs.github.com/en/rest/guides/traversing-with-pagination#link-header
    if response.headers.get("Link"):
        refs = response.headers["Link"].split(",")
        refs = {i.split(";")[1].strip(): i.split(";")[0].strip() for i in refs}

        if 'rel="next"' in refs:
            next_url = refs['rel="next"'].lstrip("<").rstrip(">")
            if next_url != url:
                next_results = github_search_files(term, repo_name, url=next_url, results=results)
                for k, next_values in next_results.items():
                    # Deduplicate results.
                    #  - Converts the list of dicts (current + new ones) to a list of tuples
                    #  - Use a set to remove duplicated
                    #  - Convert back to list of dicts.
                    results[k] = [dict(t) for t in {tuple(d.items()) for d in results[k] + next_values}]

    return results


def is_path_excluded(pipeline_path, current_user=None):
    """Checks if pipeline is excluded from triggering for specific user"""
    if not current_user or current_user in api_config["excluded_users"]:
        return True
    if current_user not in api_config["super_users"]:
        for exclusion in api_config["excluded_pipelines"]:
            if exclusion in pipeline_path:
                return True
    return False


def get_pipeline_path_by_name(pipeline_name: str, pipelines_location: str = api_config["default_pipeline_location"]):
    """
    Finds pipeline file path by provided pipeline short name.
    Pipelines are searched inside folder provided in `pipeline_path` argument.
    Selected pipeline sub-folders are be excluded from triggering, these can be added
    in `EXCLUDED_PIPELINES` global variable.
    """
    LINES_TO_READ = 2  # pipeline name is expected to be on first line, reading more lines cover possible corner cases
    # TODO move cache outside this function when UI is ready
    # we use temporary cache in order to provide some user delay in UI
    pipeline_name_filepath_cache = {}

    if not pipeline_name:
        raise FileNotFoundError("Pipeline name cannot be empty!")

    logger.info(f"Searching for pipeline file in {pipelines_location} for scheduling...")
    for pipeline_filename in pathlib.Path(pipelines_location).rglob(f"*{api_config['expected_pipeline_filetype']}"):
        with open(pipeline_filename, "r") as file:
            for _ in range(0, LINES_TO_READ):
                line = file.readline()
                if line.startswith("name:"):  # excludes corner cases like commented lines with name present, etc.
                    line = line.split("name:")
                    if line[1] is not None:
                        parsed_pipeline_name = line[1].strip()
                        # check if it's a tmp cloned folder, and update the path
                        if not str(pipeline_filename).startswith(api_config["default_pipeline_location"]):
                            local_pipeline_filename = str(pipeline_filename).split("/pipelines/")[1]
                            pipeline_filename = f"{api_config['default_pipeline_location']}/{local_pipeline_filename}"
                        pipeline_name_filepath_cache[parsed_pipeline_name] = str(pipeline_filename)
                        break

    try:
        return pipeline_name_filepath_cache[pipeline_name]
    except KeyError as exc:
        raise FileNotFoundError(f"No pipeline can be found for {pipeline_name} in {pipelines_location}") from exc
    except Exception as exc:
        raise exceptions.ApiError(f"Failed to find pipeline: {pipeline_name} in {pipelines_location}") from exc


def run_query(query, db_credentials):
    """Simply run a query making sure the cursor and connection will be closed
    after each statement.

    Args:
        query: SQL query (can be a string or psycopg2.sql.Composable object)
        db_credentials: Database credentials dictionary
    """
    cur, con = None, None

    try:
        con = psycopg2.connect(
            host=db_credentials["host"],
            port=db_credentials["port"],
            database=db_credentials["database"],
            user=db_credentials["user"],
            password=db_credentials["password"],
        )
        cur = con.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(query)
        yield from cur.fetchall()
    finally:
        if cur:
            cur.close()
        if con:
            con.close()
