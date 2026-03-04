# Python Standard Library
from unittest.mock import PropertyMock, patch

# Baku Dependencies
from automation.generators.salesforce.salesforce_data_source import SalesforceDataSource
from automation.generators.salesforce.salesforce_pipeline_generator import SalesforcePipelineGenerator


@patch(
    "automation.generators.salesforce.salesforce_pipeline_generator.SalesforcePipelineGenerator.complete_set_of_target_columns",
    new_callable=PropertyMock,
)
def test_salesforce_add_newly_versioned_transform_job(
    mocked_complete_set_of_target_columns, salesforce_generator_unit_test_pipeline
):
    expected_transform_job = {
        "job_type": "TransformRawFileJob",
        "depends_on": ["extract-salesforce-table"],
        "source": {"type": "service", "service_name": "baku_s3_streams"},
        "destination": {"type": "service", "service_name": "baku_s3_streams"},
        "params": {
            "source_pipeline_name": "Salesforce_Eventlogfile",
            "source_job_name": ["extract-salesforce-table"],
            "source_schema": "rdbms",
            "destination_schema": "rdbms",
            "max_files_per_batch": 500,
            "max_records_per_batch": 10000000,
            "max_file_age_days": 9999,
            "data_level": "level_3",
            "input": {
                "header": True,
                "source_type": "rdbms",
                "format": "csv",
                "delimiter": "\t",
                "nullchar": "\\N",
                "fields": ["row_data", "batch_id"],
            },
            "output": {
                "format": "csv",
                "fields": ["row_data.column__A", "batch_id"],
                "delimiter": "\t",
                "quotechar": '"',
                "quoting": 0,
                "header": True,
                "encoding": "utf8",
                "compression": "gzip",
                "nullchar": "\\N",
            },
        },
    }

    salesforce_pipeline_generator = SalesforcePipelineGenerator(
        data_source=SalesforceDataSource(table_name="test_table"),
    )

    mocked_complete_set_of_target_columns.return_value = [
        {
            "column_name": "column__A",
            "column_alias": "column_a",
            "column_type": "INT",
            "column_default": None,
            "column_indent": 42,
        },
    ]

    salesforce_pipeline_generator.pipeline = salesforce_generator_unit_test_pipeline
    salesforce_pipeline_generator.version = "20251231235959"

    salesforce_pipeline_generator.add_newly_versioned_transform_job()

    assert (
        salesforce_pipeline_generator.pipeline["jobs"]["transform-raw-to-csv-20251231235959"] == expected_transform_job
    )
