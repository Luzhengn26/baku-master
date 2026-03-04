# Third Party Dependencies
import pytest
from dateutil import parser


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "bucket_name": "n26-etl",
            "default_prefix": "baku",
            "pipeline_name": "Entity_Name",
            "name": "step_name",
            "data_level": "level_n",
            "source_table_name": "Entity",
            "fetch_start": parser.parse("2020-01-01T00:00:00+00:00"),
            "batch_id": "12345678-1234-5678-1234-567812345678",
            "compression": "gzip",
            "expected": "s3://n26-etl/baku/salesforce/Entity_Name/step_name/level_n/Entity_2020_01_01_00_00_00_12345678-1234-5678-1234-567812345678.csv.gz",
        },
        {
            "bucket_name": "n26-etl",
            "default_prefix": "baku",
            "pipeline_name": "Entity_Name",
            "name": "step_name",
            "data_level": "level_n",
            "source_table_name": "Entity",
            "fetch_start": parser.parse("2020-01-01T00:00:00+00:00"),
            "batch_id": "12345678-1234-5678-1234-567812345678",
            "compression": "None",
            "expected": "s3://n26-etl/baku/salesforce/Entity_Name/step_name/level_n/Entity_2020_01_01_00_00_00_12345678-1234-5678-1234-567812345678.csv",
        },
    ],
)
def test_get_csv_file_path(mocker, test_set, extract_salesforce_table_job):
    csv_file_path = extract_salesforce_table_job.get_csv_file_path(
        s3_handler_bucket_name=test_set["bucket_name"],
        s3_handler_default_prefix=test_set["default_prefix"],
        pipeline_name=test_set["pipeline_name"],
        name=test_set["name"],
        data_level=test_set["data_level"],
        source_table_name=test_set["source_table_name"],
        fetch_start=test_set["fetch_start"],
        batch_id=test_set["batch_id"],
        compression=test_set["compression"],
    )
    assert test_set["expected"] == csv_file_path
