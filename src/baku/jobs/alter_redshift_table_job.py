# Baku Dependencies
from baku import exceptions
from baku.handlers.db import RedshiftHandler
from baku.jobs import JobInterface
from baku.utils import retry


class AlterRedshiftTableJob(JobInterface):
    """Job that changes the sorting or distribution of tables in Redshift.

    Example job:
    --------------
    redshift:
      type: service
      service_name: redshift_dwh
    dynamic_params:
        - table_schema
        - table_name
        - new_distribution_style
        - new_distribution_column
        - new_sort_columns
    """

    type = "alter-redshift-table"
    schema = {
        "$id": "alter-redshift-table",
        "properties": {
            "job_type": {"const": "AlterRedshiftTableJob"},
            "redshift": {
                "type": "object",
                "description": "Redshift database configuration",
                "properties": {
                    "service_name": {
                        "type": "string",
                        "description": "Service name referencing Redshift cluster in secrets configuration",
                    }
                },
                "required": ["service_name"],
            },
            "dynamic_params": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of required dynamic parameter names that must be provided at runtime",
            },
        },
        "required": ["job_type", "dynamic_params", "redshift"],
    }

    def _parse_input(self):
        parsed_input = {
            "params": self.params["params"],
            "dynamic_params": self.params["dynamic_params"],
        }

        self.redshift = self.params["redshift"]["service_name"]
        self.table_schema = parsed_input["dynamic_params"]["table_schema"]
        self.table_name = parsed_input["dynamic_params"]["table_name"]
        self.new_distribution_style = parsed_input["dynamic_params"]["new_distribution_style"]
        self.new_distribution_column = parsed_input["dynamic_params"]["new_distribution_column"]
        self.new_sort_columns = parsed_input["dynamic_params"]["new_sort_columns"]

    @retry()
    def _run(self):
        redshift_handler = self._get_redshift_handler()
        alter_stmts = []
        successful_stmts = []

        self._validate_table_presence(redshift_handler)

        if self.new_sort_columns:
            self._validate_columns_presence(redshift_handler, [self.new_distribution_column, *self.new_sort_columns])
        else:
            self._validate_columns_presence(redshift_handler, [self.new_distribution_column])

        if self.new_distribution_style or self.new_distribution_column:
            self._validate_distribution_change(
                redshift_handler, self.new_distribution_style, self.new_distribution_column
            )

            if self.new_distribution_column:
                alter_stmts += [f"ALTER DISTSTYLE {self.new_distribution_style} DISTKEY {self.new_distribution_column}"]
            else:
                alter_stmts += [f"ALTER DISTSTYLE {self.new_distribution_style}"]

        if self.new_sort_columns:
            self._validate_sorting_change(redshift_handler, self.new_sort_columns)
            alter_stmts += [f"ALTER SORTKEY ({', '.join(self.new_sort_columns)})"]

        self._update_event_info(alter_stmts=alter_stmts)

        for stmt in alter_stmts:
            redshift_handler.execute(f"ALTER TABLE {self.table_schema}.{self.table_name} {stmt};")
            successful_stmts += [stmt]
            self._update_event_info(successful_stmts=successful_stmts)
            self.logger.debug(f"Successfully executed statement: {stmt}")

        self.logger.info(f"Successfully altered table {self.table_schema}.{self.table_name}")

    def _get_redshift_handler(self) -> RedshiftHandler:
        return self.secrets_handler.get_service(self.redshift, self.env_config)

    def _validate_table_presence(self, db_handler):
        query = (
            "SELECT n.nspname || '.' || c.relname "
            "FROM pg_namespace AS n "
            "INNER JOIN pg_class AS c ON n.oid = c.relnamespace "
            "WHERE n.nspname = %s AND c.relname = %s;"
        )
        result = db_handler.execute(query, vars=(f"{self.table_schema}", self.table_name))

        if len(list(result)) == 0:
            raise exceptions.UndefinedTableError(f"{self.table_schema}.{self.table_name} does not exist.")

    def _validate_columns_presence(self, db_handler, columns=None):
        if columns is None:
            columns = []

        query = (
            "SELECT a.attname "
            "FROM pg_namespace AS n "
            "INNER JOIN pg_class AS c ON n.oid = c.relnamespace "
            "INNER JOIN pg_attribute AS a ON c.oid = a.attrelid "
            "LEFT OUTER JOIN pg_attrdef AS adef ON a.attrelid = adef.adrelid AND a.attnum = adef.adnum "
            "WHERE c.relkind = 'r' "
            "AND a.attnum > 0 "
            "AND n.nspname = %s AND c.relname = %s;"
        )

        result = db_handler.execute(query, vars=(f"{self.table_schema}", self.table_name))
        existing_columns = [item[0] for sublist in list(result) for item in sublist]
        missing_columns = [str(c) for c in columns if c and str(c) not in existing_columns]

        if len(missing_columns) > 0:
            raise exceptions.InvalidArgumentError(
                f"{self.table_schema}.{self.table_name} does not contain columns {', '.join(missing_columns)}"
            )

    def _validate_distribution_change(self, db_handler, dist_style=None, dist_key=None):
        """Queries taken from the redshift utils script to generate DDLs of existing tables.
        @see: https://github.com/awslabs/amazon-redshift-utils/blob/master/src/AdminViews/v_generate_tbl_ddl.sql
        """
        if not dist_style:
            raise exceptions.IllegalArgumentError("Must inform the DISTSTYLE")

        new_distribution = f"{dist_style}({dist_key})" if dist_key else dist_style

        dist_style_query = (
            "SELECT CASE WHEN c.reldiststyle = 0 THEN 'EVEN' "
            "WHEN c.reldiststyle = 1 THEN 'KEY' "
            "WHEN c.reldiststyle = 8 THEN 'ALL' "
            "WHEN c.reldiststyle = 9 THEN 'AUTO' "
            "ELSE 'UNKNOWN DISTSTYLE' END "
            "FROM pg_namespace AS n "
            "INNER JOIN pg_class AS c ON n.oid = c.relnamespace "
            "WHERE n.nspname = %s AND c.relname = %s;"
        )

        dist_key_query = (
            "SELECT a.attname "
            "FROM pg_namespace AS n "
            "INNER JOIN pg_class AS c ON n.oid = c.relnamespace "
            "INNER JOIN pg_attribute AS a ON c.oid = a.attrelid "
            "WHERE c.relkind = 'r' "
            "AND a.attisdistkey IS TRUE "
            "AND a.attnum > 0 "
            "AND n.nspname = %s AND c.relname = %s;"
        )

        try:
            dist_style_result = db_handler.execute(dist_style_query, vars=(f"{self.table_schema}", self.table_name))
            current_dist_style = next(dist_style_result)[0][0]

            if current_dist_style == "KEY":
                dist_key_result = db_handler.execute(dist_key_query, vars=(f"{self.table_schema}", self.table_name))
                current_dist_key = next(dist_key_result)[0][0]
                current_distribution = f"KEY({current_dist_key})"
            else:
                current_distribution = current_dist_style
        except StopIteration:
            current_distribution = None

        self.logger.debug(f"{self.table_schema}.{self.table_name} is currently distributed by {current_distribution}")

        if current_distribution == new_distribution:
            raise exceptions.InvalidArgumentError(
                f"{self.table_schema}.{self.table_name} is already distributed by {current_distribution}"
            )

    def _validate_sorting_change(self, db_handler, sort_columns=None):
        if sort_columns is None:
            sort_columns = []

        sort_columns = [c for c in sort_columns if c]

        if not sort_columns:
            raise exceptions.IllegalArgumentError("Must inform the column name to set SORTKEY in Redshift")

        str_columns = [f"'{c}'" for c in sort_columns]
        query = (
            "SELECT a.attname, a.attsortkeyord as sort_position "
            "FROM pg_namespace AS n "
            "INNER JOIN pg_class AS c ON n.oid = c.relnamespace "
            "INNER JOIN pg_attribute AS a ON c.oid = a.attrelid "
            "WHERE c.relkind = 'r' "
            "AND abs(a.attsortkeyord) > 0 "
            "AND a.attnum > 0 "
            "AND n.nspname = %s AND c.relname = %s "
            "ORDER BY a.attname;"
        )

        result = db_handler.execute(query, vars=(f"{self.table_schema}", self.table_name))
        flattened_result = [item for sublist in list(result) for item in sublist]
        flattened_result.sort(key=lambda t: t[1])  # Sort by 'sort_position'
        current_sort_columns = [c[0] for c in flattened_result]

        if current_sort_columns == sort_columns:
            raise exceptions.InvalidArgumentError(
                f"{self.table_schema}.{self.table_name} is already sorted by {', '.join(str_columns)}"
            )
