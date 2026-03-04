# Python Standard Library
from enum import Enum
from logging import Logger
from pathlib import Path

# Third Party Dependencies
import yaml

# Baku Dependencies
from api.logger import get_logger
from automation import automation_config
from automation.generators.permissions_management import MetabaseFlavor
from automation.generators.permissions_management.exceptions import (
    PermissionsPipelineNotFound,
    PermissionsPipelineReadError,
    PermissionsPipelineWriteError,
)
from automation.handlers.redshift import IdentityType

automation_logger = get_logger("permissions")


class RedshiftInstance(Enum):
    """
    Simple Enum to explicit the currently supported and existing redshift instances
    """

    PROVISIONED = "provisioned"


class PermissionManagementPipeline:

    def __init__(
        self,
        target_instance: MetabaseFlavor | RedshiftInstance = RedshiftInstance.PROVISIONED,
        logger: Logger = automation_logger,
        root_path: Path = Path(""),  # noqa: B008
    ) -> None:
        self.target_instance = target_instance
        self.logger = logger
        self.root_path = root_path
        self._permissions_pipeline_content: dict = None

    @property
    def pipeline_file_path(self) -> Path | ValueError:
        if isinstance(self.target_instance, MetabaseFlavor):
            permission_pipeline_path = automation_config[
                f"redshift_{self.target_instance.value.lower()}_users_permission_pipeline_path"
            ]
        elif isinstance(self.target_instance, RedshiftInstance):
            permission_pipeline_path = automation_config[
                f"redshift_{self.target_instance.value.lower()}_groups_permission_pipeline_path"
            ]
        else:
            raise ValueError(f"{self.target_instance.__class__.__name__} is not a supported target instance")
        return Path(self.root_path, permission_pipeline_path)

    @property
    def permissions_pipeline_content(self) -> dict:
        if not self._permissions_pipeline_content:
            self._permissions_pipeline_content = self.read()
        return self._permissions_pipeline_content

    @permissions_pipeline_content.setter
    def permissions_pipeline_content(self, value: dict) -> None:
        self._permissions_pipeline_content = value

    def read(self) -> dict:
        """
        Read the permission pipeline yaml file and returns the associated dict
        """
        if self.pipeline_file_path is None or not self.pipeline_file_path.exists():
            raise PermissionsPipelineNotFound(
                f"Permission pipeline yaml definition not found at {self.pipeline_file_path}"
            )

        try:
            self.logger.info(f"Reading {self.pipeline_file_path}")
            with open(self.pipeline_file_path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f)
        except Exception as e:
            self.logger.info(
                f"Error while reading the permission pipeline's yaml definition at {self.pipeline_file_path}",
                exc_info=e,
            )
            raise PermissionsPipelineReadError(
                f"Error while reading the permission pipeline's yaml definition at {self.pipeline_file_path}",
                e,
            ) from e

    def dump(self):
        """
        Dump permission pipeline definition effecively replacing the current pipeline yaml file.
        """

        try:
            self.logger.info(f"Writing pipeline yaml file at: {self.pipeline_file_path}")
            with open(self.pipeline_file_path, "w", encoding="utf-8") as yaml_file:
                yaml.dump(self.permissions_pipeline_content, yaml_file, sort_keys=False)

        except Exception as exc:
            raise PermissionsPipelineWriteError("Error during persisting pipeline's yaml definition") from exc

    def identity_is_defined(self, identity_name) -> bool:
        """
        Check whether the identity provided in input is defined in the pipeline.
        Args:
            identity_name (str): name of the identity whose existence you wish to check
        """
        existence_check = (
            identity_name
            in self.permissions_pipeline_content["jobs"]["manage-permissions"]["params"]["table_mapping"].keys()
        )

        self.logger.info(
            f"{identity_name} {'DOES' if existence_check else 'does NOT'} exist in {self.pipeline_file_path}"
        )

        return existence_check

    def add_identity(self, identity_name: str, identity_type: IdentityType) -> None:
        """
        Add the identity provided in input to the pipeline.
        Args:
            identity_name (str): name of the identity you wish to add
            identity_type (IdentityType): type of the identity you wish to add
        """
        self.permissions_pipeline_content["jobs"]["manage-permissions"]["params"]["table_mapping"][identity_name] = {
            "identity_type": identity_type.value.upper(),
            "tables": [],
        }
        self.logger.info(f"Added identity {identity_name} of type {identity_type.value} to {self.pipeline_file_path}")

    def identity_has_access_to_object(self, identity_name: str, object_name: str) -> bool:
        """
        Checks that identity_name has access to object_name.
        Its return is defined by our expectations, adjusted by should_already_have_access.

        Args:
            identity_name (str): name of the identity whose access you wish to check
            object_name (str): name of the object
            should_already_have_access (bool): boolean that defines what are the expectations
        """
        if not self.identity_is_defined(identity_name=identity_name):
            self.logger.info(f"{identity_name} is not defined in the permission pipeline")
            return False

        identity_has_access_to_object = (
            object_name
            in self.permissions_pipeline_content["jobs"]["manage-permissions"]["params"]["table_mapping"][
                identity_name
            ]["tables"]
        )

        self.logger.info(
            f"{identity_name} {'already has' if identity_has_access_to_object else 'does not have'} access to {object_name}"
        )

        return identity_has_access_to_object

    def add_permission_to_identity_for_object(self, identity_name: str, object_name: str):
        """
        Grant to the specified identity access to the provided object name

        Args:
            identity_name (str): name of the identity whose access you wish to expand
            object_name (str): name of the object whose access you want to grant to the given identity
        """
        current_permissions = list(
            set(
                self.permissions_pipeline_content["jobs"]["manage-permissions"]["params"]["table_mapping"][
                    identity_name
                ]["tables"]
            )
        )

        current_permissions.append(object_name)
        current_permissions.sort()

        self.logger.info(f"Appended {object_name} to the permissions for identity: {identity_name}")

        self.permissions_pipeline_content["jobs"]["manage-permissions"]["params"]["table_mapping"][identity_name][
            "tables"
        ] = current_permissions

    def revoke_identity_access_to_object(self, identity_name: str, object_name: str):
        """
        Revoke to the specified identity access to the provided object name

        Args:
            identity_name (str): name of the identity whose access you wish to revoke
            object_name (str): names of the object whose access you want to revoke to the given identity
        """
        self.permissions_pipeline_content["jobs"]["manage-permissions"]["params"]["table_mapping"][identity_name][
            "tables"
        ].remove(object_name)
        self.logger.info(f"Removed access to {object_name} for identity: {identity_name}")
