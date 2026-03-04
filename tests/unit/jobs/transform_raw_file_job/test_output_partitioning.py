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
def test_output_partitioning(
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
    job_params["params"]["input"]["delimiter"] = ","
    job_params["params"]["input"]["fields"] = [
        "encoded_shard",
        "encoded_seq_number",
        "user_agent",
        "user_ip",
        "user_id",
        "user_locale",
        "device_token",
        "method",
        "path",
        "time_seconds",
        "time_nanos",
    ]
    job_params["params"]["output"]["fields"] = [
        "shard_id",
        "sequence_number",
        "encoded_shard",
        "encoded_seq_number",
        "user_agent",
        "user_ip",
        "user_id",
        "user_locale",
        "device_token",
        "method",
        "path",
        "time_seconds",
        "time_nanos",
        "batch_id",
    ]
    job_params["params"]["output"]["header"] = False
    job_params["params"]["output"]["partitioning"] = {"count_limit": 1}

    job = TransformRawFileJob(
        name="test_transform_file_job",
        pipeline_id=str(uuid.uuid4()),
        pipeline_name="test_output_partitioning",
        pipeline_lock_key="test_output_partitioning_test_test",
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
            "raw/v1/2021/01/objects.raw.gz",
            "1",
            None,
            str(datetime.now() - timedelta(hours=1)),
            None,
        )
    ]

    # Simulates a bytes sequence of a kinesis record containg two CSV objects.
    # @see: https://github.com/n26/baku/blob/cb83b42/src/baku/jobs/extract_kinesis_stream_job.py#L250-L274
    storage_handler.read_data = b"\x00\x00\x00\x00\x00\x00\x00\x02\x00\x00\x00\x14shardId-000000000010\x00\x00\x00\x07user_id\x00\x00\x00849611766999837196110537072574842892822660068445767336098\x00\x00\x00\x00\x00\x00\x00\x9eshardId-000000000010,49611803617304000174646463216362162579590613212279603376,pytest,localhost,userid-1,Berlin,Work_Computer,GET,/Working/,1611075649,10000000\x00\x00\x00\x14shardId-000000000010\x00\x00\x00\x07user_id\x00\x00\x00849611766999837196110537072577616168652856029696688652450\x00\x00\x00\x00\x00\x00\x00\x9eshardId-000000000010,49611803617304000174646463216362162579590613212279603399,pytest,localhost,userid-2,Berlin,Work_Computer,GET,/Working/,1611075649,10000000"  # noqa: B950

    batch_id = str(uuid.uuid4())
    with patch("csv.writer", return_value=storage_handler.writer):
        with patch("uuid.uuid4", return_value=batch_id):
            job.run()

            assert storage_handler.written_files == [
                f"s3://n26-test/csv/v1/2021/01/{batch_id}_1611846015000.csv.gz",
            ]

            storage_handler.writer.writerow.assert_has_calls(
                [
                    call(
                        [
                            "shardId-000000000010",
                            "49611766999837196110537072574842892822660068445767336098",
                            "shardId-000000000010",
                            "49611803617304000174646463216362162579590613212279603376",
                            "pytest",
                            "localhost",
                            "userid-1",
                            "Berlin",
                            "Work_Computer",
                            "GET",
                            "/Working/",
                            "1611075649",
                            "10000000",
                            batch_id,
                        ]
                    ),
                    call(
                        [
                            "shardId-000000000010",
                            "49611766999837196110537072577616168652856029696688652450",
                            "shardId-000000000010",
                            "49611803617304000174646463216362162579590613212279603399",
                            "pytest",
                            "localhost",
                            "userid-2",
                            "Berlin",
                            "Work_Computer",
                            "GET",
                            "/Working/",
                            "1611075649",
                            "10000000",
                            batch_id,
                        ]
                    ),
                ]
            )
