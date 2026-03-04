# Python Standard Library
import uuid
from datetime import datetime, timedelta
from unittest.mock import call, patch

# Third Party Dependencies
from freezegun import freeze_time

# Baku Dependencies
from baku.jobs import TransformRawFileJob

# freezegun must stay at 1.0.0 for this test to not freeze


@freeze_time("2021-01-28 15:00:15")
def test_transform_csv_with_json_from_rdbms(
    root_path,
    metadata_handler,
    secrets_handler,
    catalog_handler,
    env_config,
    logger,
    job_params,
    storage_handler,
    mocker,
):
    job_params["params"]["input"]["format"] = "csv"
    job_params["params"]["input"]["source_type"] = "rdbms"
    job_params["params"]["input"]["fields"] = [
        "event_id",
        "rev_timestamp",
        "tbl_schema",
        "tbl_name",
        "operation",
        "row_data",
        "batch_id",
    ]
    job_params["params"]["output"]["fields"] = [
        "event_id",
        "rev_timestamp",
        "tbl_schema",
        "tbl_name",
        "operation",
        "row_data.nested",
        "row_data.nested.list",
        "row_data.id",
        "row_data.created",
        "row_data.initial_paired_on",
        "row_data.key_type",
        "row_data.n26_device_id",
        "row_data.n26_user_id",
        "row_data.repaired_on",
        "row_data.status",
        "row_data.updated",
        "batch_id",
    ]
    job_params["params"]["input"]["delimiter"] = "\t"
    job_params["params"]["output"]["header"] = True
    job_params["params"]["output"]["nullchar"] = "\\N"
    job_params["params"]["destination_path"] = "/csv/v1"

    job = TransformRawFileJob(
        name="test_transform_file_job",
        pipeline_id=str(uuid.uuid4()),
        pipeline_name="test_transform_csv_with_json_from_rdbms",
        pipeline_lock_key="test_transform_csv_with_json_from_rdbms_test_test",
        params=job_params,
        env_config=env_config,
        secrets_handler=secrets_handler,
        metadata_handler=metadata_handler,
        logger=logger,
        pipeline_base_directory=root_path,
        id=None,
    )

    # Mock handlers to avoid external calls
    job._get_source_handler = lambda *args: storage_handler
    job._get_destination_handler = lambda *args: storage_handler
    job._get_catalog_handler = lambda *args: catalog_handler

    # Simulates one file in the catalog to be processed by the transformer.
    catalog_handler.get_s3_files_to_process = lambda **kwargs: [
        (
            str(uuid.uuid4()),
            "n26-test",
            "raw/v1/objects.raw.gz",
            "1",
            None,
            str(datetime.now() - timedelta(hours=1)),
            None,
        )
    ]

    # Simulates a bytes sequence of a rdbms record containg a JSON object.
    storage_handler.read_data = '9278874\t2018-11-30T20:37:39.633433+00:00\tpublic\tdevice\tI\t"{""id"": 40002, ""status"": ""PAIRING \\t delimiter inside value"", ""created"": ""2018-11-30T20:37:39.633309+00:00"", ""updated"": ""2018-11-30T20:37:39.63329+00:00"", ""public_key"": null, ""n26_user_id"": ""11b627ac-1054-40b0-9dbd-a3a65fd885dc"", ""n26_device_id"": ""9aa7f3f5-9b34-4c8c-b12e-39fc5790a1be"", ""private_key_passphrase"": null, ""nested"": {""foo"": ""bar"", ""list"": [1, {""key"": null}]}}"\tb7616d9b-bc5a-4ec8-94d2-24a6c44b13dd'  # noqa: B950

    batch_id = str(uuid.uuid4())
    with patch("csv.writer", return_value=storage_handler.writer):
        with patch("uuid.uuid4", return_value=batch_id):
            job.run()

            assert storage_handler.written_files == [
                f"s3://n26-test/csv/v1/{batch_id}_1611846015000.csv.gz",
            ]

            storage_handler.writer.writerow.assert_has_calls(
                [
                    call(
                        [
                            "event_id",
                            "rev_timestamp",
                            "tbl_schema",
                            "tbl_name",
                            "operation",
                            "row_data.nested",
                            "row_data.nested.list",
                            "row_data.id",
                            "row_data.created",
                            "row_data.initial_paired_on",
                            "row_data.key_type",
                            "row_data.n26_device_id",
                            "row_data.n26_user_id",
                            "row_data.repaired_on",
                            "row_data.status",
                            "row_data.updated",
                            "batch_id",
                        ]
                    ),
                    call(
                        [
                            "9278874",
                            "2018-11-30T20:37:39.633433+00:00",
                            "public",
                            "device",
                            "I",
                            '{"foo": "bar", "list": [1, {"key": null}]}',
                            '[1, {"key": null}]',
                            "40002",
                            "2018-11-30T20:37:39.633309+00:00",
                            "\\N",
                            "\\N",
                            "9aa7f3f5-9b34-4c8c-b12e-39fc5790a1be",
                            "11b627ac-1054-40b0-9dbd-a3a65fd885dc",
                            "\\N",
                            "PAIRING \t delimiter inside value",
                            "2018-11-30T20:37:39.63329+00:00",
                            batch_id,
                        ]
                    ),
                ]
            )
