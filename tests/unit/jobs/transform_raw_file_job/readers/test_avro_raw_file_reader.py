# Python Standard Library
import io
import json
import uuid

# Third Party Dependencies
import avro.datafile
import avro.io
import avro.schema
import pytest

# Baku Dependencies
from baku.jobs.transform_raw_file.decoders.decode_avro import decode as decoder
from baku.jobs.transform_raw_file.readers.avro_raw_file_reader import read


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "records": [{"id": 1, "name": "abc"}, {"id": 2, "name": "def"}],
            "schema": {
                "type": "record",
                "name": "TestRecord",
                "fields": [
                    {"name": "id", "type": "int"},
                    {"name": "name", "type": "string"},
                ],
            },
            "expected_result_decoded": [
                {"id": 1, "name": "abc"},
                {"id": 2, "name": "def"},
            ],
        }
    ],
)
def test_avro_raw_file_decode(test_set):
    for record in test_set["records"]:
        decoded, _ = decoder(record)
        assert decoded == record


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "file_uri": "source_file.avro",
            "records": [{"id": 1, "name": "abc"}, {"id": 2, "name": "def"}],
            "schema": {
                "type": "record",
                "name": "TestRecord",
                "fields": [
                    {"name": "id", "type": "int"},
                    {"name": "name", "type": "string"},
                ],
            },
            "expected_result_decoded": [
                {"id": 1, "name": "abc"},
                {"id": 2, "name": "def"},
            ],
        }
    ],
)
def test_avro_raw_file_read(test_set, storage_handler, logger):
    schema = avro.schema.parse(json.dumps(test_set["schema"]))

    buffer = io.BytesIO()
    writer = avro.datafile.DataFileWriter(buffer, avro.io.DatumWriter(), schema)
    for record in test_set["records"]:
        writer.append(record)

    writer.flush()  # flush any pending writes
    storage_handler.read_data = buffer.getvalue()
    writer.close()  # now close the writer and buffer

    batch_id = str(uuid.uuid4())
    decoded = [decoded for decoded, _ in read(test_set["file_uri"], storage_handler, decoder, batch_id)]

    for item in test_set["expected_result_decoded"]:
        item["batch_id"] = batch_id

    assert decoded == test_set["expected_result_decoded"]
