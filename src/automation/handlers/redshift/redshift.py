# Python Standard Library
import os
from collections.abc import Generator
from contextlib import contextmanager
from enum import Enum
from functools import cached_property
from logging import Logger

# Third Party Dependencies
import psycopg2.extras

# Baku Dependencies
from api.logger import get_logger
from automation.generators.exceptions import (
    DataSourceConnectionError,
    DataSourceCredentialsError,
    DataSourceMissingColumnDataTypeException,
    DataSourceTableWithNoColumns,
)

automation_logger = get_logger("api")


class IdentityType(Enum):
    USER = "user"
    GROUP = "group"


class Redshift:
    """
    Class that manages every interaction with Redshift
    """

    def __init__(
        self,
        logger: Logger = automation_logger,
    ):
        self.logger = logger

    @cached_property
    def _get_db_credentials(self) -> dict[str, str]:
        credentials = {
            "host": os.getenv("REDSHIFT_DWH_HOST", ""),
            "database": os.getenv("REDSHIFT_DWH_DB_NAME", ""),
            "user": os.getenv("REDSHIFT_DWH_USER", ""),
            "password": os.getenv("REDSHIFT_DWH_PASSWORD", ""),
            "port": os.getenv("REDSHIFT_DWH_PORT", "5439"),
        }

        if not all(credentials.values()):
            raise DataSourceCredentialsError("There are some credentials missing for Redshift!")

        return credentials

    @contextmanager
    def db_connection(self) -> Generator:
        credentials = self._get_db_credentials

        try:
            conn = psycopg2.connect(
                host=credentials["host"],
                port=credentials["port"],
                database=credentials["database"],
                user=credentials["user"],
                password=credentials["password"],
            )
            cur = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
        except psycopg2.Error as err:
            raise DataSourceConnectionError(f"Can't connect to database {credentials['database']}: {err}") from err
        else:
            try:
                yield conn, cur
            finally:
                if cur:
                    cur.close()
                if conn:
                    conn.close()

    def get_columns_datatype(self, table_schema: str, table_name: str) -> list[dict[str, str | int]]:
        """
        Get the data related to the columns in the specified source table, if it exists

        Returns:
            list[dict[str, str | int]]: [{
                                    "column_name": column_name,
                                    "column_type": colum_type,
                                    "column_default": default_value,
                                    }]
        Raises:
            DataSourceTableWithNoColumns: If table has no columns
        """

        sql_query = """
            SELECT
                column_name,
                CASE
                    WHEN data_type = 'boolean'                                                           THEN column_default
                    WHEN data_type = 'date' AND column_default != 'CURRENT_DATE'                         THEN column_default
                    WHEN data_type = 'bit'                                                               THEN column_default
                    WHEN data_type = 'text' AND column_default NOT LIKE '%%()%%'                           THEN regexp_replace(column_default, '(.*)\::text', '\\1::TEXT' ) -- avoid non deterministic functions # noqa: F401, B950, W605
                    WHEN data_type IN ('decimal', 'numeric', 'real')                                     THEN column_default
                    WHEN data_type ILIKE 'timestamp%%' AND column_default NOT LIKE '%%()%%'
                        AND column_default NOT IN ('CURRENT_TIMESTAMP',  'CURRENT_TIME', 'LOCALTIMESTAMP')  THEN column_default -- avoid non deterministic functions # noqa: F401, B950
                    WHEN data_type ILIKE '%%char%%' AND column_default NOT LIKE '%%()%%'                     THEN column_default
                    WHEN data_type ILIKE '%%int%%' AND column_default NOT ILIKE 'nextval%%'                 THEN column_default -- avoid bigserial # noqa: F401, B950
                    ELSE NULL
                END AS column_default,
                LOWER(data_type) AS column_type,
                character_maximum_length,
                numeric_precision,
                numeric_scale
            FROM information_schema.columns
            WHERE table_schema = %s AND table_name = %s
                ORDER BY ordinal_position;
        """
        with self.db_connection() as (_, cur):
            self.logger.debug(f"Running query for table {table_schema}.{table_name}")
            cur.execute(sql_query, (table_schema, table_name))
            columns_data = cur.fetchall()
            self.logger.info(f"Columns extracted for {table_name}")

        if not columns_data:
            raise DataSourceTableWithNoColumns(f"Fetched zero columns for the object {table_schema}.{table_name}")

        return [
            {
                "column_name": column["column_name"],
                "column_type": self.cast_column_data_type_to_redshift(column),
                "column_default": column["column_default"],
            }
            for column in columns_data
        ]

    def cast_column_data_type_to_redshift(self, column_data: dict[str, str | int]) -> str:
        """
        Translates the convoluted raw schema information into a DDL-friendly datatype
        """
        column_type: str = column_data.get("column_type", "")
        match column_type:
            case "character varying":
                char_max_len = column_data.get("character_maximum_length") or "256"
                redshift_datatype = f"VARCHAR({char_max_len})"
            case "text" | "character":
                redshift_datatype = "VARCHAR(256)"
            case "array":
                redshift_datatype = "VARCHAR(MAX)"
            case "json" | "jsonb" | "super":
                redshift_datatype = "SUPER"
            case "uuid":
                redshift_datatype = "VARCHAR(36)"  # UUIDs are 36 characters long
            case "timestamp with time zone":
                redshift_datatype = "TIMESTAMPTZ"
            case "numeric":
                precision = column_data.get("numeric_precision") or 18
                scale = column_data.get("numeric_scale") or 4
                redshift_datatype = f"NUMERIC({precision}, {scale})"
            case "user-defined":
                redshift_datatype = "VARCHAR(1024)"
            case "interval":
                redshift_datatype = "VARCHAR(256)"
            case _:
                if column_type:
                    # Attempt direct mapping for unhandled types
                    # Works for types like INTEGER, BOOLEAN, DATE, BIGINT, SMALLINT, etc.
                    redshift_datatype = column_type.upper()
                else:
                    # If column_type is empty or None, raise an exception
                    raise DataSourceMissingColumnDataTypeException(
                        f"Empty column type encountered for '{column_data.get('column_name', 'UnknownColumn')}'."
                    )

        return redshift_datatype

    def _group_exists(self, group_name: str) -> bool:
        """
        Check if a Redshift group exists,
            returns True if the group exists, False otherwise

        Args:
            group_name: The name of the group to check

        Returns:
            bool: True if the group exists, False otherwise
        """

        sql_query = """
            SELECT 1
            FROM pg_group
            WHERE groname = %s
            LIMIT 1;
        """
        with self.db_connection() as (_, cur):
            self.logger.debug(f"Checking if group '{group_name}' exists")
            cur.execute(sql_query, (group_name,))
            result = cur.fetchone()
            self.logger.info(f"Group existence check for '{group_name}': {result is not None}")

        return result is not None

    def _user_exists(self, user_name: str) -> bool:
        """
        Check if a Redshift user exists,
            returns True if the user exists, False otherwise

        Args:
            user_name: The name of the user to check

        Returns:
            bool: True if the user exists, False otherwise
        """

        sql_query = """
            SELECT 1
            FROM pg_user
            WHERE usename = %s
            LIMIT 1;
        """
        with self.db_connection() as (_, cur):
            self.logger.debug(f"Checking if user '{user_name}' exists")
            cur.execute(sql_query, (user_name,))
            result = cur.fetchone()
            self.logger.info(f"User existence check for '{user_name}': {result is not None}")

        return result is not None

    def identity_exists(self, identity_name: str, identity_type: IdentityType) -> bool:
        """
        Check if a Redshift identity (user or group) exists,
            returns True if the identity exists, False otherwise
        Args:
            identity_name: The name of the identity to check
        """
        match identity_type:
            case IdentityType.GROUP:
                return self._group_exists(identity_name)
            case IdentityType.USER:
                return self._user_exists(identity_name)
            case _:
                self.logger.error(f"Unsupported identity type: {identity_type}")
                raise ValueError(f"Unsupported identity type: {identity_type}")

    def get_non_trivial_user_permissions(self, user_name: str) -> int:
        """
        Get the count of objects to which the user has non-trivial permissions.

        Non-trivial permissions are SELECT permissions on tables/views in schemas that are not
        excluded (public, dbt, geneva, dbt_test_empty, salesforce_exports, dev_*, *_depr)
        and objects that are not dbt backup tables.

        Args:
            user_name: The name of the user

        Returns:
            int: Count of objects with non-trivial permissions granted to the user
        """

        sql_query = """
        SELECT count(*) as no_permissions
        FROM admin.v_get_obj_priv_by_user
        WHERE usename = %s
        AND sel='true'
        AND schemaname NOT IN ('public', 'dbt', 'geneva')
        AND schemaname NOT IN ('dbt_test_empty', 'salesforce_exports')
        AND schemaname NOT LIKE 'dev_%%'
        AND schemaname NOT LIKE '%%_depr'
        AND objectname NOT ILIKE '%%\\_\\_dbt\\_backup';
        """
        with self.db_connection() as (_, cur):
            self.logger.debug(f"Fetching permission count for user '{user_name}'")
            cur.execute(sql_query, (user_name,))
            result = cur.fetchone()
            permission_count = result["no_permissions"] if result else 0
            self.logger.info(f"User '{user_name}' has permissions on {permission_count} objects")

        return permission_count

    def get_non_trivial_group_permissions(self, group_name: str) -> int:
        """
        Get the count of objects to which the group has non-trivial permissions.

        Non-trivial permissions are SELECT permissions on tables/views in schemas that are not
        excluded (public, dbt, geneva, dbt_test_empty, salesforce_exports, dev_*, *_depr)
        and objects that are not dbt backup tables.

        Args:
            group_name: The name of the group

        Returns:
            int: Count of objects with non-trivial permissions granted to the group
        """

        sql_query = """
        SELECT count(*) as no_permissions
        FROM admin.v_get_tbl_priv_by_group
        WHERE groupname = %s
        AND sel='true'
        AND schemaname NOT IN ('public', 'dbt', 'geneva')
        AND schemaname NOT IN ('dbt_test_empty', 'salesforce_exports')
        AND schemaname NOT LIKE 'dev_%%'
        AND schemaname NOT LIKE '%%_depr'
        AND object NOT ILIKE '%%\\_\\_dbt\\_backup';
        """
        with self.db_connection() as (_, cur):
            self.logger.debug(f"Fetching permission count for group '{group_name}'")
            cur.execute(sql_query, (group_name,))
            result = cur.fetchone()
            permission_count = result["no_permissions"] if result else 0
            self.logger.info(f"Group '{group_name}' has permissions on {permission_count} objects")

        return permission_count

    def identity_has_non_trivial_permissions(self, identity_name: str, identity_type: IdentityType) -> bool:
        """
        Check if the given identity has non-trivial permissions in Redshift.

        Non-trivial permissions are SELECT permissions on tables/views in non-excluded schemas,
             and defined outside of the management pipeline.
        This method checks if the identity has permissions on at least one object.

        Args:
            identity_name (str): The name of the identity (user or group).
            identity_type (IdentityType): The type of the identity (USER or GROUP).
        Returns:
            bool: True if the identity has permissions on at least one object, False otherwise.
        """
        match identity_type:
            case IdentityType.USER:
                permission_count = self.get_non_trivial_user_permissions(identity_name)
                has_non_trivial = permission_count > 0
                self.logger.info(
                    f"User '{identity_name}' has non-trivial permissions: {has_non_trivial} "
                    f"(permissions on {permission_count} objects)"
                )
                return has_non_trivial
            case IdentityType.GROUP:
                permission_count = self.get_non_trivial_group_permissions(identity_name)
                has_non_trivial = permission_count > 0
                self.logger.info(
                    f"Group '{identity_name}' has non-trivial permissions: {has_non_trivial} "
                    f"(permissions on {permission_count} objects)"
                )
                return has_non_trivial
            case _:
                self.logger.error(f"Unsupported identity type: {identity_type}")
                return False
