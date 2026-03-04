# Python Standard Library
from typing import Annotated

# Third Party Dependencies
from fastapi import APIRouter, Depends, Form, status
from fastapi.responses import JSONResponse

# Baku Dependencies
from api.logger import get_logger
from api.models.salesforce_user_input import SalesforceUserInput
from api.routers.utils.dependencies import get_requester_email
from automation.generators.salesforce import SalesforceDataSource, SalesforcePipelineGenerator
from automation.handlers.github import GithubRepo
from automation.workflows import CreatePipelineWorkflow, PerformSchemaEvolutionWorkflow

DEFAULT_ERROR_MESSAGE = "Something odd has happened. Feel free to ask for support in our GChat channel #data-dwh-public"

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


@router.post("/salesforce", status_code=status.HTTP_201_CREATED)  # noqa: C901
async def salesforce(  # noqa: C901
    salesforce: Annotated[SalesforceUserInput, Form()],
    requester_email: str = Depends(get_requester_email),
) -> str:
    """
    This endpoint will figure out the needed workflow for Salesforce table and proceed with it.
    We can either:
        - If we don't have yet a pipeline for the table that you give as an input, it will create a new pipeline for it
        - If we currently have a pipeline for the input table, then we will perform schema evolution (if applicable)
    """

    logger.info(
        "Requested new Salesforce workflow(s) for: "
        f"{salesforce.source_table} "
        f"requested by '{requester_email}' and owned by '{salesforce.pipeline_owner_email}'"
    )

    try:
        baku_repo = GithubRepo("baku")
        baku_repo.clone()
    except Exception as ex:
        logger.error("Something went wrong while setting up and cloning Baku")
        logger.error(ex)
        return JSONResponse(status_code=500, content=DEFAULT_ERROR_MESSAGE)

    try:
        pipeline_generator = SalesforcePipelineGenerator(
            data_source=SalesforceDataSource(
                table_name=salesforce.source_table,
            ),
            root_path=baku_repo.repo_path,
            pipeline_owner_email=salesforce.pipeline_owner_email,
        )
    except Exception as ex:
        logger.info("Something went wrong while setting up the SalesforcePipelineGenerator")
        logger.info(ex)
        return JSONResponse(status_code=500, content=DEFAULT_ERROR_MESSAGE)

    try:
        create_pipeline_workflow = CreatePipelineWorkflow(
            pipeline_generator=pipeline_generator,
            baku_repo=baku_repo,
            related_jira_ticket=salesforce.related_jira_ticket,
            requester_email=requester_email,
        )
    except Exception as ex:
        logger.info("Something went wrong while setting up the CreatePipelineWorkflow")
        logger.info(ex)
        return JSONResponse(status_code=500, content=DEFAULT_ERROR_MESSAGE)

    # Check if we need to run the CreatePipelineWorkflow, i.e. if we don't have a pipeline for the table
    # If we do need to create a new pipeline, we will run the workflow and finish the request
    try:
        if create_pipeline_workflow.needs_to_run():
            response = create_pipeline_workflow.run()
            return JSONResponse(status_code=201, content=response)
    except Exception as ex:
        logger.info("Something went wrong while dealing with the CreatePipelineWorkflow")
        logger.info(ex)
        return JSONResponse(status_code=500, content=DEFAULT_ERROR_MESSAGE)

    # If we are here, it means that we have a pipeline for the table and we will check whether
    # there are new columns to add to the pipeline
    try:
        perform_schema_evolution_workflow = PerformSchemaEvolutionWorkflow(
            related_jira_ticket=salesforce.related_jira_ticket,
            pipeline_generator=pipeline_generator,
            baku_repo=baku_repo,
            requester_email=requester_email,
        )
    except Exception as ex:
        logger.info("Something went wrong while setting up the PerformSchemaEvolutionWorkflow")
        logger.info(ex)
        return JSONResponse(status_code=500, content=DEFAULT_ERROR_MESSAGE)

    try:
        if perform_schema_evolution_workflow.needs_to_run():
            response = perform_schema_evolution_workflow.run()
            return JSONResponse(status_code=201, content=response)

    except Exception as ex:
        logger.info("Something went wrong while dealing with the PerformSchemaEvolutionWorkflow")
        logger.info(ex)
        return JSONResponse(status_code=500, content=DEFAULT_ERROR_MESSAGE)

    return JSONResponse(
        status_code=202,
        content="""No workflow is eligible for the requested object. If you have dropped columns in he source database,
        please keep in mind that Baku understands when we drop columns and fills them with NULL,
        allowing us to not drop columns that may have downstream dependencies.""",
    )
