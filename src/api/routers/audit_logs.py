# Python Standard Library
from typing import Annotated

# Third Party Dependencies
from fastapi import APIRouter, Depends, Form, HTTPException, status
from fastapi.responses import JSONResponse

# Baku Dependencies
from api.logger import get_logger
from api.models import AuditLogUserInput
from api.routers.utils.dependencies import get_requester_email
from automation.generators.audit_logs import AuditLogsDataSource, AuditLogsPipelineGenerator
from automation.generators.audit_logs.exceptions import (
    DataSourceNotAuditLogsCompliant,
    HelmChartNotConformingToStandard,
    InvalidRDSInstanceNameError,
    InvalidShardRangeError,
    MismatchedRDSShardsConfigError,
)
from automation.handlers.github import GithubRepo
from automation.handlers.redshift import Redshift
from automation.workflows import CreatePipelineWorkflow, PerformSchemaEvolutionWorkflow
from automation.workflows.audit_logs import CreateBasePipelineWorkflow, SetupServiceWorkflow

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


@router.post("/audit_logs", status_code=status.HTTP_201_CREATED)  # noqa: C901
async def audit_logs(  # noqa: C901
    audit_log_import: Annotated[AuditLogUserInput, Form()],
    requester_email: str = Depends(get_requester_email),
) -> str:
    """
    This endpoint will figure out the needed workflow for audit log compliant services and proceed with it.
    We can either:
        - If we don't have any pipelines in Baku, it will setup the service.
                This will create two PRs, one for Baku and a second one for Terraform
        - If we don't have yet a pipeline for the table that you give as an input, it will create a new pipeline for it
        - If we currently have a pipeline for the input table, then we will perform schema evolution (if applicable)
    """

    logger.info(
        "Requested new audit log workflow(s) for: "
        f"{audit_log_import.source_database}.{audit_log_import.source_schema}.{audit_log_import.source_table} "
        f"requested by '{requester_email}' and owned by '{audit_log_import.pipeline_owner_email}'"
    )

    try:
        baku_repo = GithubRepo("baku")
        baku_repo.clone()
    except Exception as ex:
        logger.info("Something went wrong while setting up and cloning Baku")
        logger.info(ex)
        return JSONResponse(status_code=500, content=DEFAULT_ERROR_MESSAGE)

    try:
        setup_service_workflow = SetupServiceWorkflow(
            related_jira_ticket=audit_log_import.related_jira_ticket,
            database_name=audit_log_import.source_database,
            baku_repo=baku_repo,
            requester_email=requester_email,
            pipeline_owner_email=audit_log_import.pipeline_owner_email,
        )
    except Exception as ex:
        logger.info("Something went wrong while setting up the SetupServiceWorkflow")
        logger.info(ex)
        return JSONResponse(status_code=500, content=DEFAULT_ERROR_MESSAGE)

    try:
        if setup_service_workflow.needs_to_run():
            payload = setup_service_workflow.run()
            return JSONResponse(status_code=201, content=payload)

    except HelmChartNotConformingToStandard as ex:
        error_msg = f"Helm chart configuration error: {str(ex)}"
        logger.error(error_msg)
        raise HTTPException(
            status_code=400,
            detail=error_msg,
        ) from ex

    except MismatchedRDSShardsConfigError as ex:
        error_msg = f"RDS shards configuration mismatch: {str(ex)}"
        logger.error(error_msg)
        raise HTTPException(
            status_code=400,
            detail=error_msg,
        ) from ex

    except InvalidRDSInstanceNameError as ex:
        error_msg = f"Invalid RDS instance name in Terraform configuration: {str(ex)}"
        logger.error(error_msg)
        raise HTTPException(
            status_code=400,
            detail=error_msg,
        ) from ex

    except InvalidShardRangeError as ex:
        error_msg = f"Invalid shard range in RDS instance name: {str(ex)}"
        logger.error(error_msg)
        raise HTTPException(
            status_code=400,
            detail=error_msg,
        ) from ex

    except Exception as ex:
        logger.error(
            "Error while running SetupServiceWorkflow for database '%s' (Jira ticket: '%s')",
            audit_log_import.source_database,
            audit_log_import.related_jira_ticket,
        )
        logger.exception(ex)
        return JSONResponse(status_code=500, content=DEFAULT_ERROR_MESSAGE)

    payload = ""

    try:
        base_pipeline_generator = AuditLogsPipelineGenerator(
            redshift=Redshift(),
            data_source=AuditLogsDataSource(
                database_name=audit_log_import.source_database,
                schema_name="auditing",
                table_name="audit_log_dml",
            ),
            root_path=baku_repo.repo_path,
            pipeline_owner_email=audit_log_import.pipeline_owner_email,
        )
    except DataSourceNotAuditLogsCompliant as ex:
        error_msg = f"Data source is not audit logs compliant: {str(ex)}"
        logger.error(error_msg)
        raise HTTPException(
            status_code=400,
            detail=error_msg,
        ) from ex
    except Exception as ex:
        logger.error(
            "Something went wrong while setting up the AuditLogsPipelineGenerator "
            "for database '%s', schema '%s', table '%s', pipeline_owner_email '%s'",
            audit_log_import.source_database,
            "auditing",
            "audit_log_dml",
            audit_log_import.pipeline_owner_email,
        )
        logger.error(ex)
        return JSONResponse(status_code=500, content=DEFAULT_ERROR_MESSAGE)

    try:
        create_base_pipeline_workflow = CreateBasePipelineWorkflow(
            pipeline_generator=base_pipeline_generator,
            baku_repo=baku_repo,
            related_jira_ticket=audit_log_import.related_jira_ticket,
            requester_email=requester_email,
        )
    except Exception as ex:
        logger.info("Something went wrong while setting up the CreateBasePipelineWorkflow")
        logger.info(ex)
        return JSONResponse(status_code=500, content=DEFAULT_ERROR_MESSAGE)

    try:
        if create_base_pipeline_workflow.needs_to_run():
            payload += create_base_pipeline_workflow.run()
    except Exception as ex:
        logger.info("Something went wrong while dealing with the CreateBasePipelineWorkflow")
        logger.info(ex)
        return JSONResponse(status_code=500, content=DEFAULT_ERROR_MESSAGE)

    try:
        pipeline_generator = AuditLogsPipelineGenerator(
            redshift=Redshift(),
            data_source=AuditLogsDataSource(
                database_name=audit_log_import.source_database,
                schema_name=audit_log_import.source_schema,
                table_name=audit_log_import.source_table,
            ),
            root_path=baku_repo.repo_path,
            pipeline_owner_email=audit_log_import.pipeline_owner_email,
        )
    except DataSourceNotAuditLogsCompliant as ex:
        error_msg = f"Data source is not audit logs compliant: {str(ex)}"
        logger.error(error_msg)
        raise HTTPException(
            status_code=400,
            detail=error_msg,
        ) from ex
    except Exception as ex:
        logger.error("Something went wrong while setting up the AuditLogsPipelineGenerator")
        logger.error(ex)
        return JSONResponse(status_code=500, content=DEFAULT_ERROR_MESSAGE)

    try:
        create_pipeline_workflow = CreatePipelineWorkflow(
            pipeline_generator=pipeline_generator,
            baku_repo=baku_repo,
            related_jira_ticket=audit_log_import.related_jira_ticket,
            requester_email=requester_email,
        )
    except Exception as ex:
        logger.info("Something went wrong while setting up the AuditLogsPipelineGenerator")
        logger.info(ex)
        return JSONResponse(status_code=500, content=DEFAULT_ERROR_MESSAGE)

    try:
        if create_pipeline_workflow.needs_to_run():
            payload += create_pipeline_workflow.run()
            return JSONResponse(status_code=201, content=payload)
    except Exception as ex:
        logger.info("Something went wrong while dealing with the CreatePipelineWorkflow")
        logger.info(ex)
        return JSONResponse(status_code=500, content=DEFAULT_ERROR_MESSAGE)

    try:
        perform_schema_evolution_workflow = PerformSchemaEvolutionWorkflow(
            related_jira_ticket=audit_log_import.related_jira_ticket,
            pipeline_generator=pipeline_generator,
            baku_repo=baku_repo,
            requester_email=requester_email,
        )
    except Exception as ex:
        logger.info("Something went wrong while setting up the AuditLogsPipelineGenerator")
        logger.info(ex)
        return JSONResponse(status_code=500, content=DEFAULT_ERROR_MESSAGE)

    try:
        if perform_schema_evolution_workflow.needs_to_run():
            payload = perform_schema_evolution_workflow.run()
            return JSONResponse(status_code=201, content=payload)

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
