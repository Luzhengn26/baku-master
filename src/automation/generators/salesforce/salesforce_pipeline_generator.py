# Python Standard Library
import copy
import itertools
from functools import cached_property

# from functools import cached_property
from logging import Logger
from pathlib import Path
from typing import override

# Third Party Dependencies
import yaml

# Baku Dependencies
from api.logger import get_logger
from automation.generators import AbstractPipelineGenerator
from automation.generators.salesforce import SalesforceDataSource

automation_logger = get_logger("api")


class SalesforcePipelineGenerator(AbstractPipelineGenerator):
    """
    Class that generates Salesforce pipeline, performs schema evolution,
        and handles the processes required to make that happen
    """

    type = "salesforce"

    BACKFILLING_FREQUENCY_MINUTES = 10
    BACKFILLING_FREQUENCY_HOURS = 0

    FREQUENCY_MINUTES = 15
    FREQUENCY_HOURS = 0

    def __init__(
        self,
        data_source: SalesforceDataSource,
        pipeline_owner_email: str | None = None,
        view_schema: str = "public",
        current_state_view_schema: str = "etl_reporting",
        region: str = "fra",
        root_path: Path = Path(""),  # noqa: B008
        logger: Logger = automation_logger,
    ):
        super().__init__(data_source, pipeline_owner_email, logger)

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
    def pipeline_folder_path(self) -> Path:
        """
        Returns the path to the folder of the salesforce pipeline
        """
        return Path(
            self.root_path,
            "pipelines",
            "salesforce",
            self.data_source.table_name.replace("_", "-"),
        )

    @property
    def pipeline_name(self) -> str:
        """
        Returns the name of the pipeline
        """
        return f"salesforce_{self.data_source.table_name.replace('-', '_')}".title()

    @property
    def pipeline_yaml_file_path(self) -> Path:
        """
        Returns the path to the pipeline .yaml file
        """
        return Path(
            self.pipeline_folder_path,
            f"salesforce-{self.data_source.table_name.replace('_', '-')}.yaml",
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
            f"create_{self.view_schema}_salesforce_{self.data_source.table_name}_view.sql.jinja2",
        )

    @property
    def table_file_path(self) -> Path:
        """
        Return the table file name, if needed versioned
        """
        return Path(
            self.pipeline_folder_path,
            f"create_salesforce_{self.data_source.table_name}_"
            f"{'' if self.version is None else f'{self.version}_'}table.sql.jinja2",
        )

    @property
    def table_name(self) -> str:
        """
        Return the table file name, if needed versioned
        """
        return f"salesforce_{self.data_source.table_name}" f"{'' if self.version is None else f'_{self.version}'}"

    @property
    def view_name(self) -> str:
        return f"salesforce_{self.data_source.table_name}"

    def _pick_table_sortkeys(self) -> list[str] | str:
        """
        Pick the table sortkeys based on the primary key columns
        Salesforce response should only have one candidate for primary key determined by column type
        If there are multiple candidates, we take the first one
        """
        return [self.data_source.get_primary_key_columns()[0]]

    def _pick_table_distkey(self) -> None | str:
        return self.data_source.get_primary_key_columns()[0]

    def render_pipeline(self, output_file_path: Path | None = None) -> None:
        """
        Render the pipeline .yaml file and explicitly pass all the relevant template params

        Args:
            output_file_path (Optional[Path], optional): quite self explainatory huh?. Defaults to None.
            pipeline_template (Optional[Path], optional): Path to the template file. Defaults to None.
        """
        output_file_path = self.pipeline_yaml_file_path if output_file_path is None else output_file_path

        self.render_template(
            jinja_template_path=Path(Path(__file__).parent / "templates" / "pipeline.yaml.jinja2"),
            output_file_path=output_file_path,
            pipeline_name=self.pipeline_name,
            crontab_entry=self.generate_crontab_entry(
                frequency_hours=self.FREQUENCY_HOURS, frequency_minutes=self.FREQUENCY_MINUTES
            ),
            pipeline_owner_email=self.pipeline_owner_email,
            source_table=self.data_source.table_name,
            table_name=self.table_name,
            region=self.region,
            source_columns=self.data_source.get_columns(),
            source_primary_keys=self.data_source.get_primary_key_columns(),
            source_fetch_column=self.data_source.get_fetch_column(),
            sortkeys=self._pick_table_sortkeys(),
            distkey=self._pick_table_distkey(),
        )

        self.logger.info("Pipeline rendered for %s", self.data_source.source_object_name)

    def render_table(self, output_file_path: Path | None = None) -> None:
        """
        Render the pipeline .sql.jinja2 file and explicitly pass all the relevant template params

        Args:
            output_file_path (Optional[Path], optional): quite self explainatory huh?. Defaults to None.
            table_template (Optional[Path], optional): Path to the template file. Defaults to None.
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
            view_template (Optional[Path], optional): Path to the template file. Defaults to None.
        """
        if not self.view_schema:
            return

        output_file_path = self.view_file_path if output_file_path is None else output_file_path

        self.render_template(
            jinja_template_path=self.view_template,
            output_file_path=output_file_path,
            view_schema=self.view_schema,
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
        name: salesforce_account
        description: ""
        columns:
        - name: Id
          description: ""
        - name: Name
          description: ""
          ...
        ```
        """
        docs_dict = {
            "name": self.pipeline_name.lower(),
            "description": "",
            "columns": [
                *[
                    {
                        "name": column_info["column_name"],
                        "description": column_info.get("description", ""),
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
    def metadata_columns(self) -> list:
        """
        Get the metadata columns for the audit logs pipeline generator.
        This property is needed to generalize the currently_imported_source_columns method

        Returns:
            list: list of metadata columns
        """
        return list(self.etl_columns.keys())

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
        unversioned_filename = f"create_salesforce_{self.data_source.table_name}_table.sql.jinja2"

        if unversioned_filename in jinja_in_pipeline_folder:
            jinja_in_pipeline_folder.remove(unversioned_filename)

        return Path(self.pipeline_folder_path, jinja_in_pipeline_folder[-1])

    @cached_property
    def complete_set_of_target_columns(self) -> list[dict[str, str | int]]:
        """
        Get the complete list of columns that should be included in the pipeline.
        If we do not have a pipeline we simply return columns from Salesforce.

        Otherwise (during schema evolution) we:
        - Checke whether there are any dropped columns from the data source
        - If there are, we get their details from the original table DDL
        - Check whether any of the new columns created a new alias conflict with the existing columns.
            We don't want any of the existing alias to change (breaking deps). Therefore we use make
            sure that's not the case and only apply alias conflict formating (column_alias#column_name)
            to the new columns.
        - Reformat the columns (with the indent and all that sharade)
        """
        if self.pipeline_exists() and self.dropped_columns:
            columns_data = self.include_dropped_columns()
            columns_data = self.add_dropped_columns_datatypes(columns_data)
            columns_data = self.add_dropped_columns_description(columns_data)

            return self.data_source.column_data_formatter(columns_data)
        else:
            return self.data_source.get_columns()

    def add_dropped_columns_description(self, columns_data: list[dict[str, str | int]]) -> list[dict[str, str | int]]:
        """
        Adds the description of the dropped columns to the columns data.
        It uses the original create table job to get the description of the dropped columns.
        If the column description is not found, it will not update the column data.
        This is useful to keep the column descriptions consistent with the original create table job.
        Args:
            columns_data (list[dict[str, str | int]]): List of columns data to update with descriptions.
        Returns:
            list[dict[str, str | int]]: Updated columns data with descriptions added.
        """
        original_create_table_job = self.detect_previous_version_of_specific_job(
            "create-table", expect_min_two_jobs=False
        )
        view_aliases = self.pipeline["jobs"][original_create_table_job]["params"]["template_variables"]["view_aliases"]

        for c in self.dropped_columns:
            description = next((alias.get("description") for alias in view_aliases if alias["name"] == c), None)
            if description:
                next(
                    (cd.update({"column_description": description}) for cd in columns_data if cd["column_name"] == c),
                    None,
                )

        return columns_data

    def update_create_table_column_aliases(self) -> None:
        """
        It ensures that the column aliases are consistent with the original create table job
        and that any new columns added do not conflict with existing aliases.
        It also ensures that the column aliases are unique and do not conflict with each other.

        To begin with, we retrieve alias mapping from the original create table job.
        Then we check if any of the new columns' aliases conflict with the existing ones.
        If they do, we prepend the column name to the alias to avoid conflicts.
        If the column name is already in the original mapping, we use that mapping.
        If the column name is not in the original mapping, we generate a new alias
        and check if it conflicts with the existing aliases. If it does, we prepend the column name to the alias.
        If it doesn't, we use the new alias as is.
        Adjusts the pipeline's job
        """

        # get columns and their aliases from the original create table job
        create_table_job_name = self.detect_previous_version_of_specific_job(
            job_name_prefix="create-table", expect_min_two_jobs=False
        )

        view_aliases = self.pipeline["jobs"][create_table_job_name]["params"]["template_variables"]["view_aliases"]
        column_name_alias_mapping = {col["name"]: col for col in view_aliases}

        # get conflicting columns aliases over all columns that we're dealing with (both dropped and new ones)
        conflicts = self.data_source._get_conflicting_aliases(
            [column_data["column_name"] for column_data in self.complete_set_of_target_columns]
        )

        # check if an alias of a new column conflicts with the existingo nes
        for column_data in self.complete_set_of_target_columns:
            column_name = column_data["column_name"]

            # if the current column_data's column name is in the original mapping, we use that mapping
            if column_name_alias_mapping.get(column_name):
                column_data["column_alias"] = column_name_alias_mapping[column_name]["alias"]
                continue

            new_alias = self.data_source._get_column_alias(column_name)
            if new_alias in conflicts:
                # if the column name is in conflicts, we need to prepend the column name to the alias
                column_data["column_alias"] = f"{new_alias}#{column_name}"
            else:
                column_data["column_alias"] = new_alias

        # Persist aliases in the latest create-table job
        create_table_job_to_change_name = self.detect_most_recent_version_of_specific_job("create-table")
        create_table_job_to_change = self.pipeline["jobs"][create_table_job_to_change_name]
        create_table_job_to_change["params"]["template_variables"]["view_aliases"] = [
            {
                "name": column_data["column_name"],
                "alias": column_data["column_alias"],
                "description": column_data["column_description"],
            }
            for column_data in self.complete_set_of_target_columns
        ]

        # Append Baku column mapping
        create_table_job_to_change["params"]["template_variables"]["view_aliases"].extend(
            [
                {
                    "name": etl_column_name,
                    "alias": etl_column_name,
                    "description": etl_column_description,
                }
                for etl_column_name, etl_column_description in self.etl_columns.items()
            ]
        )

    def add_new_set_of_versioned_jobs(self) -> None:
        """
        Generate a new pipeline version suffix (YYYYMMDDHHMMSS) and then proceed to version
            all the available jobs
        """
        self.version = self.generate_new_pipeline_version_suffix()

        self.logger.info("Generating schema evolution for new version: %s", self.version)

        self.add_newly_versioned_transform_job()

        self.add_newly_versioned_create_table_job()

        self.add_newly_versioned_import_to_redshift_job()

        self.add_newly_versioned_merge_job()

        self.dump_yaml_pipeline()

    def add_newly_versioned_transform_job(self) -> None:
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

        # Edit the desired param
        output_fields = list(
            itertools.chain(
                [f"row_data.{column_info['column_name']}" for column_info in self.complete_set_of_target_columns],
                ["batch_id"],
            )
        )

        transform_job_to_change["params"]["output"]["fields"] = output_fields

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

    def add_newly_versioned_import_to_redshift_job(self) -> None:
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
                        table_name: {{ database }}_{{ table_name }}_{{ version }}
                        manifest_path: salesforce/{{ pipeline_name }}/import-to-redshift-{{ version }}/manifest
                        source_job_name: transform-raw-to-csv-{{ version }}
                        copy_columns:
                        - every_single_column
                        - batch_id
        """

        # Detect the name of the job whose params we want to slightly edit
        original_import_to_rs_job_name = self.detect_most_recent_version_of_specific_job("import-to-redshift")
        new_import_to_rs_job_name = f"import-to-redshift-{self.version}"

        # We are using a deep copy as otherwise there may interference with the original job
        # Create a new version of the job, based on a copy of the job found in the previous step
        self.pipeline["jobs"][new_import_to_rs_job_name] = copy.deepcopy(
            self.pipeline["jobs"][original_import_to_rs_job_name]
        )

        # To make the code a bit more readable, we store the job's reference in a variable
        new_import_to_rs_job = self.pipeline["jobs"][new_import_to_rs_job_name]

        # Edit the disired params
        new_import_to_rs_job["depends_on"] = [
            f"create-table-{self.version}",
            f"transform-raw-to-csv-{self.version}",
        ]
        new_import_to_rs_job["params"]["schema_name"] = "ods"
        new_import_to_rs_job["params"]["table_name"] = f"{self.table_name}_landing"
        new_import_to_rs_job["params"][
            "manifest_path"
        ] = f"salesforce/{self.pipeline_name}/{new_import_to_rs_job_name}/manifest"
        new_import_to_rs_job["params"]["source_job_name"] = f"transform-raw-to-csv-{self.version}"

        copy_columns = list(
            itertools.chain(
                [column_info["column_name"] for column_info in self.complete_set_of_target_columns],
                ["batch_id"],
            )
        )

        new_import_to_rs_job["params"]["copy_columns"] = copy_columns

        self.logger.info(f"import-to-redshift-{self.version} job created!")

    def pipeline_specific_adjustments(self) -> None:
        """
        Some small adjustments are needed to the existing jobs when we perform schema evolution for Salesforce pipelines.
        In this method we take care of exactly that.
        """

        self.persist_old_parameters_in_new_create_table_job()

        self.update_create_table_column_aliases()

        self.add_newly_versioned_create_view_job()

    @override
    def add_new_columns_to_view(self) -> None:
        """
        Override the add_new_columns_to_view function call, prepares a list of aliases
        and calls the parent function.
        """
        create_table_job_name = self.detect_most_recent_version_of_specific_job("create-table")
        column_mapping = {
            col["name"]: col
            for col in self.pipeline["jobs"][create_table_job_name]["params"]["template_variables"]["view_aliases"]
        }
        new_view_columns = []
        for new_column in self.new_columns:
            new_view_columns.append(column_mapping[new_column]["alias"])

        super().add_new_columns_to_view(new_columns_override=new_view_columns)

    @override
    def reset_original_pipeline_schedule(self) -> None:
        self.logger.warning("Schedule reset disabled for Salesforce pipelines")

    @override
    def extract_and_overwrite_original_schedule(self) -> None:
        self.logger.warning("Schedule adjustement during backfilling disabled for Salesforce pipelines")
