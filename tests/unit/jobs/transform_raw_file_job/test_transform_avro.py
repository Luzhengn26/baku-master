# Python Standard Library
import io
import json
import uuid
from datetime import datetime, timedelta
from unittest.mock import call, patch

# Third Party Dependencies
import avro.datafile
import avro.io
import avro.schema
from freezegun import freeze_time

# Baku Dependencies
from baku.jobs import TransformRawFileJob


@freeze_time("2021-01-28 15:00:15")
def test_transform_avro(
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
    job_params["params"]["input"]["source_type"] = "avro"
    job_params["params"]["input"]["format"] = "avro"
    job_params["params"]["output"]["header"] = True
    job_params["params"]["output"]["fields"] = [
        "id",
        "name",
        "batch_id",
    ]
    job_params["params"]["destination_path"] = "/csv/v1"

    job = TransformRawFileJob(
        name="test_transform_file_job",
        pipeline_id=str(uuid.uuid4()),
        pipeline_name="test_transform_avro",
        pipeline_lock_key="test_transform_avro_test_test",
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
            "raw/v1/objects.avro",
            "1",
            None,
            str(datetime.now() - timedelta(hours=1)),
            None,
        )
    ]

    # Create an Avro schema and write some test data to an in-memory buffer
    schema = avro.schema.parse(
        json.dumps(
            {
                "type": "record",
                "name": "TestRecord",
                "fields": [
                    {"name": "id", "type": "int"},
                    {"name": "name", "type": "string"},
                ],
            }
        )
    )
    buffer = io.BytesIO()

    test_records = [{"id": 1, "name": "abc"}, {"id": 2, "name": "def"}]
    writer = avro.datafile.DataFileWriter(buffer, avro.io.DatumWriter(), schema)
    for record in test_records:
        writer.append(record)
    writer.flush()  # flush any pending writes
    storage_handler.read_data = buffer.getvalue()
    writer.close()  # now close the writer and buffer

    batch_id = str(uuid.uuid4())
    with patch("csv.writer", return_value=storage_handler.writer):
        with patch("uuid.uuid4", return_value=batch_id):
            job.run()

            assert storage_handler.written_files == [
                f"s3://n26-test/csv/v1/{batch_id}_1611846015000.csv.gz",
            ]

            storage_handler.writer.writerow.assert_has_calls(
                [
                    call(["id", "name", "batch_id"]),
                    call(["1", "abc", batch_id]),
                    call(["2", "def", batch_id]),
                ]
            )
