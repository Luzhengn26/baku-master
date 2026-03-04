# Python Standard Library
from enum import Enum

# Third Party Dependencies
from fastapi import Response

# Baku Dependencies
from api.exceptions import GeneralInternalError
from api.logger import get_logger
from automation.generators.permissions_management import MetabaseFlavor, PermissionManagementPipeline, RedshiftInstance
from automation.generators.permissions_management.exceptions import (
    PermissionsPipelineNotFound,
    PermissionsPipelineReadError,
    PermissionsPipelineWriteError,
    PermissionsPipelinUnexpectedStructure,
)
from automation.handlers.github import GithubRepo
from automation.handlers.github.exceptions import GithubCredentialsException, GithubPullRequestException
from automation.handlers.redshift import IdentityType, Redshift
from automation.handlers.redshift.exceptions import IdentityNotDefinedInRedshift
from automation.workflows.exceptions import NonDefinedIdentityHasAlreadyPermissions
from automation.workflows.permission_management import (
    GrantPermissionToIdentityWorkflow,
    RevokePermissionToIdentityWorkflow,
)

logger = get_logger("api")


class ActionRequested(Enum):
    GRANT = "grant"
    REVOKE = "revoke"


def grant_or_revoke_permissions(
    related_jira_ticket: str,
    requested_objects: list[str],
    identity_name: str,
    target_instance: RedshiftInstance | MetabaseFlavor,
    action_requested: ActionRequested,
    identity_type: IdentityType,
    requester_email: str,
    logger=logger,
    bypass_checks: bool = False,
):
    """
    This method allows add the start the process of considering whether we can grant permissions
        to a given list of object to a given group.
    """

    try:
        baku_repo = GithubRepo("baku")
        baku_repo.clone()
    except GithubCredentialsException as ex:
        logger.error("Failed to authenticate with GitHub: %s", ex)
        raise GeneralInternalError from ex
    except ConnectionError as ex:
        logger.error("Failed to establish connection to GitHub while cloning Baku repository")
        logger.error(ex)
        raise GeneralInternalError from ex
    except FileNotFoundError as ex:
        logger.error("Baku repository not found or access denied")
        logger.error(ex)
        raise GeneralInternalError from ex
    except Exception as ex:
        logger.error("Something went wrong while setting up and cloning Baku")
        logger.error(ex)
        raise GeneralInternalError from ex

    try:
        permission_management_pipeline = PermissionManagementPipeline(
            target_instance=target_instance, root_path=baku_repo.repo_path, logger=logger
        )
    except PermissionsPipelineNotFound as ex:
        logger.error("Permissions pipeline file not found for target instance: %s", ex)
        raise PermissionsPipelineNotFound from ex
    except PermissionsPipelineReadError as ex:
        logger.error("Failed to read permissions pipeline file: %s", ex)
        raise GeneralInternalError from ex
    except PermissionsPipelinUnexpectedStructure as ex:
        logger.error("Permissions pipeline file has unexpected structure: %s", ex)
        raise GeneralInternalError from ex
    except FileNotFoundError as ex:
        logger.error("Required configuration files not found for PermissionManagementPipeline")
        logger.error(ex)
        raise GeneralInternalError from ex
    except ValueError as ex:
        logger.error("Invalid configuration or parameters for PermissionManagementPipeline")
        logger.error(ex)
        raise GeneralInternalError from ex
    except Exception as ex:
        logger.error("Something went wrong while setting up PermissionManagementPipeline")
        logger.error(ex)
        raise GeneralInternalError from ex

    try:
        redshift = Redshift()
    except Exception as ex:
        logger.error("Something went wrong while setting up Redshift handler")
        logger.error(ex)
        raise GeneralInternalError from ex

    try:
        match action_requested:
            case ActionRequested.GRANT:
                permission_workflow = GrantPermissionToIdentityWorkflow(
                    related_jira_ticket=related_jira_ticket,
                    identity_name=identity_name,
                    requested_objects=requested_objects,
                    permission_pipeline_generator=permission_management_pipeline,
                    redshift=redshift,
                    identity_type=identity_type,
                    baku_repo=baku_repo,
                    bypass_checks=bypass_checks,
                    requester_email=requester_email,
                    logger=logger,
                )
            case ActionRequested.REVOKE:
                permission_workflow = RevokePermissionToIdentityWorkflow(
                    related_jira_ticket=related_jira_ticket,
                    identity_name=identity_name,
                    requested_objects=requested_objects,
                    permission_pipeline_generator=permission_management_pipeline,
                    baku_repo=baku_repo,
                    requester_email=requester_email,
                    logger=logger,
                )
            case _:
                raise ValueError(f"Desired action {action_requested} is not supported yet!")

    except Exception as ex:
        logger.error("Something went wrong while setting up %s", permission_workflow.__class__.__name__)
        logger.error(ex)
        raise GeneralInternalError from ex

    try:
        if permission_workflow.needs_to_run():
            return Response(content=permission_workflow.run(), status_code=201)

        return Response(
            content=(
                "No object defined requires the specificed workflow."
                f"See checks results below\n{permission_workflow.checker.results}"
            ),
            status_code=200,
        )
    except IdentityNotDefinedInRedshift:
        logger.warning("Identity '%s' is not defined in Redshift", identity_name)
        raise
    except NonDefinedIdentityHasAlreadyPermissions:
        logger.warning(
            "Identity '%s' is not defined in the permission pipeline but has non-trivial permissions in Redshift",
            identity_name,
        )
        raise
    except GithubPullRequestException as ex:
        logger.error("Failed to create pull request in GitHub: %s", ex)
        raise GeneralInternalError from ex
    except PermissionsPipelineWriteError as ex:
        logger.error("Failed to write permissions pipeline changes: %s", ex)
        raise GeneralInternalError from ex
    except Exception as ex:
        logger.error("Something went wrong while dealing with the %s", permission_workflow.__class__.__name__)
        logger.error(ex)
        raise GeneralInternalError from ex
