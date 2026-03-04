# Python Standard Library
from logging import Logger

# Baku Dependencies
from api.logger import get_logger
from automation.generators.permissions_management import PermissionManagementPipeline, RequestedObject
from automation.generators.permissions_management.utils import log_what_method_returns
from automation.models import CheckResult

automation_logger = get_logger("permissions")


class Checker:

    def __init__(
        self,
        requested_objects: list[str],
        identity_name: str,
        permission_pipeline_generator: PermissionManagementPipeline,
        logger: Logger = automation_logger,
    ) -> None:

        self.logger = logger

        self.identity_name = identity_name
        self.requested_objects = list(set(requested_objects))  # Avoid duplicates

        self.permission_pipeline_generator = permission_pipeline_generator

        self.results: dict[str, list[CheckResult]] = {}

    #  ------------------ Checks that have to be run for every object
    @property
    def at_least_one_requested_object_passed_all_the_checks(self) -> bool:
        """
        Returns True if at least one requested object passes all the checks,
            False otherwise
        """
        return any(
            all(results.passed for results in self.results[requested_object])
            for requested_object in self.requested_objects
        )

    def has_passed_every_check(self, requested_object: str) -> bool:
        """
        Check whether the requested_object has passed all the checks
        """
        if requested_object not in self.results:
            return False
        return all(results.passed for results in self.results[requested_object])

    @log_what_method_returns
    def requested_object_exists(self, requested_object: RequestedObject) -> CheckResult:
        """
        Runs a check to see if the requested_object exists or not in Rredshift.

        Returns:
            CheckResult: {
                passed: True/False
                name: Requested object exists
                description: additional context of why the check passed or not
            }
        """
        check_result = CheckResult(name="Requested object exists", passed=False)

        check_result.passed = requested_object.exists()
        check_result.description = (
            f"{requested_object.object_schema}.{requested_object.object_name} "
            f"{'does' if check_result.passed else 'does not'} exist"
        )

        return check_result

    @log_what_method_returns
    def requested_object_in_eligible_schema(self, requested_object: RequestedObject) -> CheckResult:
        """
        We do not have to take care of permissions pipeline managment for objects in public schema.
        Checks passes if the requested_object is NOT in a publcly available schema

        Returns:
            CheckResult: {
                passed: True/False
                name: Requested object is NOT in redundant schema
                description: additional context of why the check passed or not
            }
        """
        self.logger.info(
            f"Checking if {requested_object.object_schema}.{requested_object.object_name} is NOT in public schema"
        )

        is_schema_redundant = (
            requested_object.object_schema
            in [
                "admin",
                "baku_metadata",
                "dbt",
                "etl",
                "geneva",
                "information_schema",
                "maintenance",
                "marketing_cloud_exports",
                "metabase",
                "migration",
                "none",
                "ods",
                "pg_catalog",
                "public",
                "salesforce_exports",
                "siem",
                "spark_data",
                "statsig_ingestion_staging",
            ]
            or requested_object.object_schema.startswith("dev")
            or requested_object.object_schema.endswith("depr")
        )
        check_result = CheckResult(name="Requested object is NOT in redundant schema", passed=not is_schema_redundant)
        if is_schema_redundant:
            check_result.description = (
                f"We should not grant permissions to objects in {requested_object.object_schema} schema"
            )
        return check_result

    @log_what_method_returns
    def requested_object_is_not_legacy(self, requested_object: RequestedObject) -> CheckResult:
        """
        Check that the requested_object is not a legacy object.
        We define legacy objects to be the objects that still follow baku1 naming conventions,
            i.e. ast_operations vs astatium_operation (legacy vs current naming convention)

        Returns:
            CheckResult: {
                passed: True/False
                name: Requested object is not legacy
                description: additional context of why the check passed or not
            }
        """
        self.logger.info("Checking if the requested object is NOT a legacy object")

        check_result = CheckResult(name="Requested object is NOT legacy", passed=False)

        if requested_object.is_not_legacy:
            check_result.passed = True
            return check_result

        check_result.description = (
            "Cannot grant permission to legacy object! "
            f"The non legacy object is `{requested_object.non_legacy_object_name}`"
        )

        return check_result

    @log_what_method_returns
    def requested_object_is_equivalent_to_public_view(self, requested_object: RequestedObject) -> CheckResult:
        """
        Check that the requested object exposes columns that are not available in the public view (if it exists)

        Returns:
            CheckResult: {
                passed: True/False
                name: Requested object has some columns not exposed in public view
                description: additional context of why the check passed or not
            }
        """
        self.logger.info(
            f"Checking if {requested_object.object_schema}.{requested_object.object_name} "
            "has some columns NOT exposed in public view"
        )

        check_result = CheckResult(name="Requested object has some columns not exposed in public view", passed=False)

        if not requested_object.has_a_public_view():
            check_result.passed = True
            check_result.description = (
                f"`public.{requested_object.object_name}` does not exist. Nothing to compare with"
            )
            return check_result

        self.logger.info(f"public.{requested_object.object_name} DOES exist. Proceed to check its column set")

        if not requested_object.non_metadata_columns_not_exposed_in_public:
            check_result.description = (
                f"public.{requested_object.object_name} contains "
                f"the same columns as {requested_object.object_schema}.{requested_object.object_name}"
            )
            return check_result

        check_result.passed = True
        check_result.description = (
            f"`public.{requested_object.object_name}` "
            f"does not expose the following column(s): `{"`, `".join(requested_object.non_metadata_columns_not_exposed_in_public)}`"
        )
        return check_result

    @log_what_method_returns
    def requested_object_needs_ae_approval(self, requested_object: RequestedObject) -> CheckResult:
        """
        Determines if the requested object requires AE approval for permission grants or not.

        This method checks the schema of the requested object. If the schema is
        either 'dbt_staging' or 'dbt_intermediate', it indicates that the object
        is not eligible for permission grants without explicit approval from the
        AE team.

        Args:
            requested_object (RequestedObject): The object for which permission
                                                    approval is being requested.

        Returns:
            CheckResult: An object indicating whether the requested object
                            requires AE approval and a description of the result.
        """
        if requested_object.object_schema in ["dbt_staging", "dbt_intermediate"]:
            return CheckResult(
                name="Requested object does not need AE approval",
                passed=False,
                description="Objects in `dbt_staging` or `dbt_intermediate` schema are not eligible for permission grants without explicit approval from AE team!",
            )
        return CheckResult(name="Requested object does not need AE approval", passed=True)

    def run_grant_permissions_checks(self) -> dict[str, list[CheckResult]]:
        """
        Before we either grant or not permission to a given idenity for specific object(s), we do need to run some checks,
        Here they are.

        Returns:
            dict[str, list[CheckResult]]: {requested_object_a : [CheckResult(passed: bool, name: str, description str | None)],
                                            requested_object_b : [CheckResult(passed: True, name: str, description str | None)]}
        """

        for requested_object in self.requested_objects:

            self.logger.info(
                f"Checking if we can grant permission to group {self.identity_name} for {requested_object}"
            )

            self.results[requested_object] = []

            user_requested_object = RequestedObject(requested_object)

            if self.permission_pipeline_generator.identity_has_access_to_object(
                self.identity_name, user_requested_object.requested_object
            ):
                self.results[requested_object] = [
                    CheckResult(
                        name="Identity already has access to object",
                        description=f"{self.identity_name} already has access to {requested_object}",
                        passed=False,
                    )
                ]
                continue

            check_result = self.requested_object_in_eligible_schema(user_requested_object)
            self.results[requested_object].append(check_result)

            check_result = self.requested_object_exists(user_requested_object)
            self.results[requested_object].append(check_result)

            check_result = self.requested_object_is_not_legacy(user_requested_object)
            self.results[requested_object].append(check_result)

            # If a user requests access to a legacy object, we can behave as if they gave us the correct
            # object name (as we know how to compute it), this way we save one round trip to the API Endpoint
            if not check_result.passed and user_requested_object.non_legacy_object_name not in self.requested_objects:
                self.requested_objects.append(user_requested_object.non_legacy_object_name)

            check_result = self.requested_object_is_equivalent_to_public_view(user_requested_object)
            self.results[requested_object].append(check_result)

            check_result = self.requested_object_needs_ae_approval(user_requested_object)
            self.results[requested_object].append(check_result)

        return self.results

    def run_revoke_permissions_checks(self) -> dict[str, list[CheckResult]]:
        """
        Before we either revoke or not permission to a given idenity for specific object(s), we do need to run some checks,
        Here they are.

        Returns:
            dict[str, list[CheckResult]]: {requested_object_a : [CheckResult(passed: bool, name: str, description str | None)],
                                            requested_object_b : [CheckResult(passed: True, name: str, description str | None)]}
        """

        for requested_object in self.requested_objects:

            self.logger.info(
                f"Checking if we can grant permission to group {self.identity_name} for {requested_object}"
            )

            self.results[requested_object] = []

            user_requested_object = RequestedObject(requested_object)

            if self.permission_pipeline_generator.identity_has_access_to_object(
                self.identity_name, user_requested_object.requested_object
            ):
                self.results[requested_object] = [
                    CheckResult(
                        name="Identity has access to object",
                        passed=True,
                    )
                ]
            else:
                self.results[requested_object] = [
                    CheckResult(
                        name="Identity has access to object",
                        description=f"{self.identity_name} DOES NOT have access to {requested_object}",
                        passed=False,
                    )
                ]

        return self.results
