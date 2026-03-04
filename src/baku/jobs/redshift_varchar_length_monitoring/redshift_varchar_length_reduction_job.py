# Python Standard Library
import re
from collections import defaultdict
from collections.abc import Iterator
from contextlib import closing
from itertools import chain

# Third Party Dependencies
from psycopg2.extras import RealDictCursor

from .varchar_length_optimisation_job_interface import VarcharLengthOptimisationJobInterface


class RedshiftVarcharLengthReductionJob(VarcharLengthOptimisationJobInterface):
    """
    Checks varchar lengths in tables and decrease length if needed

    Example job configuration:
    --------------------------
        check-varchar-lengths:
            job_type: RedshiftVarcharLengthReductionJob
            depends_on: []
            database:
              service_name: redshift_dwh
            params:
              varchar_length_threshold: 1024
              exclude_table_regex: .*_current$|.*_history$|.*_landing$
              schemas:
                - public
                - private
                - etl_reporting
                - ods
    """

    type = "redshift-varchar-length-monitoring-job"
    schema = {
        "$id": type,
        "properties": {
            "job_type": {"const": "RedshiftVarcharLengthReductionJob"},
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
                "description": "Parameters for varchar length reduction monitoring",
                "properties": {
                    "max_length": {
                        "type": "number",
                        "description": "Maximum varchar length threshold (deprecated, use varchar_length_threshold)",
                    },
                    "schemas": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of schema names to monitor for varchar length optimization",
                    },
                },
                "required": ["varchar_length_threshold", "schemas"],
            },
        },
        "required": ["job_type", "database"],
    }
    DEFAULT_COLUMN_LENGTH = 256

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.tables_to_process: defaultdict[str, defaultdict[str, dict]] = defaultdict(lambda: defaultdict(lambda: {}))

    def _parse_input(self):
        self.service = self.params["database"]["service_name"]
        self.db_labels = self.params["database"].get("labels", {})
        self.varchar_length_threshold = int(self.params["params"]["varchar_length_threshold"])
        self.schemas = self.params["params"].get("schemas", [])
        self.minimal_rows_in_table = self.params["params"].get("minimal_rows_in_table", 5_000_000)
        # default to not matching anything if the parameter is not defined ~ None
        self.exclude_table_regex = self.params["params"].get("exclude_table_regex", "(?!.*)")

    def get_columns_with_long_varchar(self) -> Iterator[tuple[str, str, str, int]]:
        """
        Returns an iterator that consists of columns with long varchar and corresponding schema/tables
        """
        columns_to_check_query = f"""
            WITH tables_w_deps AS (
                SELECT
                    ref_nsp.nspname AS table_schema,
                    ref_obj.relname AS table_name
                FROM pg_catalog.pg_class AS ref_obj
                INNER JOIN pg_catalog.pg_depend AS ref_dep
                    ON ref_obj.oid = ref_dep.refobjid
                INNER JOIN pg_catalog.pg_depend AS dep_dep
                    ON ref_dep.objid = dep_dep.objid
                JOIN pg_catalog.pg_class AS dep_obj
                    ON dep_dep.refobjid = dep_obj.oid
                    AND ref_obj.oid <> dep_obj.oid
                LEFT OUTER JOIN pg_catalog.pg_namespace AS ref_nsp
                    ON ref_obj.relnamespace = ref_nsp.oid
                WHERE TRUE
                    AND (
                        dep_dep.deptype = 'i'::"char"            -- i = DEPENDENCY_INTERNAL
                        or dep_dep.deptype = 'n'::"char"         -- n = DEPENDENCY_NORMAL
                    )
                    AND (
                        dep_obj.relkind = 'v'::"char"            -- v = view
                        or dep_obj.relkind = 'm'::"char"         -- m = materialized view
                    )
                    AND ref_nsp.nspname in ({",".join(f"'{schema}'" for schema in self.schemas)})
                GROUP BY 1,2
            ),

            long_varchar_tables AS (
                SELECT
                    nc.nspname    AS table_schema,
                    c.relname     AS table_name,
                    a.attname     AS column_name,
                    information_schema._pg_char_max_length(
                        information_schema._pg_truetypid(a.*, tp.*),
                        information_schema._pg_truetypmod(a.*, tp.*)
                    )             AS character_maximum_length
                FROM pg_attribute a,
                    pg_class c,
                    pg_namespace nc,
                    pg_type tp,
                    pg_tables t
                WHERE
                    a.attrelid = c.oid
                    AND a.atttypid = tp.oid
                    AND nc.oid = c.relnamespace
                    AND nc.nspname = t.schemaname
                    AND c.relname = t.tablename
                    AND a.attnum > 0
                    AND NOT a.attisdropped
                    AND c.relkind = 'r'::"char" -- r = ordinary table
                    AND nc.nspname IN ({",".join(f"'{schema}'" for schema in self.schemas)})
                    AND information_schema._pg_char_max_length(
                        information_schema._pg_truetypid(a.*, tp.*),
                        information_schema._pg_truetypmod(a.*, tp.*)
                    ) > {self.varchar_length_threshold}
            )
            SELECT
                long_varchar_tables.*
            FROM long_varchar_tables
            LEFT JOIN tables_w_deps
                USING (table_schema, table_name)
            WHERE tables_w_deps.table_name IS NULL
            ORDER BY table_name DESC; -- in merge pattern tables a landing table goes first
        """
        return chain.from_iterable(self.redshift_handler.execute(columns_to_check_query, statement_timeout=None))

    @classmethod
    def calculate_new_column_max_length(cls, current_actual_max_len: int | None) -> int:
        if current_actual_max_len is None:
            return cls.DEFAULT_COLUMN_LENGTH
        return cls.get_closest_pow2(current_actual_max_len)

    def _run(self):  # noqa: C901
        with closing(self.redshift_handler):
            self.redshift_handler.connect()

            # Get long columns from Redshift information schema
            columns_to_check = self.get_columns_with_long_varchar()

            # Get tables from Baku catalog
            processed_columns_from_catalog = set(
                self.catalog_handler.get_processed_redshift_varchar_columns(self.schemas)
            )
            # Filtering redshift list with values from catalog list
            for table_schema, table_name, column_name, character_maximum_length in columns_to_check:
                if (
                    table_schema,
                    table_name,
                    column_name,
                    character_maximum_length,
                ) not in processed_columns_from_catalog:
                    # e.g. {public: {table_1: {col_1:256, col_2:1024}, table_2: {...}, ...}, ...}
                    # column_tuple is a Tuple[<table_schema>, <table_name>, <column_name>, <character_maximum_length>]
                    self.tables_to_process[table_schema][table_name][column_name] = character_maximum_length

            # iterate through filtered tables and apply new types
            for schema, table_dict in self.tables_to_process.items():
                for table, columns_dict in table_dict.items():
                    # Ignore the table if it mathes exclude_table_regex
                    if re.match(self.exclude_table_regex, table) is not None:
                        self.logger.info(
                            f"Skipping {schema}.{table} because of exclusion criteria match: {self.exclude_table_regex}"
                        )
                        continue

                    # Check actual max varchar length for provided columns in table
                    get_table_size_query = f'SELECT COUNT(1) AS table_num_rows FROM "{schema}"."{table}";'
                    table_size = list(
                        self.redshift_handler.execute(
                            get_table_size_query, cursor_factory=RealDictCursor, statement_timeout=None
                        )
                    )[0][0]["table_num_rows"]
                    # If table is small then skip
                    if table_size < self.minimal_rows_in_table:
                        self.logger.info(
                            f"Skipping {schema}.{table} because rows in table less then threshold: "
                            f"{table_size} < {self.minimal_rows_in_table}"
                        )
                        continue

                    get_actual_max_length_query = "SELECT {max_cols} FROM {table};".format(
                        max_cols=", ".join([f'MAX(OCTET_LENGTH("{col}")) AS "{col}"' for col in columns_dict.keys()]),
                        table=f'"{schema}"."{table}"',
                    )
                    actual_max_lengths = list(
                        self.redshift_handler.execute(
                            get_actual_max_length_query, cursor_factory=RealDictCursor, statement_timeout=None
                        )
                    )[0][0]

                    for column, ddl_max_length in columns_dict.items():
                        if (
                            new_max_length := self.calculate_new_column_max_length(actual_max_lengths[column])
                        ) < ddl_max_length:
                            self._alter_column_length(
                                schema=schema,
                                table=table,
                                column=column,
                                new_max_length=new_max_length,
                                ddl_max_length=ddl_max_length,
                                actual_max_length=actual_max_lengths[column],
                            )

                            # Because merge-pattern tables are depend on each other, their definitions have to be
                            # consistent. Which means that varchar reduction has to be propagated to landing table
                            # in order to avoid issues on insertion in the future
                            if table.endswith((self.mp_current_suffix, self.mp_history_suffix)):
                                landing_table_name = self._get_base_table_name(table) + self.mp_landing_suffix
                                if self.redshift_handler.table_exist(schema=schema, table=landing_table_name):
                                    curr_col_len = self._get_column_length(
                                        schema=schema, table=landing_table_name, column=column
                                    )
                                    # avoid cases when column doesn't exist
                                    # or varchar length is already equal to desired
                                    if curr_col_len is not None and curr_col_len != new_max_length:
                                        self._alter_column_length(
                                            schema=schema,
                                            table=landing_table_name,
                                            column=column,
                                            new_max_length=new_max_length,
                                            ddl_max_length=ddl_max_length,
                                            actual_max_length=None,
                                        )
                        else:
                            # Do nothing but still we need to add a record to catalog
                            # in order to prevent this calculation again in the next pipeline run
                            self.catalog_handler.write_catalog_entry_without_mapping(
                                destination_metadata={
                                    "catalog_type": "Redshift_Varchar_Lengths",
                                    "table_schema": schema,
                                    "table_name": table,
                                    "column_name": column,
                                    "original_character_maximum_length": ddl_max_length,
                                    "applied_character_maximum_length": ddl_max_length,
                                    "actual_character_maximum_length": actual_max_lengths[column],
                                },
                                check_pipeline_lock=False,
                            )
