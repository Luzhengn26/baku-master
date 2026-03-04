# Python Standard Library
import copy
import datetime
import hashlib
import re
from abc import ABC, abstractmethod
from functools import cached_property
from logging import Logger
from pathlib import Path

# Third Party Dependencies
import yaml
from jinja2 import Template

# Baku Dependencies
from api.logger import get_logger
from automation.constants import DOC_ETL_COLUMNS, DOC_FILE_NAME
from automation.generators import AbstractDataSource

automation_logger = get_logger("api")


class AbstractPipelineGenerator(ABC):
    """
    Abstract class for every file associated to
        the types of pipelines supported by the automation
    """

    BACKFILLING_FREQUENCY_MINUTES: int
    BACKFILLING_FREQUENCY_HOURS: int

    FREQUENCY_MINUTES: int
    FREQUENCY_HOURS: int

    def __init__(
        self,
        data_source: AbstractDataSource,
        pipeline_owner_email: str | None = None,
        view_schema: str = "public",
        logger: Logger = automation_logger,
    ):
        self.type: str

        self.data_source = data_source
        self.pipeline_owner_email = pipeline_owner_email
        self.view_schema = view_schema
        self.logger = logger
        self.version = None
        self._pipeline = None
        self._original_schedule = None

    # ------------------------------------- Abstract Properties specific to every pipeline generator

    @property
    @abstractmethod
    def pipeline_name(self) -> str:
        """
        Returns the name of the pipeline
        """

    @property
    @abstractmethod
    def pipeline_folder_path(self) -> Path:
        """
        Returns the name of the pipeline
        """

    @property
    @abstractmethod
    def pipeline_yaml_file_path(self) -> Path:
        """
        Returns the path to the pipeline .yaml file
        """

    @property
    @abstractmethod
    def table_file_path(self) -> Path:
        """
        Return the table file name, if needed versioned
        """

    @property
    @abstractmethod
    def view_file_path(self) -> Path:
        """
        Returns the path to the pipeline .sql.jinja2 template for the desired view

        Example:
            "create_public_databasename_tablename_view.sql.jinja2"
        """

    @property
    @abstractmethod
    def table_name(self) -> str:
        """
        Returns the name of the table following the pipeline-specific naming conventions,
            versioned if needed
        """

    @property
    @abstractmethod
    def view_name(self) -> str:
        """
        return f"{self.data_source.database_name}_{self.data_source.table_name}"
        Returns the name of the view following the pipeline-specific naming conventions
        """

    @abstractmethod
    def render_views(self) -> None:
        """
        Renders the views (.sql.jinja2)
        """

    @property
    @abstractmethod
    def most_recent_table_ddl_path(self) -> Path:
        """
        Detect what is the most recent table DDL, and return its path
        """

    # ------------------------------------- Basic methods generic for every pipeline generator

    @property
    def pipeline(self) -> dict:
        if not self._pipeline:
            self._pipeline = self.read_pipeline_yaml_file()
        return self._pipeline

    @pipeline.setter
    def pipeline(self, value: dict) -> None:
        self._pipeline = value

    @property
    def docs_file(self) -> Path:
        """
        Returns the name of the docs.yaml file
        """
        return Path(self.pipeline_folder_path) / DOC_FILE_NAME

    @property
    def etl_columns(self) -> dict[str, str]:
        """
        Get the ETL columns for the audit logs pipeline generator.
        This property is needed to generalize the currently_imported_source_columns method

        Returns:
            dict: dict of etl columns with their descriptions
        """
        return DOC_ETL_COLUMNS

    def generate_crontab_entry(self, frequency_hours: int, frequency_minutes: int):
        """
        According to the desired frequency, generate the associated crontab
        """

        if isinstance(frequency_hours, int) and frequency_hours > 0:
            hours = f"*/{frequency_hours}"
        else:
            hours = "*"

        # The offset allows us to spread the load of our pipelines across time
        # and maybe not necessarily have all of them start at the same time
        offset = int(hashlib.md5(self.pipeline_name.encode("utf-8")).hexdigest(), 16) % frequency_minutes
        minute = f"{offset}-59/{frequency_minutes}"

        return f"{minute} {hours} * * *"

    def read_pipeline_yaml_file(self) -> dict:
        """
        Read the pipeline yaml file and returns the associated dict
        """
        try:
            self.logger.info(f"Reading {self.pipeline_yaml_file_path}")
            with open(self.pipeline_yaml_file_path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f)
        except Exception as exc:
            raise Exception(
                f"Error while reading the pipeline's yaml definition at {self.pipeline_yaml_file_path}"
            ) from exc

    def dump_yaml_pipeline(self):
        """
        Dump pipeline definition effecively replacing the current pipeline yaml file using our YamlDumper.

        Params:
            pipeline_path (str): Absolute path to the pipeline
            pipeline (dict): Decoded pipeline yaml definition to Python dict
        """

        try:
            self.logger.info(f"Writing pipeline yaml file at: {self.pipeline_yaml_file_path}")
            with open(self.pipeline_yaml_file_path, "w", encoding="utf-8") as yaml_file:
                yaml.dump(self.pipeline, yaml_file, sort_keys=False)

        except Exception as exc:
            raise Exception("Error during peristing pipeline's yaml definition") from exc

        self.logger.info("Pipeline dumped at %s!", self.pipeline_yaml_file_path)

    def pipeline_exists(self) -> bool:
        """
        Checks if the pipeline already exists

        Returns:
            bool: True if the pipeline has already been defined, False otherwise
        """
        self.logger.info(
            f"Pipeline {self.pipeline_name} does {'' if self.pipeline_yaml_file_path.exists() else 'not '}exist"
        )
        return self.pipeline_yaml_file_path.exists()

    def render_template(self, jinja_template_path: Path, output_file_path: Path, **kwargs):
        """
        Render the template provided according to the parameters provided,
            and output it in the specified path
        """
        with open(jinja_template_path, encoding="utf-8") as template_file:
            template = Template(template_file.read())

        output = template.render(kwargs)

        with open(output_file_path, "w", encoding="utf-8") as output_file:
            output_file.write(output)
            if not output.endswith("\n"):
                output_file.write("\n")

    def create_pipeline_folder(self):
        """
        Create, if it does not exist, the folder for the pipeline.
        Parents = True -> the base pipeline has to create the service folder (parent folder) as well
        """
        self.pipeline_folder_path.mkdir(parents=True, exist_ok=True)
        self.logger.info(f"Created {self.pipeline_folder_path}")

    # ------------------------------------- Abstract methods specific to every pipeline generator
    @abstractmethod
    def render_table(self) -> None:
        """
        Renders the table (.sql.jinja2)
        """

    @abstractmethod
    def render_pipeline(self) -> None:
        """
        Renders the pipelines (.yaml)
        """

    @abstractmethod
    def render_docs(self) -> None:
        """
        Renders the docs (docs.yaml)
        """

    @abstractmethod
    def source_exists(self) -> bool:
        """
        Checks wether the requested object exists in the data source.
            Returns True if it exists, False otherwise
        """

    # ------------------------------------- Set of methods key to the schema evolution
    def schema_has_changed(self) -> bool:
        """
        First we need to make sure that the object exists, then:
        We consider the schema to be changed if the given source happens to have new columns.
        Baku knows how to deal with dropped columns, so that does not justify performing schema evolution
        """
        if not self.source_exists():
            return False
        return bool(self.new_columns)

    @property
    def original_schedule(self) -> str:
        if not self._original_schedule:
            raise ValueError("'original_schedule' has not been initialized. Call 'extract_original_schedule' first!")
        return self._original_schedule

    def extract_and_overwrite_original_schedule(self) -> None:

        try:
            self._original_schedule = self.pipeline["schedule"]
        except Exception as ex:
            raise Exception(
                f"Could not find schedule for pipeline {self.pipeline_name} at {self.pipeline_yaml_file_path}!"
            ) from ex

        self.pipeline["schedule"] = self.generate_crontab_entry(
            frequency_minutes=self.BACKFILLING_FREQUENCY_MINUTES, frequency_hours=self.BACKFILLING_FREQUENCY_HOURS
        )
        self.logger.info(f"New schedule for the pipeline is {self.pipeline['schedule']}")

    def reset_original_pipeline_schedule(self) -> None:
        self.pipeline["schedule"] = self._original_schedule

    def generate_new_pipeline_version_suffix(self) -> str:
        return datetime.datetime.now().strftime("%Y%m%d%H%M%S")

    @property
    @abstractmethod
    def metadata_columns(self) -> list:
        """
        Get the metadata columns for the given pipeline generator.
        This property is needed to generalize the currently_imported_source_columns method

        Returns:
            list: list of metadata columns
        """

    @cached_property
    def currently_imported_source_columns(self) -> list:
        """
        Derive from the most recent import-to-redshift job what are the columns
            that are currently being extracted from the live instance, ignoring the metadata columns

        Returns:
            currently_imported_source_columns (list): A list containing every column defined in the pipeline
        """
        most_recent_import_job = self.detect_most_recent_version_of_specific_job("import-to-redshift")
        try:
            imported_columns = self.pipeline["jobs"][most_recent_import_job]["params"]["copy_columns"]
        except KeyError as exception:
            raise KeyError(
                f"Could not find any copy_columns, check that the pipeline follows the {self.type} pipeline templates"
            ) from exception

        return [imported_column for imported_column in imported_columns if imported_column not in self.metadata_columns]

    @cached_property
    def new_columns(self) -> list:
        """
        Columns present in the data source that have not yet been transformed by our pipeline
        """
        # Check if there are new columns, as otherwise this process becomes redundant
        source_column_names = [column_data["column_name"] for column_data in self.data_source.get_columns()]
        new_columns = [
            source_column_name
            for source_column_name in source_column_names
            if source_column_name not in self.currently_imported_source_columns
            and source_column_name not in self.metadata_columns
        ]
        if new_columns:
            self.logger.info(f"New columns found: {', '.join(new_columns)}")
        else:
            self.logger.info("No new columns found")
        return new_columns

    @cached_property
    def dropped_columns(self) -> list:
        """
        Columns that are present in our pipeline but that have been dropped in the data source.
        We need to keep track of them in order for us not to break downstream queries/models
            and let Baku take care of the missing data (by populating it with NULL values)
        """
        source_column_names = [column_data["column_name"] for column_data in self.data_source.get_columns()]
        dropped_columns = [
            currently_imported_source_column
            for currently_imported_source_column in self.currently_imported_source_columns
            if currently_imported_source_column not in source_column_names
        ]
        if dropped_columns:
            self.logger.info(f"Dropped columns found: {', '.join(dropped_columns)}")
        else:
            self.logger.info("No dropped columns found")
        return dropped_columns

    @cached_property
    @abstractmethod
    def complete_set_of_target_columns(self) -> list[dict[str, str | int]]:
        """
        Get the complete list of columns that should be included in the pipeline.
        This is different from the list of source columns,
            as if we happen to have some dropped columns in the source,
            we should keep on including them in our pipeline.
        It's not up to us to drop column(s) in dowstream objects

        General playbook:
        If we have dropped column:
        - Get the latest table DDL
        - Append to the new columns to the currently transformed ones
        - Find in the latest table DDL the datatype of the dropped column and enrich the columns data with it
        - Reformat the columns (with the indent and all that sharade)
        """

    def include_dropped_columns(self) -> list[dict[str, str | int]]:
        """
        Following the order of the currently_imported_source_columns, create an list of dictionaries
            containing te source column information

        Returns:
            ordered_columns list[dict[str, Any]]: [{
                                    "column_name": column_name,
                                    "column_type": colum_type,
                                    "column_default": default_value,
                                    "column_indent": column_indent,
                                    },
                                    ...,
                                    ]
        """
        ordered_columns = []

        # We want to keep the imported columns order, so we iterate over this list (self.currently_imported_source_columns)
        for currently_imported_column in self.currently_imported_source_columns:
            # If the currently_imported_column has been dropped from the data source, then we add the necessary information
            #   based on the current state of the world
            if currently_imported_column in self.dropped_columns:
                ordered_columns.append(
                    {
                        "column_name": currently_imported_column,
                        "column_type": None,
                        "column_default": None,
                        "column_indent": None,
                    }
                )
            else:
                # Otherwise, if the currenlty imported column figures among the source columns, we store its extracted data
                for imported_column_data in self.data_source.get_columns():
                    if imported_column_data["column_name"] == currently_imported_column:
                        ordered_columns.append(imported_column_data)

        # Then add the data regarding the new columns
        for new_column in self.new_columns:
            for new_column_data in self.data_source.get_columns():
                if new_column_data["column_name"] == new_column:
                    ordered_columns.append(new_column_data)

        return ordered_columns

    def add_dropped_columns_datatypes(self, columns_data: list[dict[str, str | int]]) -> list[dict[str, str | int]]:
        """
        To the existing column data, add the datatype of the columns that have previously been dropped

        Params:
            pipeline (dict): Decoded pipeline yaml definition to Python dict
            columns list(dict): A list of dictionaries with attributes for each column
            new_columns (list): A list containing any eventual new columns
        Returns:
            columns_data list[dict[str, str | int]]: A list of dictionaries containing every column, old and new as follows
            [{
            "column_name": column_name,
            "column_type": colum_type,
            "column_default": default_value,
            "column_indent": column_indent,
            },
            ...,
            ]
        """
        with open(self.most_recent_table_ddl_path, encoding="utf-8") as file:
            table_ddl = [line.strip() for line in file]

        for ordered_column in columns_data:
            if ordered_column["column_name"] not in self.dropped_columns:
                continue

            for table_ddl_line in table_ddl:
                # Check if the line is not empty and only then if the first word matches the column name
                if table_ddl_line.split() and table_ddl_line.split()[0] == ordered_column["column_name"]:
                    column_type = table_ddl_line.removeprefix(ordered_column["column_name"]).strip().rstrip(",")

                    if "DEFAULT" in column_type:
                        ordered_column["column_default"] = column_type.split("DEFAULT")[-1].strip()
                        column_type = column_type.split("DEFAULT")[0].strip()

                    ordered_column["column_type"] = column_type

        return columns_data

    @abstractmethod
    def add_new_set_of_versioned_jobs(self) -> None:
        """
        Generate a new pipeline version suffix (YYYYMMDDHHMMSS) and then proceed to version
            all the available jobs.
        Versioning methods implemented in the abstract parent class:
            - add_newly_versioned_create_table_job
            - add_newly_versioned_merge_job
        """

    def detect_most_recent_version_of_specific_job(self, job_name_prefix: str) -> str:
        """
        Detects and return the old version of the specified job from the pipeline definition.

        Example:
        {
            "name": "Unit_Test_Pipeline",
            "jobs": {
                "extract-from-postgresql": {
                    "job_type": "ExtractFromPostgresql",
                    },
                },
                "transform-raw-to-csv-202201010000": {
                    "job_type": "TransformRawFileJob",
                    },
                },
                "transform-raw-to-csv-202212312359": {
                    "job_type": "TransformRawFileJob",
                    },
                },
            },
        }

        And detecting that "transform-raw-to-csv-202201010000" is the old version
        of a "transform-raw-to-csv" type-of-job

        Params:
            pipeline (dict): Decoded pipeline yaml definition to Python dict
            job_name_prefix (str): Prefix of the job_name whose old version we want to detect

        Returns:
            most_recent_version_job_name (str): Name of the old version of the specified job
        """
        relevant_jobs = [job for job in self.pipeline["jobs"] if job.startswith(job_name_prefix)]

        if len(relevant_jobs) == 0:
            raise ValueError(f"No jobs found starting with {job_name_prefix} in {self.pipeline_name}")

        return sorted(relevant_jobs)[-1]

    def detect_previous_version_of_specific_job(self, job_name_prefix: str, expect_min_two_jobs: bool = True) -> str:
        """
        Utility method that allows us to get the name of the previous version of a specific job,
            which by definition is not the latest

        Args:
            job_name_prefix (str): the type of job that we are looking for
            expect_min_two_jobs (bool, optional): If we expect to find at least two jobs of the specified type. Defaults to True.

        Raises:
            ValueError: if no jobs with such prefix exists in the pipeline
            ValueError: if we expect at least two jobs with the same prefix, and there are not at least two

        Returns:
            The name of the previous version of a specific job
        """
        relevant_jobs = [job for job in self.pipeline["jobs"] if job.startswith(job_name_prefix)]

        if not relevant_jobs:
            raise ValueError(f"No jobs found that start with {job_name_prefix}")

        if expect_min_two_jobs:
            # Raise an exception if we expect at least two jobs but we don't get them
            if len(relevant_jobs) < 2:
                raise ValueError(
                    f"Expecting at least 2 jobs starting with {job_name_prefix}\nDetected {len(relevant_jobs)}"
                )
        else:
            return relevant_jobs[-1]

        return sorted(relevant_jobs)[-2]

    def get_outdated_jinja_files(self) -> list:
        """
        Detect outdated jinja2 file(s) in the provided pipeline_folder_path.

        Logic:
        - Get all the .jinja2 files that are in the pipeline's folder that end with "_table.sql.jinja2"
        - Remove from said list the current table DDL file
        - Return all the rest, which will be outdated files

        Example:
        jinja_in_pipeline_folder = ['create_database_table_202201010001_table.sql.jinja2',  #Jan 01 2022
                                    'create_database_table_202212312359_table.sql.¡jinja2', #Dec 31 2022
                                    'create_database_table_table.sql.jinja2']              #Unversioned, hence even older

        Once we save the current table DDL, we are free to remove any other one(s) that are left
            in the relevant folder

        Disclaimer:
        But Lorenzo, you should not expect more than two files!
        Well, actually there can be cases of schema evolution implementation that may have forgotten
            to remove the outdated file. This minor extra mile takes care of that case.

        Returns:
            table_ddls_in_pipeline_folder (list): List of outdated jinja2 templates in the relevant pipeline_folder_path
        """
        table_ddls_in_pipeline_folder = [
            jinja_filename.name for jinja_filename in Path(self.pipeline_folder_path).glob("*_table.sql.jinja2")
        ]

        if len(table_ddls_in_pipeline_folder) == 1:
            raise ValueError(
                f"Only one jinja2 script has been found in\n{self.pipeline_folder_path}.\nExpected at least two"
            )

        table_ddls_in_pipeline_folder.remove(self.table_file_path.name)

        return table_ddls_in_pipeline_folder

    def remove_outdated_jinja_templates(self) -> None:
        for outdated_jinja_file in self.get_outdated_jinja_files():
            Path(self.pipeline_folder_path, outdated_jinja_file).unlink()
            self.logger.info(f"{outdated_jinja_file} removed")

    def add_newly_versioned_create_table_job(self):
        """
        Creates a newly versioned create-table job that takes care of updating exclusively
            the desired parameters, while keeping the remainig ones as they are

        This method:
            - versions the create-table job
            - defines the sql_template_paths to be just the one related to the new table DDL
            - defines the table_schema and the table_name to be consistent to the new version
            - removes the view_schema and the view_name as for the time being are not necessary

        #TODO in a future PR we need to sync the n26-csv-extracts create-table job names as they are all over the place
        """

        # Detect the name of the job whose params we want to slightly edit
        create_table_job_name = self.detect_most_recent_version_of_specific_job("create-table")

        # Create a new version of the job, based on a copy of the job found in the previous step
        # We are using a deep copy as otherwise there may interference with the original job
        self.pipeline["jobs"][f"create-table-{self.version}"] = copy.deepcopy(
            self.pipeline["jobs"][create_table_job_name]
        )

        # To make the code a bit more readable
        create_table_job_to_change = self.pipeline["jobs"][f"create-table-{self.version}"]

        # Remove the params related to the creation of the current state view, we don't need that now
        create_table_job_to_change["params"]["template_variables"].pop("view_schema", None)
        create_table_job_to_change["params"]["template_variables"].pop("view_name", None)

        # Edit the desired params
        create_table_job_to_change["params"]["sql_template_paths"] = [self.table_file_path.name]

        create_table_job_to_change["params"]["template_variables"]["table_schema"] = "ods"
        create_table_job_to_change["params"]["template_variables"]["table_name"] = self.table_name

        self.logger.info(f"create-table-{self.version} job created!")

    def pipeline_has_merge_job(self) -> bool:
        return any([job for job in self.pipeline["jobs"] if job.startswith("merge")])

    def add_newly_versioned_merge_job(self):
        """
        Creates a newly versioned merge job that takes care of updating exclusively
            the table_name and eventually the source primary keys, while keeping everything as is

        Returns:
            pipeline (dict): Decoded pipeline yaml definition to Python dict
                                enriched with an additional merge-and-potentially-archive job

        Parameters to change:
            merge-and-potentially-archive-{{ version }}:
                depends_on:
                - import-to-redshift-{{version}}
                params:
                    template_variables:
                        table_name: newly_versioned_table_name
                        primary_keys:
                        - list
                        - of
                        - primary
                        - keys
        """
        # Detect the name of the job whose params we want to slightly edit
        merge_job_name = self.detect_most_recent_version_of_specific_job("merge")

        # Create a new version of the job, based on a copy of the job found in the previous step
        # We are using a deep copy as otherwise there may interference with the original job
        self.pipeline["jobs"][f"merge-and-potentially-archive-{self.version}"] = copy.deepcopy(
            self.pipeline["jobs"][merge_job_name]
        )

        # To make the code a bit more readable
        merge_and_archive_job_to_change = self.pipeline["jobs"][f"merge-and-potentially-archive-{self.version}"]

        # Edit the desired param
        merge_and_archive_job_to_change["depends_on"] = [f"import-to-redshift-{self.version}"]
        merge_and_archive_job_to_change["params"]["template_variables"]["table_name"] = self.table_name
        merge_and_archive_job_to_change["params"]["template_variables"][
            "primary_keys"
        ] = self.data_source.get_primary_key_columns()

        self.logger.info(f"merge-and-potentially-archive-{self.version} job created!")

    def add_new_columns_to_view(self, new_columns_override: list[str] | None = None) -> None:  # noqa: C901
        """
        Add the new columns to the relevant view's DDL.
        This method is arguably not the prettiest, but since we are dealing with some raw text files, we gotta make do.
        So, what happens here?
        1. We read the view DDL
        2. Deal with a potentially randomically placed etl_updated (as it has to be the last column in the DDL)
        3. Figure out where the FROM statement is
        4. Append the new column(s) and the etl_updated right before the FROM statement
        5. Write to file

        Params:
            new_columns_override (list[str] | None): If provided, this will override the default new_columns
                that are derived from the data source.
                This is useful for Salesforce when we're dealing with column aliases in the public view instead of the actual column names.
        """

        new_columns = new_columns_override or self.new_columns

        self.logger.info(f"Updating the view(s) DDL at {self.view_file_path}")

        # 1. We read the view DDL
        try:
            with open(self.view_file_path, encoding="utf-8") as file:
                lines = [line.rstrip() for line in file]
        except FileNotFoundError:
            self.logger.info(
                f"The expected view {self.view_file_path} does not exist, therefore could not add new columns to it"
            )
            return
        except Exception as ex:
            raise Exception(
                f"An unexpected error occurred, like I have no idea, here's the error, good luck: {ex}"
            ) from ex

        etl_updated_line = -1
        from_keyword_line = -1

        for line_number, line in enumerate(lines):
            # 2. Deal with a potentially randomically placed etl_updated (as it has to be the last column in the DDL)
            if "etl_updated" == line.replace(",", "").strip().lower():
                etl_updated_line = line_number
                self.logger.debug(f"etl_updated found on {line_number}")
            # 3. Figure out where the FROM statement is
            if set(["from", self.view_name]).issubset([x.strip().lower() for x in re.findall(r"[\w']+", line)]):
                from_keyword_line = line_number
                self.logger.debug(f"FROM statement found on {line_number}")
                break

        if from_keyword_line < 0:
            raise RuntimeError(
                f"Could not find the 'FROM' statement, please check the content of {self.view_file_path}"
            )

        formatted_columns = [f"{4 * ' '}--{column_name}," for column_name in new_columns]
        # The -1 stems from the happy scenario in which we have the etl_updated in the right place
        insert_formatted_columns_at_index = from_keyword_line - 1

        # If etl_updated is not the last column in the SELECT statement
        if etl_updated_line != from_keyword_line - 1:
            lines[from_keyword_line - 1] += ","
            # We append it among the various columns that we want to add
            formatted_columns.append(f"{4 * ' '}etl_updated")
            # We do not have etl_updated at the right place, so let's adjust the index
            insert_formatted_columns_at_index += 1

        # 4. Append the new column(s) and the etl_updated right before the FROM statement
        lines[insert_formatted_columns_at_index:insert_formatted_columns_at_index] = formatted_columns

        # If etl_updated is randomly placed in the SELECT statement, we remove it
        if etl_updated_line != -1 and etl_updated_line != from_keyword_line - 1:
            del lines[etl_updated_line]

        # 5. Write to file
        try:
            with open(self.view_file_path, "w", encoding="utf-8") as f:
                for line in lines:
                    f.write(f"{line}\n")
        except Exception as ex:
            raise Exception(
                f"An unexpected error occurred, couldn't write {self.view_schema} to {self.view_file_path}: {ex}"
            ) from ex

        self.logger.info(f"{self.view_file_path.name} view DDL updated, added: {', '.join(self.new_columns)}")

    @abstractmethod
    def pipeline_specific_adjustments(self) -> None:
        """
        When we perform schema evolution we need to persist the various custom attributes that are stored in our pipelines.
        For this reason we should avoid using templating and just base the replacement of the various jobs on the
            existing jobs.
        """

    def persist_old_parameters_in_new_create_table_job(self):
        """
        Persist the various parameters contained in the old create-table job
            knowing that the only relevant thing that we have added
            in the first phase of the schema evolution process is:
            - the table DDL
            - the newly versioned table name
        """

        previous_create_table_job = self.detect_previous_version_of_specific_job("create-table")
        latest_create_table_job = self.detect_most_recent_version_of_specific_job("create-table")

        # Remove from the old version of the create-table job every outdated_jinja_files, and append the latest table DDL
        relevant_sql_template_paths = [
            sql_template_path
            for sql_template_path in self.pipeline["jobs"][previous_create_table_job]["params"]["sql_template_paths"]
            if sql_template_path not in self.get_outdated_jinja_files()
        ]

        relevant_sql_template_paths.append(self.table_file_path.name)

        # Overwrite the content of the new create-table job with the content of the old create-table job
        # to persist the various parameters
        self.pipeline["jobs"][latest_create_table_job] = copy.deepcopy(self.pipeline["jobs"][previous_create_table_job])
        self.pipeline["jobs"][latest_create_table_job]["params"]["sql_template_paths"] = relevant_sql_template_paths
        self.pipeline["jobs"][latest_create_table_job]["params"]["template_variables"]["table_name"] = self.table_name

        self.logger.info(f"{latest_create_table_job} job adjusted!")

    def remove_old_set_of_jobs(self):
        """
        If we create a new version of a job, this means that the old one should be dropped.

        For every category of newly versioned job we can expect to find at least one non-versioned job.
        For this reason, we need to iterate over the latest set of jobs,
            and for each category of such, we need to remove the ones that are not the latest.

        This approach has the benefit of ignoring the jobs that do not require versioning, such as the extract job
            in salesforce pipelines.
        """
        # Get the latest set of jobs
        latest_jobs = [job_name for job_name in self.pipeline["jobs"] if job_name.endswith(self.version)]

        for latest_job in latest_jobs:

            outddated_job_names_for_given_category = [
                job_name
                for job_name in self.pipeline["jobs"]
                if job_name.startswith(latest_job.removesuffix(f"-{self.version}")) and job_name != latest_job
            ]

            for outddated_job_name_for_given_category in outddated_job_names_for_given_category:
                del self.pipeline["jobs"][outddated_job_name_for_given_category]
                self.logger.info(f"{outddated_job_name_for_given_category} removed")

            # Remove the max_file_age_days parameter after versioning completes to restore optimal
            # query performance. During versioning, this was set to 9999 to process all historical
            # data. Now that versioning is complete and old jobs are removed, we want the job to
            # revert to its default value (30 days) which provides better catalog query performance
            # by limiting the data scanned.
            if self.pipeline["jobs"][latest_job].get("params", {}).get("max_file_age_days") is not None:
                del self.pipeline["jobs"][latest_job]["params"]["max_file_age_days"]
                self.logger.info(
                    f"max_file_age_days parameter removed from {latest_job} to restore default catalog filtering"
                )

    def add_newly_versioned_create_view_job(self):
        """
        If the given pipeline has a public/private view, then we proceed to create a corresponding versioned job.
        If the job did not exist in the first place (for some odd reason), we create it using a basic standard template.
        """
        if not self.view_file_path.exists():
            return

        # If we do not have an existing create-public/private-view job, we create the default one
        if not [job for job in self.pipeline["jobs"] if job.startswith(f"create-{self.view_schema}-view")]:
            self.pipeline["jobs"][f"create-{self.view_schema}-view-{self.version}"] = {
                "depends_on": [f"create-table-{self.version}"],
                "database": {"service_name": "redshift_dwh"},
                "job_type": "RunSqlJob",
                "params": {
                    "sql_template_paths": [self.view_file_path.name],
                    "run_mode": "on-change",
                },
            }

        # Otherwise we use the previous one as a template and edit exclusively the relevant parameters
        else:
            previous_create_view_view_job = self.detect_most_recent_version_of_specific_job(
                f"create-{self.view_schema}-view"
            )

            self.pipeline["jobs"][f"create-{self.view_schema}-view-{self.version}"] = copy.deepcopy(
                self.pipeline["jobs"][previous_create_view_view_job]
            )
            self.pipeline["jobs"][f"create-{self.view_schema}-view-{self.version}"]["depends_on"] = [
                f"create-table-{self.version}"
            ]

        self.logger.info(f"create-{self.view_schema}-view job added!")

    def add_new_columns_to_docs(self):
        """
        Add the new columns to the docs.yaml file
        """
        try:
            with open(self.docs_file, "r", encoding="utf-8") as docs_file:
                docs_dict = yaml.safe_load(docs_file)
        except FileNotFoundError:
            self.logger.warning(f"Could not read the docs file at {self.docs_file}. Creating a new docs file instead.")
            self.render_docs()
            return

        for column_info in self.complete_set_of_target_columns:
            if column_info["column_name"] in self.new_columns:
                docs_dict["columns"].insert(
                    -len(self.etl_columns),
                    {
                        "name": column_info["column_name"],
                        "description": column_info.get("description", ""),
                    },
                )

        with open(self.docs_file, "w", encoding="utf-8") as docs_file:
            yaml.dump(docs_dict, docs_file, sort_keys=False)
