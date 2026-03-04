# Python Standard Library
from typing import Annotated

# Third Party Dependencies
from fastapi import APIRouter, Depends, Form, HTTPException, status

# Baku Dependencies
from api import tasks
from api.logger import get_logger
from api.models import CsvExtractUserInput, GoogleSheetsUserInput
from api.routers.utils import validations
from api.routers.utils.dependencies import get_requester_email

logger = get_logger("api")

tag_description = {
    "name": "Automations",
    "description": "Allow you to create or update pipelines by your owns",
    "externalDocs": {
        "description": "Baku Self-Service Guides",
        "url": "https://number26-jira.atlassian.net/wiki/spaces/DATA/pages/2592965259/Baku+Self-Service+Guides",
    },
}

router = APIRouter(tags=[tag_description["name"]])


@router.post("/google_sheets", status_code=status.HTTP_201_CREATED)
async def google_sheets(
    google_sheets_input: Annotated[GoogleSheetsUserInput, Form()],
    requester_email: str = Depends(get_requester_email),
) -> str:
    """
    This method allows you to generate a Pull Request with a Baku pipeline that extracts data from Google Sheets.
    """

    logger.info(
        f"New google sheet pipeline for sheet: '{google_sheets_input.sheet_url}' and tab: '{google_sheets_input.tab_name}', "
        f"requested by '{requester_email}' and owned by '{google_sheets_input.pipeline_owner_email}'"
    )

    # validate sheet permissions and tab_name
    sheet_creds = tasks.get_google_sheet_credentials()
    if not all(sheet_creds.values()):
        raise HTTPException(
            status_code=status.HTTP_424_FAILED_DEPENDENCY, detail="Can't find credentials for google sheet."
        )

    try:
        # validate google docs url
        validations.validate_sheet_permissions(sheet_creds, google_sheets_input.sheet_url)
        validations.validate_tab_name(sheet_creds, google_sheets_input.sheet_url, google_sheets_input.tab_name)
    except ValueError as exc:
        logger.error(str(exc), exc_info=True)
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"{exc}") from exc
    try:
        pr_data = tasks.create_google_sheet_pipeline(
            jira_ticket=google_sheets_input.related_jira_ticket,
            sheet_url=google_sheets_input.sheet_url,
            tab_name=google_sheets_input.tab_name,
            requester_email=requester_email,
            owner_email=google_sheets_input.pipeline_owner_email,
        )
        return f"Please follow the link to review the Pull Request and deploy the pipeline: {pr_data['html_url']}"
    except Exception as exc:
        error = (
            f"Failed to generate pipeline for {google_sheets_input.sheet_url} {google_sheets_input.tab_name}'. {exc}"
        )
        logger.error(error, exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"{error}") from exc


@router.post("/csv_extract", status_code=status.HTTP_201_CREATED)
async def csv_extract(
    csv_extract_input: Annotated[CsvExtractUserInput, Form()],
    requester_email: str = Depends(get_requester_email),
) -> str:
    """
    This method allows you to generate a Pull Request with a Baku pipeline that extracts CSV file from S3 bucket.
    """

    logger.info(
        f"New csv pipeline for s3 source file: '{csv_extract_input.s3_file_url}' "
        f"and target table: '{csv_extract_input.table_name}', "
        f"requested by '{requester_email}' and owned by '{csv_extract_input.pipeline_owner_email}'"
    )

    try:
        pr_data = tasks.create_csv_extract_pipeline(
            jira_ticket=csv_extract_input.related_jira_ticket,
            s3_file_url=csv_extract_input.s3_file_url,
            table_name=csv_extract_input.table_name,
            delimiter=csv_extract_input.delimiter,
            requester_email=requester_email,
            owner_email=csv_extract_input.pipeline_owner_email,
        )
        return f"Please follow the link to review the Pull Request and deploy the pipeline: {pr_data['html_url']}"
    except Exception as exc:
        error = f"Failed to generate csv extract pipeline for {csv_extract_input.table_name}'. {exc}"
        logger.error(error, exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"{error}") from exc
