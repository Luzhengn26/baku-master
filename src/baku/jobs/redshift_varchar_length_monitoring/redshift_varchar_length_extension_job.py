"""Heal varchar mismatches automatically."""

# Python Standard Library
from collections.abc import Iterable
from contextlib import closing
from itertools import chain

# Third Party Dependencies
import pytz
from psycopg2.extras import RealDictCursor, RealDictRow

from .varchar_length_optimisation_job_interface import VarcharLengthOptimisationJobInterface

VARCHAR_EXCEED_ERROR_CODE = 1204
MAX_VARCHAR_LENGTH = 65535
MAX_INCREASE_THRESHOLD = 10000


class RedshiftVarcharLengthExtensionJob(VarcharLengthOptimisationJobInterface):
    """
    Checks errors in sys table: stl_load_errors and heal pipelines which is
    causing failure at data-[copy/import] because of varchar column being
    shorter than at AWS Redshift, neccessary to accommodate new values.

    Example job configuration:
    --------------------------
    extend-varchar-lengths:
      job_type: RedshiftVarcharLengthExtensionJob
      depends_on: []
      database:
        service_name: redshift_dwh
      params:
        schemas:
          - public
          - private
          - etl_reporting
          - ods
    """

    type = "redshift-extend-varchar-length-job"
    schema = {
        "$id": type,
        "properties": {
            "job_type": {"const": "RedshiftVarcharLengthExtensionJob"},
            "depends_on": {"type": "array", "items": {"type": "string"}},
            "database": {
                "type": "object",
                "description": "Redshift database configuration",
                "properties": {
                    "service_name": {
                        "type": "string",
                        "description": "Service name referencing Redshift cluster in secrets configuration",
                    },
                    "labels": {
                        "type": "object",
                        "default": {},
                        "description": "Additional labels to apply to database connections",
                    },
                },
                "required": ["service_name"],
            },
            "params": {
                "type": "object",
                "description": "Parameters for varchar length extension monitoring",
                "properties": {
                    "schemas": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of schema names to monitor for varchar length mismatches",
                    },
                },
                "required": ["schemas"],
            },
        },
        "required": ["job_type", "database"],
    }

    def _parse_input(self):
        self.service = self.params["database"]["service_name"]
        self.db_labels = self.params["database"].get("labels", {})
        self.schemas = self.params["params"]["schemas"]

    def _run(self):  # noqa: C901
        # Step 1: Check for errors
        # ------------------------
        # Check stl_load_errors table for pipelines failing due to varchar
        # column mismatch
        # to check:
        # - userid
        # - tbl
        # - type
        # - col_length
        # - error_code
        with closing(self.redshift_handler):
            self.redshift_handler.connect()
            self.logger.info("Getting current set of errors.")
            errors_to_check = self._get_current_errors()

            # iterate through errors
            for error in errors_to_check:
                # Step 2: Check if these are addressed already
                # --------------------------------------------
                # Check baku_catalog.redshift_varchar_lengths_catalog for addressed issues
                # to check:
                # - schema_name
                # - table_name
                # - column_name
                correction_needed = False
                correction_time = self.catalog_handler.get_column_last_corrected_time(
                    error["table_schema"], error["table_name"], error["column_name"]
                )
                if correction_time is not None:
                    error_time = error["error_time"]
                    if correction_time.tzinfo is None:
                        correction_time = pytz.UTC.localize(correction_time)
                    if error_time.tzinfo is None:
                        error_time = pytz.UTC.localize(error["error_time"])
                    if correction_time < error_time:
                        correction_needed = True
                else:
                    correction_needed = True

                if correction_needed:
                    # Step 3: If not addressed alter varchar length
                    # ---------------------------------------------
                    # Increase the size of the column length, and once modified write it to
                    # baku_catalog.redshift_varchar_lengths_catalog
                    # Corner Case: --------------------------------
                    # Corner case: Redshift stl_load_errors contains max 1024 chars even if the actual
                    # length might already be greater, in that case check current column length for
                    # calculating next corrected column length
                    error["raw_value_length"] = int(error["raw_value_length"])
                    if (current_column_length := int(error["column_length"])) >= error["raw_value_length"]:
                        new_max_length = self.get_closest_pow2(current_column_length, MAX_INCREASE_THRESHOLD)
                    else:
                        new_max_length = self.get_closest_pow2(error["raw_value_length"])

                    # Applying changes to dependant tables e.g. merge pattern tables
                    tables_to_process = [error["table_name"]]
                    if error["table_name"].endswith(self.mp_landing_suffix):
                        for suffix in (self.mp_current_suffix, self.mp_history_suffix):
                            # add table that potentially participates in merge pattern
                            mp_table_name = self._get_base_table_name(error["table_name"]) + suffix
                            if self.redshift_handler.table_exist(schema=error["table_schema"], table=mp_table_name):
                                curr_col_len = self._get_column_length(
                                    schema=error["table_schema"], table=mp_table_name, column=error["column_name"]
                                )
                                # avoid cases when column doesn't exist or varchar length is already equal to desired
                                if curr_col_len is not None and curr_col_len != new_max_length:
                                    # Put history/current tables at beginning of the queue so
                                    # the landing table is processed last
                                    tables_to_process.insert(0, mp_table_name)

                    for table in tables_to_process:
                        self._alter_column_length(
                            schema=error["table_schema"],
                            table=table,
                            column=error["column_name"],
                            new_max_length=new_max_length,
                            ddl_max_length=error["column_length"],
                            actual_max_length=(
                                error["raw_value_length"]
                                if error["raw_value_length"] > current_column_length
                                else current_column_length
                            ),
                        )
                else:
                    self.logger.info(
                        f"No correction needed for {error['table_schema']}.{error['table_name']} "
                        f"on this round of execution."
                    )

    def _get_current_errors(self) -> Iterable[RealDictRow]:
        """Return consists of errors found in a bounded timeframe."""
        errors_to_check_query = f"""
        SELECT DISTINCT
            trim(both from tbl.schema)                     AS table_schema,
            trim(both from tbl.table)                      AS table_name,
            trim(both from errors.colname)                 AS column_name,
            trim(both from errors.type)                    AS column_type,
            errors.col_length                              AS column_length,
            length(trim(both from errors.raw_field_value)) AS raw_value_length,
            errors.starttime                               AS error_time
        FROM stl_load_errors AS errors
        INNER JOIN (
                SELECT
                    c.oid AS table_id,
                    n.nspname AS schema,
                    c.relname AS table
                FROM
                    pg_catalog.pg_class c
                JOIN
                    pg_catalog.pg_namespace n ON n.oid = c.relnamespace
                WHERE
                        c.relkind = 'r' -- 'r' for regular table (excludes views, sequences, etc.)
                ) AS tbl
            ON errors.tbl = tbl.table_id
        WHERE err_code = {VARCHAR_EXCEED_ERROR_CODE}
            AND errors.starttime >= current_timestamp - interval '1 hour'
            AND CAST(errors.col_length AS INT) < {MAX_VARCHAR_LENGTH}
        limit 50;
        """
        return chain.from_iterable(
            self.redshift_handler.execute(errors_to_check_query, cursor_factory=RealDictCursor, statement_timeout=None)
        )
