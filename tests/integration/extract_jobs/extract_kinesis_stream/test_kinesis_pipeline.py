# Python Standard Library
import csv
import itertools
import logging
import pathlib
import uuid

# Third Party Dependencies
import psycopg2.extras
from n26.proto.app.hassium.v1.customer_http_request_pb2 import CustomerHttpRequest

# Baku Dependencies
from baku.jobs.transform_raw_file.readers.kinesis_raw_file_reader import _read_raw_file
from baku.jobs.transform_raw_file.transformers import transform
from baku.pipeline import load_pipeline
from baku.state import SUCCESS


def test_kinesis_extract_pipeline(
    config,
    logger,
    baku_db,
    reset_baku_db,
    baku_s3,
    kinesis_stream,
    kinesis_client,
    stream_name,
    baku_catalog,
    add_data_to_stream_fixture,
    generate_pb_message,
):
    """test that a pipeline with kinesis job extracts correct data"""
    n_records = 200

    # generate the input data and write it to the stream
    # we need to save it for evaluating the test results
    input_data = [generate_pb_message() for x in range(n_records)]
    response_seq_nums = add_data_to_stream_fixture(kinesis_client, stream_name, input_data)

    # Ensure that the test starts with the correct number of records added to the stream
    assert sum(len(response_seq_nums[shard]) for shard in response_seq_nums.keys()) == n_records
    current_path = pathlib.Path(__file__).parent

    # The pipeline ks-integration-test has a small extraction batch size so need to run several times.
    # This loop runs the pipeline until the data in the stream has been extracted
    rows_written_to_s3 = 0
    iter = 0
    max_iter = 5
    while rows_written_to_s3 < n_records:
        if iter >= max_iter:
            raise AssertionError(f"test did not process all data in {max_iter} pipeline runs")

        config.env_config["services"]["integration_test_stream"]["name"] = stream_name
        pipeline = load_pipeline(
            pipeline_path=f"{current_path}/ks-integration-test.yaml",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )
        pipeline.run()
        iter += 1
        rows_written_to_s3 = max(
            f[3]
            for f in baku_catalog.get_s3_files_to_process(
                source_pipeline_name=pipeline.name, source_job_name=["extract-http-logs"], max_files_per_batch=1000
            )
        )

    # get_s3_files_to_process() method returns cumulative file sum
    # therefore the max value is the sum of rows extracted
    assert rows_written_to_s3 == n_records, f"Not all data was processed, got {rows_written_to_s3} expected {n_records}"
    for s3_file in baku_catalog.get_s3_files_to_process(
        source_pipeline_name=pipeline.name, source_job_name=["extract-http-logs"], max_files_per_batch=1000
    ):
        # TODO: make a standard way to store and extract s3 paths from the catalog, below is taken from the transform job
        path = s3_file[2] if "s3://" in s3_file[2] else f"s3://{s3_file[1]}/{s3_file[2]}"
        for msg in _read_raw_file(path, baku_s3):
            # idx 0, 1, 2 in msg are shard_id, sequence_number, partition key
            assert msg[3] in input_data, f"msg found: {msg[3]}, example input_data msg: {input_data[1]}"


def test_extract_and_transform_protobuf(
    baku_s3,
    kinesis_client,
    reset_baku_db,
    baku_db,
    kinesis_stream,
    stream_name,
    add_data_to_stream_fixture,
    config,
    logger,
    generate_pb_message,
):
    """Test for extract job and the transform job with dummy protobuf values (CustomerHTTPRequest)
    This test adds dummy events to a localstack kinesis stream, runs the pipeline and finally
    validates the records after being extracted and transformed.
    """
    total_records = 50
    input_data = [generate_pb_message() for x in range(total_records)]

    add_data_to_stream_fixture(kinesis_client, stream_name, input_data)

    pipeline_name = "Baku_Local_Test_HTTP_Request_Extract"
    transform_job_name = "transform-to-csv"
    config.env_config["services"]["integration_test_stream"]["name"] = stream_name
    current_path = pathlib.Path(__file__).parent
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/http-request-logs.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    pipeline_result = pipeline.run()
    assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result}"

    s3_file_query = (
        "SELECT bucket, file_path, batch_id, metadata "
        f"FROM baku_catalog.s3_catalog "
        f"WHERE pipeline_name = '{pipeline_name}' "
        f"AND job_name = '{transform_job_name}' "
        "ORDER BY id ASC "
    )
    catalog_data = list(
        itertools.chain.from_iterable(baku_db.execute(s3_file_query, cursor_factory=psycopg2.extras.NamedTupleCursor))
    )

    output_data = list()
    for s3_entry in catalog_data:
        logger.info(f"Fetching file: {s3_entry.file_path}")

        # Test output content.
        # key = s3_entry.file_path.replace(f"s3://{s3_entry.bucket}/", "")
        obj = baku_s3.open(s3_entry.file_path)
        reader = csv.reader(obj.read().splitlines(), delimiter="\t")
        for row in reader:
            # first three are shard_id and sequence_number
            row.pop(0)
            row.pop(0)
            row[7] = int(row[7])  # google time fields cannot be initialised with a string
            row[8] = int(row[8])
            # remove them so we can initialise the pb easily
            csv_batch_id = row.pop()
            assert str(csv_batch_id) == str(s3_entry.batch_id), "batch_id from CSV must match the catalog entry"
            m = CustomerHttpRequest()
            (
                m.user_agent,
                m.user_ip,
                m.user_id,
                m.user_locale,
                m.device_token,
                m.method,
                m.path,
                m.time.seconds,
                m.time.nanos,
            ) = row
            message_string = m.SerializeToString(deterministic=True)
            output_data.append(message_string)

    assert len(output_data) == total_records, "records returned don't match input record count"

    for message in input_data:
        assert message in output_data, f"input message {message} missing from output_data"


def test_csv_write_method(baku_s3):
    """Tests the output / writer part of the transform raw file job by writing data to localstack S3"""
    # Baku Dependencies
    from baku.jobs.transform_raw_file.writers import csv_writer

    def give_data(n):
        """Simulates return n records with the same values and an empty schema."""
        for _x in range(n):
            yield {
                "c1": "hello",
                "c2": "world",
                "c3": "i",
                "c4": "am",
                "c5": "a",
                "c6": "tsv",
            }, 1  # Fixed value to simulate run time of 1 second.

    output_path = "test_06_csv_write_method/"
    fixture_length = 20000

    batch_id = uuid.uuid4()
    logger = logging.getLogger(__name__)

    transformed_data = transform(
        logger=logger,
        data_reader=give_data(fixture_length),
        filters=[],
        fields=["c1", "c2", "c3", "c4", "c5", "c6"],
        nullchar="\\N",
    )

    output_file, n_records, _metrics = csv_writer(
        storage_handler=baku_s3,
        transformed_data=transformed_data,
        output_path=output_path,
        fields=["c1", "c2", "c3", "c4", "c5", "c6"],
        delimiter="\t",
        quotechar='"',
        header=False,
        encoding="utf-8",
        compression=True,
        batch_id=str(batch_id),
    )

    with baku_s3.open(output_file, mode="r", encoding="utf-8") as f:
        data = list(csv.reader(f.read().splitlines(), delimiter="\t"))

    assert n_records == fixture_length
    assert len(data) == fixture_length
