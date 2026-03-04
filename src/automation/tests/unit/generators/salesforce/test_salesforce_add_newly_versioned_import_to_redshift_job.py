# Python Standard Library
from unittest.mock import PropertyMock, patch

# Baku Dependencies
from automation.generators.salesforce.salesforce_data_source import SalesforceDataSource
from automation.generators.salesforce.salesforce_pipeline_generator import SalesforcePipelineGenerator


@patch(
    "automation.generators.salesforce.salesforce_pipeline_generator.SalesforcePipelineGenerator.complete_set_of_target_columns",
    new_callable=PropertyMock,
)
def test_salesforce_add_newly_versioned_import_to_redshift_job(
    mocked_complete_set_of_target_columns, salesforce_generator_unit_test_pipeline
):
    expected_create_table_job = {
        "job_type": "CopyFileToRedshiftJob",
        "depends_on": ["create-table-20251231235959", "transform-raw-to-csv-20251231235959"],
        "source": {"type": "service", "service_name": "baku_s3_streams"},
        "destination": {"service_name": "redshift_dwh"},
        "params": {
            "schema_name": "ods",
            "table_name": "salesforce_test_table_20251231235959_landing",
            "manifest_path": "salesforce/Salesforce_Test_Table/import-to-redshift-20251231235959/manifest",
            "source_pipeline_name": "Salesforce_Eventlogfile",
            "source_job_name": "transform-raw-to-csv-20251231235959",
            "max_files_per_batch": 5000,
            "max_records_per_batch": 20000000,
            "data_quality_checks": {"source_count_check": {"on_failure": "warning"}},
            "copy_args": [
                "MANIFEST",
                "STATUPDATE ON",
                "COMPUPDATE OFF",
                "EMPTYASNULL",
                "FILLRECORD",
                "DATEFORMAT AS 'auto'",
                "TIMEFORMAT 'YYYY-MM-DDTHH:MI:SS'",
                "TRUNCATECOLUMNS",
            ],
            "copy_columns": ["column__A", "batch_id"],
            "input": {
                "format": "csv",
                "delimiter": "\\t",
                "quotechar": '"',
                "nullchar": "\\\\N",
                "header": True,
                "encoding": "UTF8",
                "compression": "GZIP",
            },
        },
    }

    mocked_complete_set_of_target_columns.return_value = [
        {
            "column_name": "column__A",
            "column_alias": "column_a",
            "column_type": "INT",
            "source_column_type": "xsd:int",
            "column_default": None,
            "column_indent": 42,
        },
    ]

    salesforce_pipeline_generator = SalesforcePipelineGenerator(
        data_source=SalesforceDataSource(table_name="test_table"),
    )

    salesforce_pipeline_generator.pipeline = salesforce_generator_unit_test_pipeline
    salesforce_pipeline_generator.version = "20251231235959"

    salesforce_pipeline_generator.add_newly_versioned_import_to_redshift_job()

    assert (
        salesforce_pipeline_generator.pipeline["jobs"]["import-to-redshift-20251231235959"] == expected_create_table_job
    )
