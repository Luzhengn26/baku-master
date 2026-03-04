"""Generate csv extract pipeline."""

# Python Standard Library
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

# Third Party Dependencies
from jinja2 import Template

# Baku Dependencies
from api import exceptions, tasks
from api.logger import get_logger
from api.tasks import create_github_pull_request as github_task
from automation import n26_csv_extracts

logger = get_logger("api")


def create_csv_extract_pipeline(
    jira_ticket: str,
    s3_file_url: str,
    table_name: str,
    delimiter: str,
    requester_email: str,
    owner_email: str | None = "",
    region: str | None = "fra",
) -> dict[str, Any]:
    """
    Run the script to create a new pipeline to extract a csv from S3.

    open a Pull Request on Github with the files generate by the automation.
    Returns a dictionary with attributes of the Pull Request.

    Params:
        jira_ticket: It will be used in commit messages and in the branch name to
                    open the Pull Request. Must follow N26 conventions
                    see: https://github.com/n26/git-hooks
        s3_file_url: The url from which the file will be read.
        table_name : The name of the table the user want to build from the csv file.
        delimiter  : The delimiter of the structured file.
    """
    with tempfile.TemporaryDirectory(prefix=f"{jira_ticket}_") as repo_dir:
        logger.info("Temp folder created")
        identifier = table_name
        github_creds = tasks.get_github_credentials()
        repo, new_branch = tasks.clone_github_repo(
            "baku", github_creds, repo_dir, jira_ticket=jira_ticket, identifier=identifier
        )
        logger.info(f"Branch created: {new_branch.name}")

        # Run automation
        try:
            pipeline = n26_csv_extracts.generate_pipeline(
                table_name=table_name,
                s3_file_url=s3_file_url,
                delimiter=delimiter,
                region=region,
                owner=owner_email,
                root_path=repo_dir,
            )
        except Exception as err:
            raise exceptions.ApiError(f"Failed to create pipeline: {err}") from err

        logger.debug(pipeline)
        logger.info("Pipeline created")

        # Commit changes
        repo.git.add(all=True)
        repo.index.commit(f"[{jira_ticket}] New csv extract pipeline for table {table_name}")
        origin = repo.remote(name="origin")
        origin.push(refspec=new_branch.name)
        logger.info("Changes pushed to Baku repository")

        # Open Pull Request
        with open(Path(__file__).parent.joinpath("templates", "csv_extract_pr_description_template.md.jinja2")) as f:
            template = Template(f.read(), keep_trailing_newline=True)
            pr_description = template.render(
                pipeline_name=pipeline["pipeline_name"],
                branch_name=new_branch.name,
                time_from=datetime.now() - timedelta(minutes=15),
                time_to=datetime.now(),
                requester_email=requester_email,
                owner=owner_email,
            )

        pr = github_task.create_github_pull_request(
            repo="baku",
            title=f"[{jira_ticket}] New csv extract pipeline for table {table_name}",
            description=pr_description,
            head_branch=new_branch.name,
            base_branch="master",
        )
        logger.info(f"PR opened #{pr.get('number')} {pr.get('html_url')}")

        return {k: v for k, v in pr.items() if k not in ("user", "head", "base")}
