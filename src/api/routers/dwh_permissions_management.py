# Python Standard Library
from typing import Annotated

# Third Party Dependencies
from fastapi import APIRouter, Depends, Form, HTTPException

# Baku Dependencies
from api.exceptions import GeneralInternalError
from api.logger import get_logger
from api.models import DwhGrantPermissionUserInput, DwhRevokePermissionUserInput
from api.routers.utils.dependencies import get_requester_email
from api.tasks.grant_or_revoke_permissions import ActionRequested, grant_or_revoke_permissions
from automation.generators.permissions_management import RedshiftInstance
from automation.generators.permissions_management.exceptions import (
    IdentityNotDefinedInPermissionsPipeline,
    PermissionsPipelineNotFound,
)
from automation.handlers.redshift import IdentityType
from automation.handlers.redshift.exceptions import IdentityNotDefinedInRedshift
from automation.workflows.exceptions import NonDefinedIdentityHasAlreadyPermissions

logger = get_logger("api")

tag_description = {
    "name": "Data Access Management Automation",
}

router = APIRouter(tags=[tag_description["name"]])


@router.post("/grant_table_access_to_group")
async def grant_table_access_to_group(
    grant_permission_user_input: Annotated[DwhGrantPermissionUserInput, Form()],
    requester_email: str = Depends(get_requester_email),
):
    """
    This method allows add the start the process of considering whether we can grant permissions
        to a given list of object to a given group.
    """

    logger.info(
        "Request access to %s to group %s",
        ", ".join(grant_permission_user_input.requested_objects),
        grant_permission_user_input.identity_name,
    )
    try:
        return grant_or_revoke_permissions(
            related_jira_ticket=grant_permission_user_input.related_jira_ticket,
            requested_objects=grant_permission_user_input.requested_objects,
            identity_name=grant_permission_user_input.identity_name,
            target_instance=RedshiftInstance.PROVISIONED,
            action_requested=ActionRequested.GRANT,
            identity_type=IdentityType.GROUP,
            bypass_checks=grant_permission_user_input.bypass_checks,
            requester_email=requester_email,
            logger=logger,
        )
    except PermissionsPipelineNotFound as ex:
        raise HTTPException(
            status_code=404,
            detail=f"Permissions pipeline file not found for target instance: {grant_permission_user_input.metabase_flavor}",
        ) from ex
    except IdentityNotDefinedInRedshift as ex:
        logger.warning("Identity not defined in Redshift: %s", ex)
        raise HTTPException(
            status_code=400,
            detail=f"Identity '{grant_permission_user_input.identity_name}' is not defined in Redshift. Please create the identity first before requesting permissions.",
        ) from ex
    except NonDefinedIdentityHasAlreadyPermissions as ex:
        logger.warning("Identity has permissions but not defined in pipeline: %s", ex)
        raise HTTPException(
            status_code=400,
            detail=f"Identity '{grant_permission_user_input.identity_name}' is not managed by the permission pipeline but already has permissions in Redshift. Adding identity to the pipeline may cause existing permissions revocation. Please reach out to #data-dwh-public for assistance with migrating this identity to the pipeline.",
        ) from ex
    except IdentityNotDefinedInPermissionsPipeline as ex:
        logger.warning("Identity not defined in permissions pipeline: %s", ex)
        raise HTTPException(
            status_code=400,
            detail=f"Identity '{grant_permission_user_input.identity_name}' is not defined in the permissions pipeline. Please ensure the identity exists before requesting permissions.",
        ) from ex
    except GeneralInternalError as ex:
        logger.error("Internal error while granting permissions: %s", ex)
        raise HTTPException(
            status_code=500,
            detail="An internal error occurred while processing your permission request. \nDon't worry, it's not you, it's us. Reach out to us at #data-dwh-public",
        ) from ex
    except Exception as ex:
        logger.error("Unexpected error while granting permissions: %s", ex)
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred while processing your permission request. \nDon't worry, it's not you, it's us. Reach out to us at #data-dwh-public",
        ) from ex


@router.post("/revoke_table_access_to_group")
async def revoke_table_access_to_group(
    revoke_permission_user_input: Annotated[DwhRevokePermissionUserInput, Form()],
    requester_email: str = Depends(get_requester_email),
):
    """
    This method allows add the start the process of considering whether we can revoke permissions
        to a given list of object to a given group.
    """

    logger.info(
        "Request revoke to %s to group %s",
        ", ".join(revoke_permission_user_input.requested_objects),
        revoke_permission_user_input.identity_name,
    )
    try:
        return grant_or_revoke_permissions(
            related_jira_ticket=revoke_permission_user_input.related_jira_ticket,
            requested_objects=revoke_permission_user_input.requested_objects,
            identity_name=revoke_permission_user_input.identity_name,
            target_instance=RedshiftInstance.PROVISIONED,
            action_requested=ActionRequested.REVOKE,
            identity_type=IdentityType.GROUP,
            bypass_checks=False,
            requester_email=requester_email,
            logger=logger,
        )
    except PermissionsPipelineNotFound as ex:
        raise HTTPException(
            status_code=404,
            detail=f"Permissions pipeline file not found for target instance: {revoke_permission_user_input.metabase_flavor}",
        ) from ex
    except ValueError as ex:
        logger.warning("Invalid input parameters: %s", ex)
        raise HTTPException(
            status_code=400,
            detail=f"Invalid request: {str(ex)}",
        ) from ex
    except IdentityNotDefinedInPermissionsPipeline as ex:
        logger.warning("Identity not defined in permissions pipeline: %s", ex)
        raise HTTPException(
            status_code=400,
            detail=f"Identity '{revoke_permission_user_input.identity_name}' is not defined in the permissions pipeline. Please ensure the identity exists before revoking permissions.",
        ) from ex
    except GeneralInternalError as ex:
        logger.error("Internal error while revoking permissions: %s", ex)
        raise HTTPException(
            status_code=500,
            detail="An internal error occurred while processing your permission revocation request. \nDon't worry, it's not you, it's us. Reach out to us at #data-dwh-public",
        ) from ex
    except Exception as ex:
        logger.error("Unexpected error while revoking permissions: %s", ex)
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred while processing your permission revocation request. \nDon't worry, it's not you, it's us. Reach out to us at #data-dwh-public",
        ) from ex
