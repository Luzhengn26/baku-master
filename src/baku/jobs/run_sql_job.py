# Python Standard Library
import os
from enum import Enum
from functools import cached_property
from pathlib import Path

# Third Party Dependencies
from jinja2 import Template

# Baku Dependencies
from baku import exceptions
from baku.handlers.catalog import CatalogHandler
from baku.handlers.db import RDBHandlerInterface
from baku.jobs import JobInterface
from baku.state import BakuState
from baku.utils import compute_sha256, read_template_file, retry

ENV_VAR_TAG = "env_var__"
DEFAULT_TRANSACTION_SCOPE = "sql_query"


class RunMode(Enum):
    ONCE = "once"
    ONCHANGE = "on-change"
    ALWAYS = "always"


class RunSqlJob(JobInterface):
    """Job that executes SQL statements in a given database.

    Example:

    job_type: RunSqlJob
    depends_on: []
    database:
        service_name: redshift_dwh                   -> Name of the database service in Baku's config.
        labels:                                      -> List of key/values to be added as comments in the queries.
            team: dwh
    params:
        run_mode: on-change                          -> Define how often the job should run.
        sql_template_paths:                          -> Paths for Jinja templates with SQL statements.
            - run_sql/dir/run_a_count.sql.jinja2
        template_variables:                          -> Variables to be applied in the Jinja templates.
            table_name: bo_authorisation_raw
            view_name: bo_authorisation
    """

    type = "run-sql-job"
    schema = {
        "$id": "run-sql-job",
        "type": "object",
        "properties": {
            "job_type": {
                "const": "RunSqlJob",
                "description": "Job type identifier, must be 'RunSqlJob'",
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
                "description": "Database configuration for SQL execution",
                "properties": {
                    "service_name": {
                        "type": "string",
                        "description": "Name of the configured database service to execute SQL statements against",
                    },
                    "labels": {
                        "type": "object",
                        "default": {},
                        "description": "Key-value pairs added as SQL comments for query tracking and auditing",
                    },
                },
                "required": ["service_name"],
                "additionalProperties": False,
            },
            "params": {
                "type": "object",
                "properties": {
                    "sql_template_paths": {
                        "type": "array",
                        "items": {"type": "string", "format": "jinja2-file", "validators": ["template-path-validator"]},
                        "description": "List of paths to Jinja2 SQL template files to execute in order",
                    },
                    "template_variables": {
                        "type": "object",
                        "description": "Variables available in Jinja2 templates for SQL rendering (e.g., table names, sortkeys, distkeys)",
                        "properties": {
                            "sortkeys": {
                                "oneOf": [
                                    {"type": "array", "items": {"type": "string"}, "minItems": 1},
                                    {"type": "string", "enum": ["none", "auto"]},
                                ],
                                "description": "Redshift SORTKEY specification: array of column names, 'none', or 'auto'",
                            },
                            "diststyle": {
                                "type": "string",
                                "enum": ["AUTO", "EVEN", "ALL"],
                                "description": "Redshift DISTSTYLE: 'AUTO' lets Redshift decide, 'EVEN' distributes evenly, 'ALL' replicates to all nodes",
                            },
                            "distkey": {
                                "type": "string",
                                "description": "Redshift DISTKEY column name for data distribution (mutually exclusive with diststyle)",
                            },
                        },
                        "not": {
                            "allOf": [{"required": ["diststyle"]}, {"required": ["distkey"]}],
                            "errorMessage": "Pipeline cannot have both distkey and diststyle",
                        },
                        "additionalProperties": True,
                    },
                    "run_mode": {
                        "type": "string",
                        "enum": ["once", "on-change", "always"],
                        "description": "Execution strategy: 'once' (run only once), 'on-change' (run when template changes), 'always' (run every time)",
                    },
                    "transaction_scope": {
                        "type": "string",
                        "enum": ["no_transaction", "sql_template", "sql_query"],
                        "default": DEFAULT_TRANSACTION_SCOPE,
                        "description": "Transaction boundary: 'sql_query' (transaction per statement), 'sql_template' (transaction per file), 'no_transaction' (no transactions)",
                    },
                },
                "required": ["sql_template_paths", "run_mode"],
                "additionalProperties": False,
            },
        },
        "required": ["job_type", "depends_on", "database", "params"],
        "additionalProperties": False,
    }

    @cached_property
    def db_handler(self) -> RDBHandlerInterface:
        handler = self.secrets_handler.get_service(self.service, self.env_config)
        handler.update_labels(
            app="baku",
            pipeline_name=self.pipeline_name,
            pipeline_id=self.pipeline_id,
            job_name=self.name,
            job_id=self.id,
        )
        handler.update_labels(**self.db_labels)
        return handler

    def _parse_input(self) -> None:
        if not self.params["params"]:
            raise exceptions.InvalidArgumentError("RunSqlJob requires at least one input param.")

        # Check sql_template_paths parameter
        if "sql_template_paths" not in self.params["params"].keys():
            raise exceptions.InvalidArgumentError("RunSqlJob requires 'sql_template_paths' to be specified")
        else:
            self.sql_template_paths = self.params["params"]["sql_template_paths"]

            if not self.sql_template_paths:
                raise exceptions.InvalidArgumentError("Exiting RunSQLJob early as no templates found in path")

            # enforce sql_template_paths is a list so that RunSqlJob works with single or multiple templates
            if not isinstance(self.sql_template_paths, list):
                raise exceptions.InvalidArgumentError(
                    "Exiting RunSQLJob early as templates must be specified as a list"
                )

            # get all files within a directory or the file itself
            self.sql_template_paths = [path for paths in self.sql_template_paths for path in self._get_files(paths)]

            # if there are duplicates fail the job (otherwise it will fail in live)
            if any(self.sql_template_paths.count(path) > 1 for path in self.sql_template_paths):
                raise exceptions.InvalidArgumentError("Exiting RunSQLJob early as there are duplicate templates found")

        # get template variables to be used in a kwargs / splat to render
        # TODO: CHECK template variables and input_name could have a collision
        try:
            # check if we have template vars
            self.template_variables = self.params["params"]["template_variables"]
            if not isinstance(self.template_variables, dict):
                raise exceptions.InvalidArgumentError("RunSqlJob template variables must be provided as a dictionary")
        except (KeyError, TypeError):
            self.template_variables = dict()

        # Determine run_mode
        self.run_mode = self._determine_run_mode(run_mode=self.params["params"].get("run_mode"))

        # Determine transaction scope
        self.transaction_scope = self.params["params"].get("transaction_scope", DEFAULT_TRANSACTION_SCOPE)

        # construct the template input string from specified templates
        self.sql_template_sep = "\n"
        match self.transaction_scope:
            case "no_transaction":
                self.transactional_mode = False
            case "sql_template":
                self.transactional_mode = True
                self.sql_template_sep += "COMMIT;\n"
            case "sql_query":
                self.transactional_mode = True
            case _:
                raise exceptions.InvalidArgumentError(f"Invalid transactional_scope value: '{self.transaction_scope}'")

        self.sql_template_input_string = (
            self.sql_template_sep.join(
                read_template_file(self.pipeline_base_directory, tmpl_path) for tmpl_path in self.sql_template_paths
            )
            + "\n"
        )
        self.sql_template = Template(self.sql_template_input_string)

        self.service = self.params["database"]["service_name"]
        self.db_labels = self.params["database"].get("labels", {})

        # add some default variables to the template environment
        # TODO: document these when creating user documentation for RunSqlJob
        self.template_variables["default_owner"] = self.env_config["services"][self.service]["default_owner"]
        self.template_variables["default_view_readers"] = self.env_config["services"][self.service].get(
            "default_view_readers", []
        )
        self.template_variables["baku_states"] = BakuState.all

        self.template_env_var_used = self._overwrite_template_variables_from_environment()

        self.rendered_sql_template = self.sql_template.render(
            **self.template_variables,
        )

    @staticmethod
    def _determine_run_mode(run_mode: str | None) -> RunMode:
        """
        Determines run_mode mode based on pipeline parameters. It's able to resolves RunMode based on:
            - run_mode pipeline parameter

        If both parameters are defined by error, the legacy run-on-template-change takes precedence.
        """
        # If neither of parameters are defined, set run_mode to always
        if run_mode is None:
            return RunMode.ALWAYS

        # Resolve RunMode using provided value
        try:
            return RunMode(run_mode)
        except ValueError as exc:
            raise exceptions.BakuError(
                f'run_mode parameter "{run_mode}" not recognized. '
                + f'Use one of these instead: {", ".join([rm.value for rm in RunMode])}. '
            ) from exc

    @retry()
    def _run(self) -> None:
        if self.run_mode in [RunMode.ONCHANGE, RunMode.ONCE]:
            self.catalog_handler = self._get_catalog_handler()
            last_template_hash = self.fetch_last_query_hash(catalog_handler=self.catalog_handler)

            if self.run_mode == RunMode.ONCE and last_template_hash is not None:
                self.logger.info(
                    "Exiting RunSQLJob, job's run_mode specified as 'once'. The job has already run before."
                )
                return

            current_template_hash = compute_sha256(self.rendered_sql_template)
            # compare the hash
            if last_template_hash == current_template_hash:
                self.logger.info(
                    "Exiting RunSQLJob, job's run_mode specified as 'on-change'. "
                    + f"No changes in the SQL template detected. Template's hash: '{current_template_hash}'"
                )
                return
            else:
                self._update_event_info(template_hash=current_template_hash)

        # Run query only after the hash has been checked
        try:
            self.db_handler.execute(
                self.rendered_sql_template, statement_timeout=None, transactional_mode=self.transactional_mode
            )
        except Exception as err:
            if self.template_env_var_used:
                # In this branch of the RunSQLJob job we expect sensitive data to be contained
                # in the full traceback and exception objects - therefore we remove it using `from None`
                # The full error will be in the event info
                self._update_event_info(run_sql_error=str(err))
                original_exception_class = str(err.__class__)
                raise exceptions.BakuError(
                    f"Original exception class: '{original_exception_class}'; "
                    f"SQL state: '{getattr(err, 'sql_state', None)}'; "
                    f"Raw SQL template: '{str(self.sql_template_input_string)}'"
                ) from None
            else:
                raise err

        self.logger.info(f"committed changes for SQL templates {', '.join(self.sql_template_paths)}")
        if self.run_mode in [RunMode.ONCHANGE, RunMode.ONCE]:
            self.catalog_handler.write_run_sql_job_query_hash(db_name=self.service, query_hash=current_template_hash)

    @staticmethod
    def fetch_last_query_hash(catalog_handler: CatalogHandler) -> str | None:
        """Only used for run_mode: on-change"""
        last_template_hash = catalog_handler.fetch_run_sql_job_query_hash()
        return last_template_hash[0] if last_template_hash else None

    def _get_catalog_handler(self) -> CatalogHandler:
        """Only used for run_mode: on-change"""
        return CatalogHandler(
            self.env_config,
            self.metadata_handler,
            self.pipeline_name,
            self.pipeline_id,
            self.pipeline_lock_key,
            self.name,
            self.id,
        )

    def _get_files(self, file_path: str) -> list[str]:
        base_dir = Path(self.pipeline_base_directory)

        # If is a directory, return all the files from first level [e.g. .templates/*.sql.jinja2]
        if base_dir.joinpath(file_path).is_dir():
            return [str(path.relative_to(base_dir)) for path in base_dir.joinpath(file_path).glob("*.sql.jinja2")]

        # If not a directory, list all files that match the path under base_dir [e.g. templates/abc_*.sql.jinja2]
        else:
            return [str(path.relative_to(base_dir)) for path in base_dir.glob(file_path)]

    def _overwrite_template_variables_from_environment(self) -> bool:
        """
        Overwrite template variables with a environment variable value.

        This optional parameter format is:
            "template_variable: `<ENV_VAR_TAG><environment_variable_name>`"

        Returns: if template variables loaded from environment variable

        """
        template_env_var_used = False
        for key, value in self.template_variables.items():
            # only first level key/value is allowed
            # i.e., no list usage or nested structures for ENV variable usage
            if isinstance(value, str) and key.startswith(ENV_VAR_TAG):
                self.template_variables[key] = os.environ.get(value)
                template_env_var_used = True
        return template_env_var_used
