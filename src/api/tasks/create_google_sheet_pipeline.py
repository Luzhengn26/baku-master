"""Generate google sheet extract pipeline."""

# Python Standard Library
import tempfile
from pathlib import Path
from typing import Any

# Third Party Dependencies
from jinja2 import Template

# Baku Dependencies
from api import exceptions, tasks
from api.logger import get_logger
from api.tasks import create_github_pull_request as github_task
from automation import n26_google_sheets

logger = get_logger("api")


def create_google_sheet_pipeline(
    jira_ticket: str, sheet_url: str, tab_name: str, requester_email: str, owner_email: str = "", region: str = "fra"
) -> dict[str, Any]:
    """
    Run the script to create a new google sheet extract pipeline and open a Pull Request on Github
    with the files generate by the automation.

    Args
    ----
        jira_ticket (str): It will be used in commit messages and in the branch name to open the Pull Request.
            Must follow N26 conventions, see: https://github.com/n26/git-hooks
        sheet_url (str): The sheet url of the google sheet
        tab_name (str): The tab name of the google sheet.
        owner_email (str): owner of the pipeline
        region (str): aes region

    Returns
    -------
        _ (dict): PR contents

    """
    # Clone repository to temp folder
    with tempfile.TemporaryDirectory(prefix=f"{jira_ticket}_") as repo_dir:
        logger.info("Temp folder created")
        github_creds = tasks.get_github_credentials()
        repo, new_branch = tasks.clone_github_repo(
            "baku", github_creds, repo_dir, jira_ticket=jira_ticket, identifier=tab_name
        )
        logger.info(f"Branch created: {new_branch.name}")

        try:
            creds = tasks.get_google_sheet_credentials()
        except exceptions.ApiError as e:
            logger.error(e, exc_info=True)
            raise exceptions.ApiError("Can't fetch credentials for google sheets") from e

        try:
            pipeline = n26_google_sheets.generate_pipeline(
                sheet_url, tab_name, region, owner_email, creds=creds, root_path=repo_dir
            )
        except Exception as err:
            raise exceptions.ApiError("Failed to create pipeline") from err

        logger.debug(pipeline)
        logger.info("Pipeline created")

        # Commit changes
        repo.git.add(all=True)
        repo.index.commit(f"[{jira_ticket}] New google sheet extract pipeline for {tab_name}")
        origin = repo.remote(name="origin")
        origin.push(refspec=new_branch.name)
        logger.info("Changes pushed to Baku repository")

        # Open Pull Request
        with open(Path(__file__).parent.joinpath("templates", "google_sheets_pr_description_template.md.jinja2")) as f:
            template = Template(f.read(), keep_trailing_newline=True)
            pr_description = template.render(
                pipeline_name=pipeline["pipeline_name"],
                branch_name=new_branch.name,
                requester_email=requester_email,
                owner=owner_email,
            )

        pr = github_task.create_github_pull_request(
            repo="baku",
            title=f"[{jira_ticket}] New google sheet extract pipeline for {tab_name}",
            description=pr_description,
            head_branch=new_branch.name,
            base_branch="master",
        )
        logger.info(f"PR opened #{pr.get('number')} {pr.get('html_url')}")

        return {k: v for k, v in pr.items() if k not in ("user", "head", "base")}
