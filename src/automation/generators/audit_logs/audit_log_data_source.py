# Python Standard Library
import itertools
import os
from collections.abc import Generator
from contextlib import contextmanager
from functools import cached_property, lru_cache
from logging import Logger
from typing import override

# Third Party Dependencies
import psycopg2.extras
from psycopg2 import sql

# Baku Dependencies
from api.logger import get_logger
from automation.generators import AbstractDataSource
from automation.generators.exceptions import (
    DataSourceConnectionError,
    DataSourceCredentialsError,
    DataSourceMissingColumnDataTypeException,
    DataSourceMissingTable,
    DataSourceTableWithNoColumns,
)

automation_logger = get_logger("api")


class AuditLogsDataSource(AbstractDataSource):
    """
    Class that manages every interaction with the Audit Log data source
    """

    SOURCE_TYPE = "audit_log"

    def __init__(
        self,
        database_name: str,
        schema_name: str,
        table_name: str,
        logger: Logger = automation_logger,
    ):
        super().__init__(logger)

        self.database_name = database_name
        self.schema_name = schema_name
        self.table_name = table_name
        self.environment = "live"
        self.region = "fra"
        self.domain = "tech26.de"

    @property
    def source_object_name(self) -> str:
        return f"{self.database_name}.{self.schema_name}.{self.table_name}"

    @cached_property
    def _get_db_credentials(self) -> dict[str, str]:
        credentials = {
            "host": f"{self.database_name}-{self.environment}-{self.region}-rds.{self.domain}",
            "database": self.database_name,
            "user": os.getenv(f"{self.database_name.upper()}_DB_USER", ""),
            "password": os.getenv(f"{self.database_name.upper()}_DB_PASSWORD", ""),
            "port": os.getenv(f"{self.database_name.upper()}_DB_PORT", "5432"),
        }

        if not all(credentials.values()):
            raise DataSourceCredentialsError(f"There are some credentials missing for {self.database_name}")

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

    @lru_cache(maxsize=100)  # noqa: B019
    def source_exists(self) -> bool:
        """
        Checks if the given object exists in the source database
        """

        query = sql.SQL("SELECT TRUE FROM pg_tables WHERE schemaname={schema} AND tablename={table};").format(
            schema=sql.Literal(self.schema_name), table=sql.Literal(self.table_name)
        )

        with self.db_connection() as (_, cur):
            self.logger.debug(f"Running query to check if {self.schema_name}.{self.table_name} exists")
            cur.execute(query)
            exists = cur.fetchone() is not None

        self.logger.info(
            f"The table {self.source_object_name} does {'' if exists is not False else 'not '}exist in the source database!"
        )

        return exists

    @override
    def cast_column_data_type_to_redshift(self, column_data: dict[str, str | int]) -> str:
        column_type: str = column_data.get("column_type", "")
        match column_type:
            case "character varying":
                char_max_len = (
                    f"({column_data['character_maximum_length']})"
                    if column_data["character_maximum_length"] is not None
                    else ""
                )
                redshift_datatype = "VARCHAR" + char_max_len
            case "text" | "character":
                redshift_datatype = "VARCHAR(256)"
            case "array":
                redshift_datatype = "VARCHAR(MAX)"
            case "json" | "jsonb":
                redshift_datatype = "SUPER"
            case "uuid":
                redshift_datatype = "VARCHAR(36)"  # UUIDs are 36 characters long
            case "timestamp with time zone":
                redshift_datatype = "TIMESTAMPTZ"
            case "numeric":
                precision = column_data.get("numeric_precision") or 16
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

    @lru_cache(maxsize=100)  # noqa: B019
    def get_columns(self) -> list[dict[str, str | int]]:
        """
        Get the data related to the columns in the specified source table, if it exists

        Returns:
            list[dict[str, str | int]]: [{
                                    "column_name": column_name,
                                    "column_type": colum_type,
                                    "column_default": default_value,
                                    "column_indent": column_indent,
                                    }]
        Raises:
            DataSourceMissingTable: If table does not exist
            DataSourceTableWithNoColumns: If table has no columns
        """
        if not self.source_exists():
            raise DataSourceMissingTable(f"The object {self.source_object_name} does not exist ")

        query = sql.SQL(
            """
            SELECT
                column_name,
                CASE
                    WHEN data_type = 'boolean'                                                           THEN column_default
                    WHEN data_type = 'date' AND column_default != 'CURRENT_DATE'                         THEN column_default
                    WHEN data_type = 'bit'                                                               THEN column_default
                    WHEN data_type = 'text' AND column_default NOT LIKE '%()%'                           THEN regexp_replace(column_default, '(.*)\::text', '\\1::TEXT' ) -- avoid non deterministic functions # noqa: F401, B950, W605
                    WHEN data_type IN ('decimal', 'numeric', 'real')                                     THEN column_default
                    WHEN data_type ILIKE 'timestamp%' AND column_default NOT LIKE '%()%'
                        AND column_default NOT IN ('CURRENT_TIMESTAMP',  'CURRENT_TIME', 'LOCALTIMESTAMP')  THEN column_default -- avoid non deterministic functions # noqa: F401, B950
                    WHEN data_type ILIKE '%char%' AND column_default NOT LIKE '%()%'                     THEN column_default
                    WHEN data_type ILIKE '%int%' AND column_default NOT ILIKE 'nextval%'                 THEN column_default -- avoid bigserial # noqa: F401, B950
                    ELSE NULL
                END AS column_default,
                LOWER(data_type) AS column_type,
                character_maximum_length,
                numeric_precision,
                numeric_scale
            FROM information_schema.columns
            WHERE table_schema = {schema} AND table_name = {table}
                ORDER BY ordinal_position;
        """
        ).format(schema=sql.Literal(self.schema_name), table=sql.Literal(self.table_name))

        with self.db_connection() as (_, cur):
            self.logger.debug(f"Running query to get columns for {self.schema_name}.{self.table_name}")
            cur.execute(query)
            columns_data = cur.fetchall()
            self.logger.info(f"Columns extracted for {self.source_object_name}")

        if not columns_data:
            raise DataSourceTableWithNoColumns(
                f"Fetched zero columns for the object {self.schema_name}.{self.table_name}"
            )

        return self.column_data_formatter(columns_data)

    @lru_cache(maxsize=100)  # noqa: B019
    def get_primary_key_columns(self) -> list[str]:
        """
        Get the primary keys in the specified source table, if the table exists

        Returns:
            list: [list, of, primary, keys, in, the, source, table]
        Raises:
            DataSourceMissingTable: If table does not exist
        """
        if not self.source_exists():
            raise DataSourceMissingTable(f"The object {self.source_object_name} does not exist ")

        with self.db_connection() as (_, cur):

            table_fqn = f"{self.schema_name}.{self.table_name}"
            query = sql.SQL(
                """
                SELECT a.attname AS column_name
                FROM pg_index i
                JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey)
                WHERE i.indrelid = {table_fqn} :: REGCLASS
                    AND i.indisprimary;
            """
            ).format(table_fqn=sql.Literal(table_fqn))

            self.logger.debug(f"Running query to get primary keys for {table_fqn}")
            cur.execute(query)
            primary_keys = cur.fetchall()
            self.logger.info(f"Extracted primary keys for {self.source_object_name}!")

        # In the case of multiple primary keys, it returns a list of lists,
        #   where every pk is a string in a list with a single element
        # We need to unpack this list into just one list
        self.logger.info(list(itertools.chain(*primary_keys)))
        return list(itertools.chain(*primary_keys))
