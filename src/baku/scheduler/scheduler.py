"""Schedule Manual execution of Baku pipelines."""

# Python Standard Library
import json
import multiprocessing
import os
import pathlib
import re
import shutil
import signal
import sys
import time

# Third Party Dependencies
import git
import jwt
import requests

# Baku Dependencies
from baku import exceptions
from baku.handlers.db import DBHandlerInterface
from baku.logger import BakuLoggerAdapter
from baku.pipeline import load_pipeline
from config import load_configurations

REPO_NAME = "baku"
REPO_URL = "https://{app_name}:{access_token}@github.com/n26/{repo_name}.git"


class Scheduler:
    def __init__(
        self,
        metadata_handler: DBHandlerInterface,
        env: str,
        region: str,
        elk_addr: str,
        logger: BakuLoggerAdapter,
    ):
        self.metadata_handler = metadata_handler
        self.env = env
        self.region = region
        self.elk_addr = elk_addr
        self.logger = logger
        # in order to pull for pipeline file updates, Baku git repo object must be initialized
        self.clone_folder = "/cloned"
        self.repo = None
        self.latest_git_commit = None
        self.token_expiration = None
        self.current_token = None

        # register handler
        signal.signal(signal.SIGTERM, self.graceful_exit_handler)

    def run(self):
        self.logger.debug("Started")

        for pipeline in self.fetch_pipelines():
            multiprocessing.Process(
                target=self._run_pipeline,
                kwargs={
                    "execution_id": pipeline[0],
                    "pipeline_config": pipeline[1],
                    "pipeline_parameters": pipeline[2],
                    "created_by": pipeline[3],
                },
            ).start()

            self.remove_from_queue(pipeline[0])
            self.logger.info(
                f"Acknowledged pipeline {pipeline[1]}",
                extra={"execution_id": pipeline[0], "created_by": pipeline[2]},
            )

        self.logger.debug("Finished")

    def fetch_pipelines(self):
        """Fetch pipelines from the execution queue.

        It will get all records, following the default chunk size for queries, and return an flattened generator.
        """
        stmt = """
            SELECT
                execution_id,
                pipeline_config,
                pipeline_parameters,
                created_by
            FROM baku_metadata.pipeline_execution_queue
            WHERE run_after < CURRENT_TIMESTAMP
            ORDER BY created;
        """
        chunks = self.metadata_handler.execute(re.sub(" +|\n", " ", stmt.strip()))
        for items in chunks:
            yield from items

    def remove_from_queue(self, execution_id):
        """Verbose."""
        stmt = f"""
            DELETE FROM baku_metadata.pipeline_execution_queue WHERE execution_id = '{execution_id}';
        """.strip()

        self.metadata_handler.execute(stmt)

    def _run_pipeline(self, execution_id, pipeline_config, pipeline_parameters, created_by):
        """Verbose."""
        if not os.path.isfile(pipeline_config):
            raise exceptions.UnknownPipelineError(f'"{pipeline_config}" does not exist.')

        # load environment's configurations
        config = load_configurations(environment=self.env, region=self.region)

        # load pipeline_parameters if present (e.g. '{"job-name":{"param_name":"value"}}')
        pipeline_parameters = (
            json.loads(pipeline_parameters) if pipeline_parameters is not None else pipeline_parameters
        )

        try:
            pipeline = load_pipeline(
                pipeline_path=pipeline_config,
                pipeline_parameters=pipeline_parameters,
                config=config,
                logger=self.logger,
            )

            self.logger.info(
                f"[{pipeline.name}] Starting pipeline with id {pipeline.id}, execution_id: {execution_id}, created by: {created_by}"
            )

            pipeline_result = pipeline.run()
        except exceptions.ParsingError as err:
            self.logger.critical(f"[{pipeline.name}] Error parsing config file: {err}", exc_info=err)
            raise err
        except exceptions.PipelineLockNotAvailableError as err:
            self.logger.error(f"{err} Unable to acquire lock for pipeline -- exiting", exc_info=err)
            sys.exit(1)
        except Exception as err:
            pipeline.set_pipeline_failed()
            self.logger.error(
                f"[{pipeline.name}] Exiting due to uncaught exception during execution of pipeline "
                f"{pipeline_config}",
                exc_info=err,
            )
            raise exceptions.BakuError(
                f"[{pipeline.name}] Uncaught exception during pipeline execution: {err}"
            ) from err
        else:
            if pipeline_result["state"].group in ("SUCCESS", "SKIPPED"):
                self.logger.debug(f"[{pipeline.name}] Pipeline result: {pipeline_result}")
                self.logger.info(
                    f"[{pipeline.name}] Pipeline finished successfully with state {pipeline_result['state']}"
                )
                sys.exit()
            else:
                self.logger.debug(f"[{pipeline.name}] Pipeline result: {pipeline_result}")
                self.logger.critical(
                    f"[{pipeline.name}] Pipeline failed! Pipeline id: {pipeline.id}",
                    exc_info=pipeline_result["exception"],
                )
                raise pipeline_result["exception"]

    def graceful_exit_handler(self, signum, frame):
        self.logger.info(f"Received Signal {signum}")
        self.logger.info("Exiting Scheduler ...")

        self.logger.info("Stopping child processes ...")
        children = multiprocessing.active_children()
        for child in children:
            self.logger.info(f"Stopping child PID: {child.pid}")
            child.terminate()

        self.logger.info("All subprocesses are stopped successfully")
        sys.exit(0)

    def update_pipelines(self):
        """
        Updates pipeline definitions to most recent version by pulling them from source git repository
        """
        clone_url = self.get_authenticated_github_url()
        self.repo.remotes.origin.set_url(clone_url)
        self.repo.remotes.origin.pull()
        current_commit = self.repo.head.commit

        self.logger.info(f"Current head commit: {current_commit} and latest commit: {self.latest_git_commit}")

        if self.latest_git_commit == current_commit:
            self.logger.info(f"No changes in git repository detected. Current head commit: {self.latest_git_commit}")
        else:
            self.logger.info(
                f"Repository changes detected. New head commit: {self.repo.head.commit} . Updating pipelines"
            )
            pipeline_paths = [
                str(p) for p in list(pathlib.Path(self.clone_folder).glob("**/pipelines")) if "tests" not in str(p)
            ]
            self.copy_and_overwrite(from_path=pipeline_paths[0], to_path="/app/pipelines")
            self.latest_git_commit = current_commit

    def copy_and_overwrite(self, from_path, to_path):
        """
        Recursively overwrites directory
        """
        if os.path.exists(to_path):
            shutil.rmtree(to_path)
        shutil.copytree(from_path, to_path)

    def clone_github_repo(self):
        """Clones Baku git repo"""
        clone_url = self.get_authenticated_github_url()
        self.repo = git.Repo.clone_from(clone_url, self.clone_folder, depth=1)
        self.latest_git_commit = self.repo.head.commit
        self.logger.info("Repository cloned")

    def get_authenticated_github_url(self):
        if self.current_token is None or self.token_expiration is None or self.token_expiration < time.time():
            self.logger.info("Fetching new gitHub credentials")
            credentials = self._get_github_credentials()
            self.current_token = credentials["access_token"]
            self.token_expiration = credentials["expiring_at"]
            self.app_name = credentials["app_name"]
        else:
            self.logger.info("Using cached gitHub credentials")

        clone_url = REPO_URL.format(app_name=self.app_name, access_token=self.current_token, repo_name=REPO_NAME)

        return clone_url

    def _get_github_credentials(self) -> dict:  # noqa: C901
        # GitHub App credentials
        GITHUB_APP_ID = os.getenv("GITHUB_APP_ID")
        GITHUB_APP_NAME = os.getenv("GITHUB_APP_NAME")
        PRIVATE_KEY = os.getenv("GITHUB_PRIVATE_KEY", "").replace("\\n", "\n")

        # GitHub API endpoints
        GITHUB_API = "https://api.github.com"
        INSTALLATIONS_ENDPOINT = f"{GITHUB_API}/app/installations"

        def generate_jwt(app_id: int, private_key: str) -> tuple:
            """
            Generate a JWT token to authenticate as the GitHub App.
            """
            now = int(time.time())
            exp = now + 600  # Expires in 10 minutes
            payload = {
                "iat": now,
                "exp": exp,
                "iss": app_id,
            }
            try:
                jwt_encoded = jwt.encode(payload, private_key, algorithm="RS256")
                return jwt_encoded, exp
            except jwt.PyJWTError as exc:
                self.logger.error("Failed to generate JWT.")
                raise exc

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
                raise exc

            # Assuming the app has one installation; handle multiple installations as needed.
            try:
                installation_id = installations[0]["id"]
                return installation_id
            except KeyError as exc:
                self.logger.error("Failed to get installation ID.")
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
                self.logger.error("Failed to get installation access token.")
                raise exc

        # Step 1: Generate JWT token
        jwt_token, exp = generate_jwt(GITHUB_APP_ID, PRIVATE_KEY)

        # Step 2: Fetch the installation ID
        installation_id = get_installation_id(jwt_token)

        # Step 3: Generate an installation access token
        access_token = get_installation_access_token(jwt_token, installation_id)

        return {
            "app_name": GITHUB_APP_NAME,
            "access_token": access_token,
            "expiring_at": exp,
        }
