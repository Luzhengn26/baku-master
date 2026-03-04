# Python Standard Library
import copy
import itertools
from functools import cached_property
from logging import Logger
from pathlib import Path

# Third Party Dependencies
import yaml

# Baku Dependencies
from api.logger import get_logger
from automation.generators import AbstractPipelineGenerator
from automation.generators.audit_logs import AuditLogsDataSource
from automation.handlers.redshift import Redshift

automation_logger = get_logger("api")


class AuditLogsPipelineGenerator(AbstractPipelineGenerator):
    """
    Class that generates Audit Logs pipeline, performs schema evolution,
        and handles the processes required to make that happen
    """

    type = "audit_logs"

    BACKFILLING_FREQUENCY_MINUTES = 10
    BACKFILLING_FREQUENCY_HOURS = 0

    FREQUENCY_MINUTES = 30
    FREQUENCY_HOURS = 0

    def __init__(
        self,
        redshift: Redshift,
        data_source: AuditLogsDataSource,
        pipeline_owner_email: str | None = None,
        view_schema: str = "public",
        current_state_view_schema: str = "etl_reporting",
        region: str = "fra",
        root_path: Path = Path(""),  # noqa: B008
        logger: Logger = automation_logger,
    ):
        super().__init__(data_source, pipeline_owner_email, logger)

        self.redshift = redshift
        self.data_source = data_source

        self.view_schema = view_schema
        self.current_state_view_schema = current_state_view_schema
        self.region = region
        self.root_path = root_path

        self.table_template = Path(__file__).parent / "templates" / "table.sql.jinja2"
        self.view_template = Path(__file__).parent / "templates" / "view.sql.jinja2"

        self.pipeline = None
        self.pipeline_version = None

    @property
    def pipeline_name(self) -> str:
        """
        Returns the name of the pipeline
        """
        if self.data_source.database_name is None:
            raise ValueError("Provide a valid name for the source database")
        return f"{self.data_source.database_name}_{self.data_source.table_name.replace('-', '_')}".title()

    @property
    def pipeline_folder_path(self) -> Path:
        """
        Returns the path to the folder of the audit log pipeline
        """
        return Path(
            self.root_path,
            "pipelines",
            "n26-audit-logs",
            self.data_source.database_name,
            self.data_source.table_name.replace("_", "-"),
        )

    @property
    def pipeline_yaml_file_path(self) -> Path:
        """
        Returns the path to the pipeline .yaml file
        """
        pipeline_filename = f"{self.data_source.database_name}-{self.data_source.table_name.replace('_', '-')}"
        return Path(
            self.pipeline_folder_path,
            f"{pipeline_filename[:47]}.yaml",
        )

    @property
    def view_file_path(self) -> Path:
        """
        Returns the path to the pipeline .sql.jinja2 template for the desired view

        Example:
            "create_schema1_databasename_tablename_view.sql.jinja2"
        """
        return Path(
            self.pipeline_folder_path,
            f"create_{self.view_schema}_{self.data_source.database_name}_{self.data_source.table_name}_view.sql.jinja2",
        )

    @property
    def table_file_path(self) -> Path:
        """
        Return the table file name, if needed versioned
        """
        return Path(
            self.pipeline_folder_path,
            f"create_{self.data_source.database_name}_{self.data_source.table_name}_"
            f"{'' if self.version is None else f'{self.version}_'}table.sql.jinja2",
        )

    @property
    def table_name(self) -> str:
        """
        Return the table file name, if needed versioned
        """
        return (
            f"{self.data_source.database_name}_{self.data_source.table_name}"
            f"{'' if self.version is None else f'_{self.version}'}_audit_log"
        )

    @property
    def view_name(self) -> str:
        return f"{self.data_source.database_name}_{self.data_source.table_name}"

    def _pick_table_sortkeys(self) -> list[str] | str:
        if not self.data_source.get_primary_key_columns():
            return "auto"

        return [self.data_source.get_primary_key_columns()[0], "audit_rev_timestamp"]

    def _pick_table_distkey(self) -> None | str:
        if not self.data_source.get_primary_key_columns():
            return

        return self.data_source.get_primary_key_columns()[0]

    def render_pipeline(self):
        """
        Render the pipeline .yaml file and explicitly pass all the relevant template params
        """

        if self.data_source.table_name == "audit_log_dml":
            self.render_template(
                jinja_template_path=Path(Path(__file__).parent / "templates" / "base_pipeline.yaml.jinja2"),
                output_file_path=self.pipeline_yaml_file_path,
                pipeline_name=self.pipeline_name,
                crontab_entry=self.generate_crontab_entry(
                    frequency_hours=self.FREQUENCY_HOURS, frequency_minutes=self.FREQUENCY_MINUTES
                ),
                pipeline_owner_email=self.pipeline_owner_email,
                database=self.data_source.database_name,
                source_table=self.data_source.table_name,
                region=self.region,
            )
            self.logger.info("Base pipeline rendered for %s", self.data_source.database_name)
        else:

            self.render_template(
                jinja_template_path=Path(Path(__file__).parent / "templates" / "pipeline.yaml.jinja2"),
                output_file_path=self.pipeline_yaml_file_path,
                pipeline_name=self.pipeline_name,
                crontab_entry=self.generate_crontab_entry(
                    frequency_hours=self.FREQUENCY_HOURS, frequency_minutes=self.FREQUENCY_MINUTES
                ),
                pipeline_owner_email=self.pipeline_owner_email,
                database=self.data_source.database_name,
                source_table=self.data_source.table_name,
                table_name=self.table_name,
                region=self.region,
                source_columns=self.data_source.get_columns(),
                source_primary_keys=self.data_source.get_primary_key_columns(),
                sortkeys=self._pick_table_sortkeys(),
                distkey=self._pick_table_distkey(),
                _has_super_column=self._has_super_column,
            )

            self.logger.info("Pipeline rendered for %s", self.data_source.source_object_name)

    @cached_property
    def _has_super_column(self):
        """
        Returns True if SUPER column is detected, False otherwise
        """
        return any(column["column_type"] == "SUPER" for column in self.complete_set_of_target_columns)

    def render_table(self, output_file_path: Path | None = None):
        """
        Render the pipeline .sql.jinja2 file and explicitly pass all the relevant template params

        Args:
            output_file_path (Optional[Path], optional): quite self explainatory huh?. Defaults to None.
        """
        output_file_path = self.table_file_path if output_file_path is None else output_file_path

        self.render_template(
            jinja_template_path=self.table_template,
            output_file_path=output_file_path,
            source_columns=self.complete_set_of_target_columns,
        )
        self.logger.info("Table DDL rendered for %s", self.data_source.source_object_name)

    def render_views(
        self,
        output_file_path: Path | None = None,
    ):
        """
        Render the pipeline .sql.jinja2 file and explicitly pass all the relevant template params.
            Nothing happens if no view_schemas are specified

        Args:
            output_file_path (Optional[Path], optional): quite self explainatory huh?. Defaults to None.
        """
        if not self.view_schema:
            return

        output_file_path = self.view_file_path if output_file_path is None else output_file_path

        self.render_template(
            jinja_template_path=self.view_template,
            output_file_path=output_file_path,
            view_schema=self.view_schema,
            database=self.data_source.database_name,
            source_table=self.data_source.table_name,
            source_columns=self.data_source.get_columns(),
            current_state_view_schema=self.current_state_view_schema,
        )

        self.logger.info("%s view DDL rendered for %s", self.view_schema, self.data_source.source_object_name)

    def source_exists(self) -> bool:
        """
        Checks wether the requested object exists in the data source.
            Returns True if it exists, False otherwise
        """
        return self.data_source.source_exists()

    def render_docs(self) -> None:
        """
        Render the docs.yaml file

        Output example:
        ```yaml
        name: Database_Table
        description: ""
        columns:
        - name: audit_event_id
          description: audit event identifier
        - name: audit_rev_timestamp
          description: audit revision timestamp
          ...
        ```
        """
        docs_dict = {
            "name": self.pipeline_name.lower(),
            "description": "",
            "columns": [
                *[
                    {
                        "name": col,
                        "description": description,
                    }
                    for col, description in self.audit_columns.items()
                ],
                *[
                    {
                        "name": column_info["column_name"],
                        "description": "",
                    }
                    for column_info in self.complete_set_of_target_columns
                ],
                *[
                    {
                        "name": col,
                        "description": description,
                    }
                    for col, description in self.etl_columns.items()
                ],
            ],
        }
        with open(self.docs_file, "w", encoding="utf-8") as docs_file:
            yaml.dump(docs_dict, docs_file, sort_keys=False)

    @property
    def audit_columns(self) -> dict[str, str]:
        """
        Get the audit columns for the audit logs pipeline generator.
        This property is needed to generalize the currently_imported_source_columns method

        Returns:
            dict: dict of audit columns with their descriptions
        """
        return {
            "audit_event_id": "Audit event identifier",
            "audit_rev_timestamp": "Audit revision timestamp",
            "audit_tbl_schema": "Audit table schema",
            "audit_tbl_name": "Audit table name",
            "audit_operation": "Audit operation type",
        }

    @property
    def metadata_columns(self) -> list:
        """
        Get the metadata columns for the audit logs pipeline generator.
        This property is needed to generalize the currently_imported_source_columns method

        Returns:
            list: list of metadata columns
        """
        return list(self.audit_columns.keys()) + list(self.etl_columns.keys())

    # ------------------------------------- Set of methods key to the schema evolution
    @property
    def most_recent_table_ddl_path(self) -> Path:
        """
        Detect what is the most recent jinja2 file in the provided folder.

        Logic:
        - Get all the .jinja2 files that are in the pipeline's folder
        - If there's just one, we're good
        - If there are more,
            - If one is unversioned we know that then it cannot be the most recent, so we exclude it
            - We then sort the remaining ones, and we take the last one

        Example:
        jinja_in_pipeline_folder = ['create_database_table_table202201010001.sql.jinja2',  #Jan 01 2022
                                    'create_database_table_table202212312359.sql.¡jinja2', #Dec 31 2022
                                    'create_database_table_table.sql.jinja2']              #Unversioned, hence even older

        Given that is sorted, we know that if there is an 'unversioned' file, it's outdated.
        We are then left with just the first two files in the example, and we then take the last one,
            as sorting will take care of that

        Returns:
            most_recent_table_ddl_path (Path): Path to the table's most recent DDL
        """
        jinja_in_pipeline_folder = sorted(
            [jinja_filename.name for jinja_filename in Path(self.pipeline_folder_path).glob("*_table.sql.jinja2")]
        )
        if len(jinja_in_pipeline_folder) == 0:
            raise ValueError(f"Cannot find any table DDL file in {self.pipeline_folder_path}")

        if len(jinja_in_pipeline_folder) == 1:
            return Path(self.pipeline_folder_path, jinja_in_pipeline_folder[0])

        # If there's an unversioned jinja2 file, we know that that is the oldest one, so we remove it
        unversioned_filename = f"create_{self.data_source.database_name}_{self.data_source.table_name}_table.sql.jinja2"

        if unversioned_filename in jinja_in_pipeline_folder:
            jinja_in_pipeline_folder.remove(unversioned_filename)

        return Path(self.pipeline_folder_path, jinja_in_pipeline_folder[-1])

    @cached_property
    def complete_set_of_target_columns(self) -> list[dict[str, str | int]]:
        """
        Get the complete list of columns that should be included in the pipeline.
        If we do not have a pipeline or we do not have droped columns,
            the complete set of target columns  will be the list of source column.
        Otherwise (if some source columns happen to be dropped), then we:
        - Get the latest table DDL
        - Append to the new columns to the currently transformed ones
        - Find in the latest table DDL the datatype of the dropped column and enrich the columns data with it
        - Reformat the columns (with the indent and all that sharade)

        Logic:
        This is different from the list of source columns,
            as if we happen to have some dropped columns in the source,
            we should keep on including them in our pipeline.
        It's not up to us to drop column(s) in dowstream objects
        """
        if not self.pipeline_exists():
            return self.data_source.get_columns()

        schema_name, table_name = self.get_current_redshift_schema_and_table()

        columns_data = self.redshift.get_columns_datatype(schema_name, table_name)

        # Remove metadata columns
        columns_data = [
            column_data for column_data in columns_data if column_data["column_name"] not in self.metadata_columns
        ]

        self.logger.info(
            "We are currently extracting %s", ", ".join(column_data["column_name"] for column_data in columns_data)
        )

        new_columns_data = [
            source_columns_data
            for source_columns_data in self.data_source.get_columns()
            if source_columns_data["column_name"] in self.new_columns
        ]

        columns_data.extend(new_columns_data)

        return self.data_source.column_data_formatter(columns_data)

    def get_current_redshift_schema_and_table(self) -> tuple[str, str]:
        """
        Extract from the last version of the import-to-redshift job the details related to the current version
            of the table schema and the table name.
        We chose the import-to-redshift job as it resolves the complications related to
            the merge pattern naming conventions
        """
        import_to_rs_job_name = self.detect_most_recent_version_of_specific_job("import-to-redshift")
        table_schema = self.pipeline["jobs"][import_to_rs_job_name]["params"]["schema_name"]
        table_name = self.pipeline["jobs"][import_to_rs_job_name]["params"]["table_name"]
        return table_schema, table_name

    def add_new_set_of_versioned_jobs(self) -> None:
        """
        Generate a new pipeline version suffix (YYYYMMDDHHMMSS) and then proceed to version
            all the available jobs
        """
        self.version = self.generate_new_pipeline_version_suffix()

        self.logger.info("Generating schema evolution for new version: %s", self.version)

        self.add_newly_versioned_create_table_job()

        self.add_newly_versioned_transform_job()

        self.add_newly_versioned_import_to_redshift_job()

        if self.pipeline_has_merge_job():
            self.add_newly_versioned_merge_job()

        self.dump_yaml_pipeline()

    def add_newly_versioned_transform_job(self):
        """
        Creates a newly versioned transform job that takes care of updating exclusively
            the list of columns in the output, while keeping everything as is

        Params:
            pipeline (dict): Decoded pipeline yaml definition to Python dict
            version (str): YYYYMMDDHHMMSS
            columns (dict): List of columns in the source database's table

        Returns:
            pipeline (dict): Decoded pipeline yaml definition to Python dict
                                enriched with an additional transform job

        Parameters to change:
            transform-raw-to-csv-{{ version }}:
                params:
                    output:
                        fields:
                        - event_id
                        - rev_timestamp
                        - tbl_schema
                        - tbl_name
                        - operation
                        - row_data.every_single_column
                        - batch_id
        """

        # Detect the name of the job whose params we want to slightly edit
        transform_job_name = self.detect_most_recent_version_of_specific_job("transform-raw-to-csv")

        # Create a new version of the job, based on a copy of the job found in the previous step
        # We are using a deep copy as otherwise there may interference with the original job
        self.pipeline["jobs"][f"transform-raw-to-csv-{self.version}"] = copy.deepcopy(
            self.pipeline["jobs"][transform_job_name]
        )

        # To make the code a bit more readable
        transform_job_to_change = self.pipeline["jobs"][f"transform-raw-to-csv-{self.version}"]

        transform_job_to_change["depends_on"].append(transform_job_name)

        # Edit the desired param
        output_fields = list(
            itertools.chain(
                ["event_id", "rev_timestamp", "tbl_schema", "tbl_name", "operation"],
                [f"row_data.{column_info['column_name']}" for column_info in self.complete_set_of_target_columns],
                ["batch_id"],
            )
        )

        transform_job_to_change["params"]["output"]["fields"] = output_fields

        if self._has_super_column:
            transform_job_to_change["params"]["output"]["nullchar"] = ""

        # Set max_file_age_days to 9999 days (~27 years) during versioning to effectively disable
        # the time-based catalog filtering. This ensures the new versioned pipeline processes ALL
        # historical data, including files created before the versioning started. This prevents
        # data gaps when the old and new pipeline versions run in parallel during the transition.
        # After versioning completes, the cleanup logic in abstract_pipeline_generator.py will
        # remove this parameter, allowing the job to use its default value (30 days) for optimal
        # performance.
        # NOTE: We need to insert this at the correct position in the dict (after max_records_per_batch)
        # to match the expected YAML structure. We rebuild the params dict with the correct order.
        params = transform_job_to_change["params"]
        ordered_params = {}
        for key, value in params.items():
            # Skip max_file_age_days if it already exists - we'll add it in the right position below
            if key == "max_file_age_days":
                continue
            ordered_params[key] = value
            # Insert max_file_age_days right after max_records_per_batch
            if key == "max_records_per_batch":
                ordered_params["max_file_age_days"] = 9999
        transform_job_to_change["params"] = ordered_params

        self.logger.info(f"transform-raw-to-csv-{self.version} job created!")

    def add_newly_versioned_import_to_redshift_job(self):
        """
        Creates a newly versioned import job that takes care of updating exclusively
            the desired parameters, while keeping the remainig ones as they are.

        Returns:
            pipeline (dict): Decoded pipeline yaml definition to Python dict
                                enriched with an additional transform job

        Parameters to change:
            import-to-redshift-{{ version }}:
                --  depends_on:
                        - create-table-{{ version }}
                        - transform-raw-to-csv-{{ version }}
                --  params:
                        schema_name: ods
                        table_name: {{ database }}_{{ table_name }}_{{ version }}_audit_log
                        manifest_path: rdbms/{{ pipeline_name }}/import-to-redshift-{{ version }}/manifest
                        source_job_name: transform-raw-to-csv-{{ version }}
                        copy_columns:
                        - audit_event_id
                        - audit_rev_timestamp
                        - audit_tbl_schema
                        - audit_tbl_name
                        - audit_operation
                        - every_single_column
                        - batch_id
        """

        # Detect the name of the job whose params we want to slightly edit
        original_import_to_rs_job_name = self.detect_most_recent_version_of_specific_job("import-to-redshift")
        new_import_to_rs_job_name = f"import-to-redshift-{self.version}"

        # We are using a deep copy as otherwise there may interference with the original job
        # Create a new version of the job, based on a copy of the job found in t he previous step
        self.pipeline["jobs"][new_import_to_rs_job_name] = copy.deepcopy(
            self.pipeline["jobs"][original_import_to_rs_job_name]
        )

        # To make the code a bit more readable, we store the job's reference in a variable
        new_import_to_rs_job = self.pipeline["jobs"][new_import_to_rs_job_name]

        # Edit the disired params
        new_import_to_rs_job["depends_on"] = [
            f"create-table-{self.version}",
            f"transform-raw-to-csv-{self.version}",
            original_import_to_rs_job_name,
        ]
        new_import_to_rs_job["params"]["schema_name"] = "ods"
        if self.pipeline_has_merge_job():
            new_import_to_rs_job["params"][
                "table_name"
            ] = f"{self.data_source.database_name}_{self.data_source.table_name}_{self.version}_audit_log_landing"
        else:
            new_import_to_rs_job["params"][
                "table_name"
            ] = f"{self.data_source.database_name}_{self.data_source.table_name}_{self.version}_audit_log"
        new_import_to_rs_job["params"][
            "manifest_path"
        ] = f"rdbms/{self.pipeline_name}/{new_import_to_rs_job_name}/manifest"
        new_import_to_rs_job["params"]["source_job_name"] = f"transform-raw-to-csv-{self.version}"

        copy_columns = list(
            itertools.chain(
                ["audit_event_id", "audit_rev_timestamp", "audit_tbl_schema", "audit_tbl_name", "audit_operation"],
                [column_info["column_name"] for column_info in self.complete_set_of_target_columns],
                ["batch_id"],
            )
        )

        new_import_to_rs_job["params"]["copy_columns"] = copy_columns

        # No matter what, we need to define nullchar to be ''
        if self._has_super_column:
            new_import_to_rs_job["params"]["input"]["nullchar"] = ""
            # And we need to append EMPTYASNULL iff it's not already present
            if "EMPTYASNULL" not in new_import_to_rs_job["params"]["copy_args"]:
                new_import_to_rs_job["params"]["copy_args"].append("EMPTYASNULL")

        self.logger.info(f"import-to-redshift-{self.version} job created!")

    def remove_dependencies_on_old_version_of_jobs(self):
        """
        In the first part of the schema evolution we decided to run the old set of jobs before the new one (DWH-4884).
        This adds new depends_on in the new version of the transform and import jobs,
            which we then have to remove once we remove the outddated set of jobs,
            otherwise it jobs in the pipeline would depend on jobs that are not present anymore in the pipeline definition
        """
        # Get the latest set of jobs
        latest_jobs = [job_name for job_name in self.pipeline["jobs"] if job_name.endswith(self.version)]

        for latest_job in latest_jobs:

            self.pipeline["jobs"][latest_job]["depends_on"] = [
                job_name
                for job_name in self.pipeline["jobs"][latest_job]["depends_on"]
                if job_name.endswith(self.version)
            ]

            self.logger.info("Removed outdated 'depends_on' from %s", latest_job)

    def pipeline_specific_adjustments(self):
        """
        Some small adjustments are needed to the existing jobs when we perform schema evolution for the audit log pipelines.
        In this method we take care of exactly that.
        """

        self.remove_dependencies_on_old_version_of_jobs()

        self.persist_old_parameters_in_new_create_table_job()

        self.add_newly_versioned_create_view_job()
