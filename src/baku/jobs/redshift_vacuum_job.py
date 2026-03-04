# Python Standard Library
import time
from functools import cached_property
from itertools import chain
from typing import NamedTuple

# Baku Dependencies
from baku import exceptions
from baku.handlers.db import RedshiftHandler
from baku.jobs import JobInterface


class RedshiftVacuumJob(JobInterface):
    type = "redshift-vacuum-job"

    schema = {
        "$id": "redshift-vacuum-job",
        "type": "object",
        "properties": {
            "job_type": {
                "const": "RedshiftVacuumJob",
                "description": "Job type identifier, must be 'RedshiftVacuumJob'",
            },
            "on_failure": {
                "type": "string",
                "enum": ["fail", "continue", "warning"],
                "description": "Action when job fails: 'fail' stops pipeline, 'continue' proceeds without error, 'warning' continues with warning state",
            },
            "depends_on": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of job names that must complete successfully before this job runs",
            },
            "database": {
                "type": "object",
                "description": "Redshift database configuration for maintenance operations",
                "properties": {
                    "service_name": {
                        "type": "string",
                        "description": "Name of the configured database service",
                    },
                    "labels": {
                        "type": "object",
                        "default": {},
                        "description": "Key-value pairs added as query comments for tracking and auditing",
                    },
                },
                "required": ["service_name"],
                "additionalProperties": False,
            },
            "params": {
                "type": "object",
                "properties": {
                    "schemas": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of schema names to run VACUUM and ANALYZE maintenance on",
                    },
                    "boost": {
                        "type": "boolean",
                        "default": False,
                        "description": "Whether to use VACUUM BOOST option for faster processing with higher resource usage, defaults to false",
                    },
                    "vacuum_type": {
                        "type": "string",
                        "enum": ["FULL", "SORT ONLY", "DELETE ONLY", "REINDEX", "RECLUSTER"],
                        "default": "FULL",
                        "description": "Type of VACUUM operation: 'FULL' reclaims space and sorts, 'SORT ONLY' sorts only, 'DELETE ONLY' reclaims space only, 'REINDEX' rebuilds interleaved indexes, 'RECLUSTER' re-sorts tables",
                    },
                },
            },
        },
        "required": ["job_type", "depends_on", "database"],
    }

    MAX_NUM_VACUUM_ATTEMPTS = 3  # Maximum number of VACUUM attempts per table
    VACUUM_RETRY_DELAY = 30  # Delay in seconds between VACUUM retries
    VACUUM_UNSORTED_THRESHOLD = 5  # Minimum percent of unsorted rows in the table to run table VACUUM
    VACUUM_STATS_OFF_THRESHOLD = 10  # Minimum percent of statistics staleness to run table ANALYZE

    class TableInfo(NamedTuple):
        schema: str
        table: str
        unsorted: float  # Percent of unsorted rows in the table.
        stats_off: float  # Number that indicates how stale the table statistics is; 0 is current, 100 is out of date.

    def _parse_input(self):
        self.service = self.params["database"]["service_name"]
        self.schemas = self.params["params"].get("schemas")
        self.use_boost = self.params["params"].get("boost", False)
        self.vacuum_type = self.params["params"].get("vacuum_type", "FULL")
        self.db_labels = self.params["database"].get("labels", {})

    @cached_property
    def _redshift_handler(self) -> RedshiftHandler:
        handler = self.secrets_handler.get_service(service_name=self.service, env_config=self.env_config)
        if not isinstance(handler, RedshiftHandler):
            raise exceptions.BakuError(
                "Invalid database service type. Only Redshift is supported for RedshiftVacuumJob."
            )
        handler.update_labels(
            app="baku",
            pipeline_name=self.pipeline_name,
            pipeline_id=self.pipeline_id,
            job_name=self.name,
            job_id=self.id,
        )
        handler.update_labels(**self.db_labels)
        return handler

    def _get_tables_to_process(self) -> list[TableInfo]:
        schema_filter = "'" + "', '".join(self.schemas) + "'"
        get_tables_query = f"""
            SELECT
              schema,
              "table",
              unsorted,
              stats_off
            FROM svv_table_info
            WHERE (stats_off > 10 OR unsorted > 5)
              AND schema IN ({schema_filter})
              AND "table" NOT ILIKE '%\\_mv'
            ORDER BY size DESC NULLS LAST;
        """

        try:
            chunks = self._redshift_handler.execute(get_tables_query)
        except Exception as err:
            raise exceptions.BakuError("Could not get tables to VACUUM", err) from err

        return list(chain.from_iterable(chunks))

    def _run(self):
        self._redshift_handler.connect()
        self._redshift_handler.connection.autocommit = True

        if not self.schemas:
            self.logger.warn("No schemas defined! Doing nothing.")
            return

        tables = self._get_tables_to_process()
        num_tables = len(tables)
        self.logger.info(f"Running maintenance for {num_tables} tables")
        for iteration, row in enumerate(tables, 1):
            schema_name, table_name, unsorted, stats_off = row
            if unsorted and unsorted > self.VACUUM_UNSORTED_THRESHOLD:
                # Run VACUUM only if more than VACUUM_UNSORTED_THRESHOLD percent of the table is unsorted.
                # If less than 5% of rows are unsorted, default VACUUM will skip the table anyway.
                vacuum = (
                    f'VACUUM {self.vacuum_type} "{schema_name}"."{table_name}"{" BOOST" if self.use_boost else ""};'
                )
                success = False
                num_attempts = 1
                # Since only one VACUUM can run at the same time, retry a few
                # times in case it fails.
                while not success and num_attempts <= self.MAX_NUM_VACUUM_ATTEMPTS:
                    self.logger.info(f"[{iteration}/{num_tables}] Running {vacuum}")
                    try:
                        self._redshift_handler.execute(vacuum, autocommit=False)
                        self.logger.info(f"{vacuum} finished successfully")
                        success = True
                    except Exception as err:
                        self.logger.info(f"VACUUM attempt {num_attempts} for {schema_name}.{table_name} failed: {err}.")
                        num_attempts += 1
                        time.sleep(self.VACUUM_RETRY_DELAY)
                if not success:
                    # We still want to continue the maintenance.
                    self.logger.info(f"All VACUUM attempts for {schema_name}.{table_name} failed.")

            if stats_off and stats_off > self.VACUUM_STATS_OFF_THRESHOLD:
                # Run table ANALYZE only if statistics stale enough
                analyze = f'ANALYZE "{schema_name}"."{table_name}";'
                self.logger.info(f"[{iteration}/{num_tables}] Running {analyze}")
                try:
                    self._redshift_handler.execute(analyze)
                    self.logger.info(f"{analyze} finished successfully")
                except Exception as err:
                    self.logger.info(f"ANALYZE for {schema_name}.{table_name} failed: {err}.")
