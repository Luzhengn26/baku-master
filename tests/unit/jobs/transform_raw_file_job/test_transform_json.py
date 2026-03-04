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
def test_transform_json(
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
    job_params["params"]["input"]["format"] = "json"
    job_params["params"]["output"]["header"] = True
    job_params["params"]["output"]["fields"] = [
        "shard_id",
        "sequence_number",
        "user_agent",
        "user_ip",
        "user_id",
        "user_locale",
        "device_token",
        "method",
        "path",
        "time.seconds",
        "time.nanos",
        "time",
        "batch_id",
    ]
    job_params["params"]["destination_path"] = "/csv/v1"

    job = TransformRawFileJob(
        name="test_transform_file_job",
        pipeline_id=str(uuid.uuid4()),
        pipeline_name="test_transform_json",
        pipeline_lock_key="test_transform_json_test_test",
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

    # Simulates a bytes sequence of a kinesis record containg a JSON object.
    # @see: https://github.com/n26/baku/blob/cb83b42/src/baku/jobs/extract_kinesis_stream_job.py#L250-L274
    storage_handler.read_data = b'\x00\x00\x00\x00\x00\x00\x00\x01\x00\x00\x00\x14shardId-000000000010\x00\x00\x00\x07user_id\x00\x00\x00849611803617304000174646463216362162579590613212279603362\x00\x00\x00\x00\x00\x00\x00\xf7{"user_agent": "pytest", "user_ip": "localhost", "user_id": "e1b30ad7-4f97-467d-b2c4-0b9988c32562", "user_locale": "Berlin", "device_token": "Work_Computer", "method": "GET", "path": "/Working/", "time": {"seconds": 1611157986, "nanos": 10000000}}'  # noqa: B950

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
                            "shard_id",
                            "sequence_number",
                            "user_agent",
                            "user_ip",
                            "user_id",
                            "user_locale",
                            "device_token",
                            "method",
                            "path",
                            "time.seconds",
                            "time.nanos",
                            "time",
                            "batch_id",
                        ]
                    ),
                    call(
                        [
                            "shardId-000000000010",
                            "49611803617304000174646463216362162579590613212279603362",
                            "pytest",
                            "localhost",
                            "e1b30ad7-4f97-467d-b2c4-0b9988c32562",
                            "Berlin",
                            "Work_Computer",
                            "GET",
                            "/Working/",
                            "1611157986",
                            "10000000",
                            '{"seconds": 1611157986, "nanos": 10000000}',
                            batch_id,
                        ]
                    ),
                ]
            )
