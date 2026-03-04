# Python Standard Library
import os

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import validator
from baku.pipeline import Pipeline
from baku.utils.yaml import parse_yaml

TEMPLATE_PATH = "templates"
SQL_FILE = "some_queries.sql.jinja2"


valid_pipeline = f"""
name: Test_Pipeline
tags:
  - Import
  - S3
description: Test pipeline used for schema validation
regions:
  - fra

jobs:
  valid-job-name:
    job_type: RunSqlJob
    depends_on: []
    database:
      service_name: redshift_dwh
    params:
      run_mode: always
      sql_template_paths:
        - {TEMPLATE_PATH}/{SQL_FILE}
        - {TEMPLATE_PATH}/{SQL_FILE}
      template_variables:
        batch_table: sf_account_export_cmd_lr
        table_name: sf_account_export_misc
        table_owner: data_admin

  valid-job-name-2:
    job_type: CopyFileToRedshiftJob
    depends_on: [valid-job-name]
    source:
      type: service
      service_name: baku_s3
    destination:
      service_name: redshift_dwh
    params:
      schema_name: etl_reporting
      table_name: test_table
      manifest_path: import/Pipeline_Name/import-files-to-redshift/manifest
      source_pipeline_name: Pipeline_Name
      source_job_name: valid-job-name
      max_files_per_batch: 100
      max_records_per_batch: 1000000
      copy_args:
        - MANIFEST
        - STATUPDATE ON
        - COMPUPDATE OFF
        - EMPTYASNULL
        - FILLRECORD
        - TIMEFORMAT AS 'auto'
      copy_columns:
        - col_1
        - col_2
      input:
        format: csv
        delimiter: ","
        quotechar: '"'
        nullchar: "\\\\N"
        header: true
        encoding: UTF8
        compression: GZIP
"""


invalid_pipeline = """
name: InVaLiD_Pipeline_NAME!!!!!!11
tags:
  - Import
  - S3
description: Test pipeline used for schema validation
regions:
  - fra

jobs:
  InVaLid_Job-name:
    job_type: RunSqlJob
    depends_on: []
    database:
      service_name: redshift_dwh
    params:
      run_mode: always
      sql_template_paths:
        # .txt file isn't a jinja2/sql file (also let's see if comments break it)
        - pipelines/dwh-to-sf-export/account/templates/eu/collect_misc_data.txt
      template_variables:
        batch_table: sf_account_export_cmd_lr
        table_name: sf_account_export_misc
        table_owner: data_admin
"""


valid_sf_pipeline = f"""
name: &name DWH_To_Salesforce_Account_Export_EU
tags:
  - Export
  - Salesforce
description: Collect user data and export to the Salesforce "Account" object.
allow_parallel_pipelines: false
pipeline_lock_time_minutes: 90
regions:
  - fra

jobs:
  export-to-salesforce:
    job_type: ExportToSalesforceJob
    depends_on: []
    source:
      type: service
      service_name: redshift_dwh
    destination:
      type: service
      service_name: salesforce
    params:
      salesforce_object: Account
      external_id_field_name: UserID__c
      timeout: 3600
      polling_interval: 3
      upload_query:
        template_file: {TEMPLATE_PATH}/{SQL_FILE}
        template_variables:
          export_table: sf_account_export

"""


valid_rdb_to_kvs_pipeline = f"""
name: Export_To_Some_Cache
description: Export data
regions:
  - fra

jobs:
  export-to-some-cache:
    job_type: RdbToKvsExportJob
    depends_on: []
    source:
      type: service
      service_name: redshift_dwh
    destination:
      type: service
      service_name: redis_cache
    params:
      export_data_query_filename: {TEMPLATE_PATH}/{SQL_FILE}
      account_key_prefix: 'mhtm:account:'
      max_updated_key: 'mhtm:max:updated'
"""

valid_redshift_export_pipeline = f"""
name: Export_To_File
description: Export data
regions:
  - fra

jobs:
  export-data:
    job_type: RedshiftToFileExportJob
    depends_on: []
    source:
      type: service
      service_name: redshift_dwh
    destination:
      type: service
      service_name: baku_s3
    archive:
      type: service
      service_name: baku_s3
    params:
      query:
        template: {TEMPLATE_PATH}/{SQL_FILE}
        variables:
          table_name: data_audit_logs
      data_level: level_3
      upload_path: audit/baku_redshift_data/%Y/%m/%d/logs_%f.json
      format:
        type: JSON
"""


@pytest.fixture
def base_pipeline_schema():
    """
    for this POC we just refer to Pipeline.schema. ideally unit tests would craft their own stub
    schema.

    ideally we would supply a command-line entrypoint (something like `baku generate_schema`) that
    generates this central schema as a JSON file, and keep this file in version control
    (remember that the source of truth for the job schema themselves will be the `schema`
    attribute that is defined in each JobInterface implementation).
    """
    return Pipeline.schema


@pytest.mark.parametrize(
    "pipeline_yaml,expected",
    [(valid_pipeline, True), (invalid_pipeline, False)],
)
def test_is_valid(pipeline_yaml, expected, base_pipeline_schema):
    assert validator.is_valid_yaml_string(pipeline_yaml, base_pipeline_schema) == expected


@pytest.mark.parametrize(
    "pipeline_yaml,expected_errors",
    [
        (valid_pipeline, []),
        (
            invalid_pipeline,
            [
                "$.jobs: InVaLid_Job-name is not a valid kebab-case job name (regex pattern: '^([a-z][a-z0-9]*)(-[a-z0-9]+)*$'",  # noqa: B950
                "$.jobs.InVaLid_Job-name.params.sql_template_paths.[0]: pipelines/dwh-to-sf-export/account/templates/eu/collect_misc_data.txt is not a valid URI / *.sql.jinja2 / *.sql file",  # noqa: B950
                "$.name: InVaLiD_Pipeline_NAME!!!!!!11 is not a valid Upper_Snake_Case pipeline-name (regex pattern: '^([A-Z][a-z0-9]*|[A-Z0-9]*)(_[A-Z][a-z0-9]*|_[A-Z0-9]*)*$'",  # noqa: B950
            ],
        ),
    ],
)
def test_validate(pipeline_yaml, expected_errors, base_pipeline_schema):
    errors = validator.validate_yaml_string(pipeline_yaml, base_pipeline_schema)
    assert set(errors) == set(expected_errors)


@pytest.mark.parametrize(
    "pipeline_yaml,expected_success,expected_failed",
    [
        (valid_pipeline, 0, 2),
        (valid_sf_pipeline, 0, 1),
        (valid_rdb_to_kvs_pipeline, 0, 1),
        (valid_redshift_export_pipeline, 0, 1),
    ],
)
def test_salesforce_export_job_schema_validation(
    pipeline_yaml, expected_success, expected_failed, tmpdir, base_pipeline_schema
):
    """Test if salesforce export job validation works."""

    # write the file
    pipeline_file = tmpdir.join("pipeline.yaml")
    pipeline_file.write(pipeline_yaml)
    assert pipeline_file.read() == pipeline_yaml

    # create file with tmpdir fixture to check validation passes
    jinja_template = tmpdir.mkdir(TEMPLATE_PATH).join(SQL_FILE)
    SQL = "SELECT 1;"
    jinja_template.write(SQL)
    assert jinja_template.read() == SQL

    file_path = os.path.abspath(pipeline_file)
    file_content = parse_yaml(file_path)

    validation_errors = validator.validate_yaml_file(file_content, base_pipeline_schema)
    assert len(validation_errors) == expected_success
