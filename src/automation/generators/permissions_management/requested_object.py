# Python Standard Library
from functools import cached_property
from logging import Logger

# Third Party Dependencies
import psycopg2
from psycopg2 import sql
from psycopg2.extras import RealDictCursor

# Baku Dependencies
import api.tasks.utils as api_utils
from api.logger import get_logger

automation_logger = get_logger("permissions")


class RequestedObject:

    STANDARD_METADATA_COLUMNS = [
        "audit_event_id",
        "audit_tbl_schema",
        "audit_rev_timestamp",
        "audit_operation",
        "audit_tbl_name",
        "batch_id",
        "etl_updated",
    ]

    def __init__(
        self,
        requested_object: str,
        logger: Logger = automation_logger,
    ) -> None:
        self.logger = logger
        self.requested_object = requested_object
        self.object_schema, self.object_name = self.requested_object.split(".")

    def exists(self, object_schema: str | None = None, object_name: str | None = None) -> bool:
        """
        Runs a check to see if the input object exists or not.
        """

        object_schema = object_schema if object_schema else self.object_schema
        object_name = object_name if object_name else self.object_name

        self.logger.info(f"Checking if {object_schema}.{object_name} exists")

        query = """
            SELECT EXISTS (
                SELECT 1
                FROM information_schema.tables
                WHERE table_schema = %s
                AND table_name = %s
            ) AS exists;
            """

        self.logger.debug(query)

        with psycopg2.connect(**api_utils.get_redshift_credentials()) as conn:
            conn.autocommit = True
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, (object_schema, object_name))
                return cur.fetchone().get("exists") is True

    def get_column_set(self, object_schema: str | None = None, object_name: str | None = None) -> list:
        """
        Method that fetches the column set of specified object.
        """
        object_schema = object_schema if object_schema else self.object_schema
        object_name = object_name if object_name else self.object_name

        self.logger.info(f"Getting the column set for object {object_schema}.{object_name}")

        query = """
            SELECT
                column_name
            FROM SVV_COLUMNS
            WHERE table_schema = %s
                AND table_name = %s;
                """

        self.logger.debug(query)

        with psycopg2.connect(**api_utils.get_redshift_credentials()) as conn:
            conn.autocommit = True
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, (object_schema, object_name))
                return [row["column_name"] for row in cur.fetchall()]

    @cached_property
    def non_metadata_columns_not_exposed_in_public(self) -> list[str]:
        """
        A way to get the non metadata columns that are present in the requested object but not in
            its public view (assuming it exists)
        """
        public_object_columns_set = self.get_column_set(object_schema="public", object_name=self.object_name)
        requested_object_columns_set = self.get_column_set(
            object_schema=self.object_schema, object_name=self.object_name
        )

        return [
            requested_object_column
            for requested_object_column in requested_object_columns_set
            if requested_object_column not in public_object_columns_set
            and requested_object_column not in self.STANDARD_METADATA_COLUMNS
        ]

    def has_a_public_view(self) -> bool:
        """
        An exquisitely simple method to check whether the associated public object exists
        """
        return self.exists(object_schema="public", object_name=self.object_name)

    @cached_property
    def legacy_naming_mapping(self) -> list[dict[str, str]]:
        """
        Cached property that stores the static mapping of the baku1 prefixes to baku2 naming conventions
        """

        query = sql.SQL(
            """
            SELECT
                baku1_prefix,
                baku2_prefix
            FROM admin.xref_baku1_x_baku2_prefix;
            """
        )

        with psycopg2.connect(**api_utils.get_redshift_credentials()) as conn:
            conn.autocommit = True
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query)
                return cur.fetchall()

    @cached_property
    def is_not_legacy(self) -> bool:
        """
        Check that the requested object is not a legacy object.
        Returns True if the object is not legacy,
            False otherwise.

        We define legacy objects to be the objects that still follow baku1 naming conventions,
            that are in the DWH team's usual schemas (ods, etl_reporting, public)
            i.e. ast_operations vs astatium_operation (legacy vs current naming convention)
        """
        object_name_prefix = self.object_name.split("_")[0]

        return not (
            any([row for row in self.legacy_naming_mapping if row.get("baku1_prefix") == object_name_prefix])
            and self.object_schema in ["ods", "etl_reporting", "public"]
        )

    @cached_property
    def non_legacy_object_name(self) -> str:
        """
        Get the non-legacy name of the object by replacing the Baku1 prefix with the Baku2 one

        For example, ast_operation becomes astatium_operation
        """
        if self.is_not_legacy:
            return self.requested_object

        object_name_prefix = self.object_name.split("_")[0]

        baku2_prefix = [
            row.get("baku2_prefix")
            for row in self.legacy_naming_mapping
            if row.get("baku1_prefix") == object_name_prefix
        ][0]
        suffix = "_".join(self.object_name.split("_")[1:])
        return f"{self.object_schema}.{baku2_prefix}_{suffix}"
