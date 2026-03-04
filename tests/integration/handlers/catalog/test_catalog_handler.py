# Python Standard Library
import itertools
from datetime import date, datetime
from uuid import uuid4

# Third Party Dependencies
import psycopg2.extras
import pytest

# Baku Dependencies
from baku import exceptions
from baku.handlers.catalog import catalog_handler


def test_empty_api_catalog_response(baku_catalog, reset_baku_db):
    """Test catalog handler fetch  when API catalog is empty"""
    last_api_entry = baku_catalog.get_latest_api_entry(
        source_pipeline_name=baku_catalog.pipeline_name, source_job_name=baku_catalog.job_name
    )
    assert last_api_entry is None


def test_empty_kinesis_catalog_response(baku_catalog, reset_baku_db):
    """Test catalog handler fetch when Kinesis catalog is empty"""
    last_sn = baku_catalog.read_last_kinesis_sequence_number(stream_name="test", shard_id="test")
    assert last_sn[0] is None


def test_empty_mysql_catalog_response(baku_catalog, reset_baku_db):
    """Test default when mysql catalog is empty"""
    fetch_end = baku_catalog.read_last_fetch_end_value(
        schema_name="test", table_name="test", fetch_type="BIGINT", default_value="-1"
    )
    assert fetch_end[0] == -1


def test_catalog_write(config, baku_catalog, reset_baku_db, baku_db):
    """Test that catalog writer correctly maps a source to destination via mapping table"""

    # copied from the Redshift catalog
    source_ids = [0, 1, 2, 3]
    destination_metadata = {
        "catalog_type": "Redshift_Copy",
        "destination_table": "test.test",
        "manifest_url": "s3://n26-etl-test/test.csv",
    }

    # create dummy lock so we test this works too
    lock_query = f"""INSERT INTO {config.env_config['metadata_schema']}.{config.env_config['metadata_lock_table']}
        (lock_key, pipeline_name, pipeline_id, expires_at)
        VALUES ('{baku_catalog.pipeline_lock_key}', '{baku_catalog.pipeline_name}',
         '{baku_catalog.pipeline_id}', now()+interval '10 minutes')"""
    baku_db.execute(lock_query, cursor_factory=psycopg2.extras.NamedTupleCursor)

    baku_catalog.write_catalog_entry(
        source_metadata={"catalog_type": "S3"},
        source_ids=source_ids,
        destination_metadata=destination_metadata,
        check_pipeline_lock=True,
    )

    query = (
        f"SELECT id, pipeline_name, pipeline_id, manifest_url "
        f"FROM {config.env_config['catalog_schema']}.{config.env_config['redshift_copy_catalog_table']} "
        f"WHERE pipeline_id = '{baku_catalog.pipeline_id}';"
    )
    copy_catalog_data = list(
        itertools.chain.from_iterable(baku_db.execute(query, cursor_factory=psycopg2.extras.NamedTupleCursor))
    )[0]

    assert copy_catalog_data.pipeline_name == baku_catalog.pipeline_name
    assert str(copy_catalog_data.pipeline_id) == baku_catalog.pipeline_id
    assert copy_catalog_data.manifest_url == destination_metadata["manifest_url"]

    # check mapping table has correctly mapped the (fictional) sources to the destination
    query = (
        f"SELECT * FROM {config.env_config['catalog_schema']}.{config.env_config['catalog_mapping_table']}"
        f" WHERE pipeline_id = '{baku_catalog.pipeline_id}';"
    )
    mapping_data = list(
        itertools.chain.from_iterable(baku_db.execute(query, cursor_factory=psycopg2.extras.NamedTupleCursor))
    )
    for row in mapping_data:
        assert row.source_id in source_ids
        assert row.source_type == "S3"
        assert row.destination_id == copy_catalog_data.id
        assert row.destination_type == "Redshift_Copy"


def test_catalog_lock_failure(baku_catalog, reset_baku_db):
    """Test that an exception is raised when the pipeline lock is missing"""
    with pytest.raises(exceptions.PipelineLockError):
        baku_catalog.write_catalog_entry(
            source_metadata={"catalog_type": "S3"},
            source_ids=[0, 1, 2],
            destination_metadata={"catalog_type": "Redshift_Copy", "destination_table": "x", "manifest_url": "x"},
            check_pipeline_lock=True,
        )


def test_catalog_no_mapping_S3_write(baku_catalog, config, baku_db):
    """Test writing the individual S3 catalog entry without mapping"""
    baku_catalog.write_catalog_entry_without_mapping(
        source_type=None,
        destination_metadata={
            "catalog_type": "S3",
            "bucket": "test",
            "file_path": "test",
            "data_level": "level_3",
            "batch_id": str(uuid4()),
            "metadata": None,
        },
        check_pipeline_lock=False,
    )
    query = (
        f"SELECT * FROM {config.env_config['catalog_schema']}.{config.env_config['s3_catalog_table']}"
        f" WHERE pipeline_id = '{baku_catalog.pipeline_id}';"
    )
    data = list(itertools.chain.from_iterable(baku_db.execute(query, cursor_factory=psycopg2.extras.NamedTupleCursor)))[
        0
    ]

    assert data.pipeline_name == baku_catalog.pipeline_name
    assert str(data.pipeline_id) == baku_catalog.pipeline_id
    assert data.bucket == "test"
    assert data.data_level == "level_3"
    assert data.source_type is None

    # test that no mapping entry was written
    query = (
        f"SELECT count(*) AS n "
        f"FROM {config.env_config['catalog_schema']}.{config.env_config['catalog_mapping_table']} "
        f"WHERE pipeline_id = '{baku_catalog.pipeline_id}';"
    )
    data = list(itertools.chain.from_iterable(baku_db.execute(query, cursor_factory=psycopg2.extras.NamedTupleCursor)))[
        0
    ]
    assert data.n == 0


def test_unconfirmed_copy_logic(config, baku_catalog, reset_baku_db, baku_db):
    """Create some UNCONFIRMED catalog entries and
    check if catalog method detects these and then updates them to CONFIRMED"""
    batch_id = uuid4()
    baku_catalog.write_catalog_entry(
        source_metadata={"catalog_type": "S3"},
        source_ids=[0],
        destination_metadata={
            "catalog_type": "S3",
            "bucket": "n26-etl-test",
            "file_path": "test.csv",
            "data_level": "level_3",
            "batch_id": batch_id,
            "metadata": {"schema": "csv", "num_records": 10},
        },
        check_pipeline_lock=False,
    )

    # copied from the Redshift catalog
    res_iter = baku_db.execute(
        f"SELECT id "
        f"FROM {config.env_config['catalog_schema']}.{config.env_config['s3_catalog_table']} "
        f"WHERE pipeline_id = '{baku_catalog.pipeline_id}'"
    )
    source_ids = [row[0] for row in res_iter]

    destination_metadata = {
        "catalog_type": "Redshift_Copy",
        "destination_table": "test.test",
        "manifest_url": "s3://n26-etl-test/test.csv",
    }
    # this writes unconfirmed entries data to the catalog
    baku_catalog.write_catalog_entry(
        source_metadata={"catalog_type": "S3"},
        source_ids=source_ids,
        destination_metadata=destination_metadata,
        check_pipeline_lock=False,
    )

    unconfirmed_copies = baku_catalog.get_unconfirmed_redshift_copies()
    with pytest.raises(exceptions.BakuError):
        if len(unconfirmed_copies) > 0:
            raise exceptions.BakuError(f"{len(unconfirmed_copies)} Unconfirmed Redshift copies detected")

    # as it is generated by redshift
    dummy_copy_id = 203164648
    dummy_num_records_copied = 300
    updated_catalog_entries = baku_catalog.set_redshift_catalog_job_to_confirmed(
        dummy_copy_id, dummy_num_records_copied, check_pipeline_lock=False
    )
    assert len(updated_catalog_entries) == 1
    assert updated_catalog_entries[0][1] == destination_metadata["manifest_url"]

    # check all tables are now confirmed
    query = (
        f"SELECT * "
        f"FROM {config.env_config['catalog_schema']}.{config.env_config['redshift_copy_catalog_table']} "
        f"WHERE pipeline_id = '{baku_catalog.pipeline_id}' AND copy_status = 'UNCONFIRMED';"
    )
    data = list(itertools.chain.from_iterable(baku_db.execute(query, cursor_factory=psycopg2.extras.NamedTupleCursor)))
    assert len(data) == 0, "Copied data was not confirmed"


def test_deleting_unconfirmed(config, baku_catalog, reset_baku_db, baku_db):
    """Tests if the catalog delete function deletes UNCONFIRMED records from the catalog"""
    batch_id = uuid4()
    baku_catalog.write_catalog_entry(
        source_metadata={"catalog_type": "S3"},
        source_ids=[0],
        destination_metadata={
            "catalog_type": "S3",
            "bucket": "n26-etl-test",
            "file_path": "test.csv",
            "data_level": "level_3",
            "batch_id": batch_id,
            "metadata": {"schema": "csv", "num_records": 10},
        },
        check_pipeline_lock=False,
    )

    # copied from the Redshift catalog
    query = (
        f"SELECT id "
        f"FROM {config.env_config['catalog_schema']}.{config.env_config['s3_catalog_table']}"
        f" WHERE pipeline_id = '{baku_catalog.pipeline_id}';"
    )
    source_ids = [r[0] for r in baku_db.execute(query, cursor_factory=psycopg2.extras.NamedTupleCursor)]

    # this writes unconfirmed entries data to the catalog
    baku_catalog.write_catalog_entry(
        source_metadata={"catalog_type": "S3"},
        source_ids=source_ids,
        destination_metadata={
            "catalog_type": "Redshift_Copy",
            "destination_table": "test.test",
            "manifest_url": "s3://n26-etl-test/test.csv",
        },
        check_pipeline_lock=False,
    )

    unconfirmed_copies = baku_catalog.get_unconfirmed_redshift_copies()
    assert len(unconfirmed_copies) > 0, "didn't find expected unconfirmed copy catalog entries"

    rs_catalog_ids = tuple(set(row[0] for row in unconfirmed_copies))
    deleted_ids = baku_catalog.delete_unconfirmed_redshift_copy_entries(
        redshift_catalog_ids=rs_catalog_ids, check_pipeline_lock=False
    )
    assert set(r[0] for r in unconfirmed_copies) == set(r[0] for r in deleted_ids)

    # check table has really been cleaned up
    query = (
        f"SELECT COUNT(*) AS n"
        f" FROM {config.env_config['catalog_schema']}.{config.env_config['redshift_copy_catalog_table']};"
    )
    data = list(itertools.chain.from_iterable(baku_db.execute(query, cursor_factory=psycopg2.extras.NamedTupleCursor)))[
        0
    ]
    assert data.n == 0

    # check the mapping table only has the original dummy example
    query = (
        f"SELECT COUNT(*) AS n FROM {config.env_config['catalog_schema']}.{config.env_config['catalog_mapping_table']};"
    )
    data = list(itertools.chain.from_iterable(baku_db.execute(query, cursor_factory=psycopg2.extras.NamedTupleCursor)))[
        0
    ]
    assert data.n == 1


def test_writing_full_source_to_dest_1to1(config, baku_catalog, reset_baku_db, baku_db):
    """test the catalog correct creates 1-1 mapping for a kinesis batch
    Should create one record in kinesis catalog, one in the mapping and one in S3 that can be joined together
    """
    stream_name = "test_stream"
    shard_id = "shard0"
    min_sequence_num = "0"
    max_sequence_num = "10"
    num_records = 11
    bucket = "test_bucket"

    kinesis_metadata = {
        "catalog_type": "Kinesis",
        "stream_name": stream_name,
        "shard_id": shard_id,
        "min_sequence_num": min_sequence_num,
        "max_sequence_num": max_sequence_num,
        "num_records": num_records,
    }

    s3_metadata = {
        "catalog_type": "S3",
        "bucket": bucket,
        "file_path": "abcd",
        "data_level": "level_3",
        "batch_id": str(uuid4()),
        "metadata": {"schema": "raw/v2", "num_records": num_records},
    }

    success, *_ = baku_catalog.write_catalog_entry(
        source_metadata=kinesis_metadata, source_ids=None, destination_metadata=s3_metadata, check_pipeline_lock=False
    )
    assert success

    query = (
        f"SELECT *"
        f" FROM {config.env_config['catalog_schema']}.{config.env_config['catalog_mapping_table']}"
        f" WHERE pipeline_id = '{baku_catalog.pipeline_id}';"
    )
    mapping_data = list(
        itertools.chain.from_iterable(baku_db.execute(query, cursor_factory=psycopg2.extras.NamedTupleCursor))
    )
    assert len(mapping_data) == 1
    assert mapping_data[0].pipeline_name == baku_catalog.pipeline_name
    assert str(mapping_data[0].pipeline_id) == baku_catalog.pipeline_id
    assert mapping_data[0].job_name == baku_catalog.job_name
    assert str(mapping_data[0].job_id) == baku_catalog.job_id
    assert mapping_data[0].source_type == kinesis_metadata["catalog_type"]
    assert mapping_data[0].destination_type == s3_metadata["catalog_type"]

    # get kinesis catalog data
    query = (
        f"SELECT *"
        f" FROM {config.env_config['catalog_schema']}.{config.env_config['kinesis_catalog_table']}"
        f" WHERE pipeline_id = '{baku_catalog.pipeline_id}';"
    )
    kinesis_catalog_data = list(
        itertools.chain.from_iterable(baku_db.execute(query, cursor_factory=psycopg2.extras.NamedTupleCursor))
    )
    assert len(kinesis_catalog_data) == 1
    assert kinesis_catalog_data[0].pipeline_name == baku_catalog.pipeline_name
    assert str(kinesis_catalog_data[0].pipeline_id) == baku_catalog.pipeline_id
    assert kinesis_catalog_data[0].job_name == baku_catalog.job_name
    assert str(kinesis_catalog_data[0].job_id) == baku_catalog.job_id
    # check the correct mapping has been made so joins will work
    assert kinesis_catalog_data[0].id == mapping_data[0].source_id
    assert kinesis_catalog_data[0].min_sequence_num == min_sequence_num
    assert kinesis_catalog_data[0].max_sequence_num == max_sequence_num
    assert kinesis_catalog_data[0].num_records == num_records
    assert kinesis_catalog_data[0].shard_id == shard_id
    assert kinesis_catalog_data[0].stream_name == stream_name

    # get S3 catalog data
    query = (
        f"SELECT *"
        f" FROM {config.env_config['catalog_schema']}.{config.env_config['s3_catalog_table']}"
        f" WHERE pipeline_id = '{baku_catalog.pipeline_id}';"
    )
    s3_catalog_data = list(
        itertools.chain.from_iterable(baku_db.execute(query, cursor_factory=psycopg2.extras.NamedTupleCursor))
    )
    assert len(s3_catalog_data) == 1
    assert s3_catalog_data[0].pipeline_name == baku_catalog.pipeline_name
    assert str(s3_catalog_data[0].pipeline_id) == baku_catalog.pipeline_id
    assert s3_catalog_data[0].job_name == baku_catalog.job_name
    assert str(s3_catalog_data[0].job_id) == baku_catalog.job_id
    # check the correct mapping has been made so that the join will work
    assert s3_catalog_data[0].id == mapping_data[0].destination_id
    assert s3_catalog_data[0].data_level == s3_metadata["data_level"]
    assert s3_catalog_data[0].file_path == s3_metadata["file_path"]
    assert str(s3_catalog_data[0].batch_id) == s3_metadata["batch_id"]
    assert s3_catalog_data[0].bucket == bucket

    # test that this is also consistent with what the catalog S3 function returns
    original_source_job = baku_catalog.job_name
    baku_catalog.job_name = "next-job"
    files_to_process = baku_catalog.get_s3_files_to_process(
        source_pipeline_name=baku_catalog.pipeline_name, source_job_name=[original_source_job], max_files_per_batch=10
    )
    assert len(files_to_process) == 1
    # catalog handler still returns positional references
    assert files_to_process[0][0] == mapping_data[0].destination_id
    assert files_to_process[0][1] == s3_metadata["bucket"]
    assert files_to_process[0][2] == s3_metadata["file_path"]
    assert int(files_to_process[0][3]) == s3_metadata["metadata"]["num_records"]


def test_catalog_handler_read_last_sequence_number(config, reset_baku_db, baku_catalog, baku_db):
    """test for the method: read_last_extracted_sequence_number"""
    shard = "000"
    stream_name = "n26-test-stream"
    last_sequence_number = baku_catalog.read_last_kinesis_sequence_number(stream_name=stream_name, shard_id=shard)
    assert last_sequence_number[0] is None
    baku_db.execute(
        f"INSERT INTO baku_catalog.kinesis_catalog"
        f" (pipeline_name, pipeline_id, job_name, job_id, stream_name,"
        f" shard_id, min_sequence_num, max_sequence_num, num_records) VALUES "
        f"  ('{baku_catalog.pipeline_name}', '{baku_catalog.pipeline_id}', '{baku_catalog.job_name}',"
        f"      '{baku_catalog.job_id}', '{stream_name}', '{shard}', '001', '010', 10),"
        f"  ('{baku_catalog.pipeline_name}', '{baku_catalog.pipeline_id}', '{baku_catalog.job_name}',"
        f"      '{baku_catalog.job_id}', '{stream_name}', '{shard}', '011', '020', 10);"
    )
    last_sequence_number = baku_catalog.read_last_kinesis_sequence_number(stream_name=stream_name, shard_id=shard)
    assert last_sequence_number[0] == "020"


def test_catalog_to_destination_by_labels(config, baku_catalog, reset_baku_db, baku_db):
    """Test for writing and fetching catalog entries with labels (BDP-41)"""
    lock_query = f"""INSERT INTO {config.env_config['metadata_schema']}.{config.env_config['metadata_lock_table']}
        (lock_key, pipeline_name, pipeline_id, expires_at)
        VALUES (
        '{baku_catalog.pipeline_lock_key}', '{baku_catalog.pipeline_name}',
         '{baku_catalog.pipeline_id}', now()+interval '10 minutes')"""
    baku_db.execute(lock_query)
    latest_timestamp = datetime.now()
    destination_metadata = {
        "catalog_type": "S3",
        "bucket": "n36-etl-test",
        "file_path": f"file_{uuid4()}.tsv",
        "data_level": "level_3",
        "batch_id": str(uuid4()),
        "metadata": {"latest_timestamp": str(latest_timestamp), "num_records": 30},
    }
    source_metadata = {
        "catalog_type": "API",
        "url": "",
        "query": "",
        "request_body": "",
        "response_body": "",
        "request_headers": "",
        "response_headers": "",
        "num_records": 30,
        "source_latency": str(latest_timestamp),
        "metadata": {"api": "jira"},
    }
    label = "Test"

    is_success, *_ = baku_catalog.write_catalog_entry(
        source_metadata=source_metadata,
        source_ids=None,
        destination_metadata=destination_metadata,
        check_pipeline_lock=True,
        label=label,
    )
    assert is_success

    query = (
        f"SELECT *"
        f" FROM {config.env_config['catalog_schema']}.{config.env_config['catalog_mapping_table']}"
        f" WHERE pipeline_id = '{baku_catalog.pipeline_id}' ORDER BY id DESC LIMIT 1;"
    )
    mapping_data = list(
        itertools.chain.from_iterable(baku_db.execute(query, cursor_factory=psycopg2.extras.NamedTupleCursor))
    )

    query = (
        f"SELECT *"
        f" FROM {config.env_config['catalog_schema']}.{config.env_config['api_catalog_table']}"
        f" WHERE pipeline_id = '{baku_catalog.pipeline_id}' ORDER BY id DESC LIMIT 1;"
    )
    api_catalog_data = list(
        itertools.chain.from_iterable(baku_db.execute(query, cursor_factory=psycopg2.extras.NamedTupleCursor))
    )

    query = (
        f"SELECT *"
        f" FROM {config.env_config['catalog_schema']}.{config.env_config['s3_catalog_table']}"
        f" WHERE pipeline_id = '{baku_catalog.pipeline_id}' ORDER BY id DESC LIMIT 1;"
    )
    s3_catalog_data = list(
        itertools.chain.from_iterable(baku_db.execute(query, cursor_factory=psycopg2.extras.NamedTupleCursor))
    )

    assert mapping_data[0].source_type == "API"
    assert mapping_data[0].destination_id in [s3_row.id for s3_row in s3_catalog_data]
    assert mapping_data[0].destination_type == "S3"

    assert api_catalog_data[0].id in [m_row.source_id for m_row in mapping_data]
    assert api_catalog_data[0].url == source_metadata["url"]
    assert api_catalog_data[0].query == source_metadata["query"]
    assert api_catalog_data[0].request_body == source_metadata["request_body"]
    assert api_catalog_data[0].response_body == source_metadata["response_body"]
    assert api_catalog_data[0].request_headers == source_metadata["request_headers"]
    assert api_catalog_data[0].response_headers == source_metadata["response_headers"]

    assert s3_catalog_data[0].id in [m_row.destination_id for m_row in mapping_data]
    assert s3_catalog_data[0].bucket == destination_metadata["bucket"]
    assert s3_catalog_data[0].file_path == destination_metadata["file_path"]
    assert s3_catalog_data[0].data_level == destination_metadata["data_level"]
    assert str(s3_catalog_data[0].batch_id) == destination_metadata["batch_id"]
    assert s3_catalog_data[0].metadata["num_records"] == destination_metadata["metadata"]["num_records"]
    assert s3_catalog_data[0].label == label


def test_catalog_source_to_multiple_destinations(config, baku_catalog, reset_baku_db, baku_db):
    """Tests for a single source_metadata ->
    multiple destinations with the 'write_catalog_entry_partitioned_output' method
    Use case of this method is the partitioning of output by the Postgres extract job
    """
    lock_query = f"""INSERT INTO {config.env_config['metadata_schema']}.{config.env_config['metadata_lock_table']}
        (lock_key, pipeline_name, pipeline_id, expires_at)
        VALUES ('{baku_catalog.pipeline_lock_key}', '{baku_catalog.pipeline_name}', '{baku_catalog.pipeline_id}', now()+interval '10 minutes')"""  # noqa: B950
    baku_db.execute(lock_query)
    destination_metadata = [
        {
            "catalog_type": "S3",
            "bucket": "n36-etl-test",
            "file_path": f"file_{uuid4()}.tsv",
            "data_level": "level_3",
            "batch_id": str(uuid4()),
            "metadata": {"num_records": 10},
        }
        for x in range(3)
    ]
    source_latency = datetime.now()
    source_metadata = {
        "catalog_type": "RDBMS",
        "schema_name": "auditing",
        "table_name": "audit_log_dml",
        "fetch_start": "2020-02-13 16:50:25.611893",
        "fetch_end": "2020-02-18 17:50:25.611893",
        "fetch_type": "timestamp",
        "num_records": 30,
        "metadata": {"db_type": "PostgreSQL"},
        "source_latency": str(source_latency),
    }
    is_success = baku_catalog.write_catalog_entry_partitioned_output(
        source_metadata=source_metadata,
        destination_type="S3",
        destination_metadata=destination_metadata,
        check_pipeline_lock=True,
    )
    assert is_success

    query = (
        f"SELECT *"
        f" FROM {config.env_config['catalog_schema']}.{config.env_config['catalog_mapping_table']}"
        f" WHERE pipeline_id = '{baku_catalog.pipeline_id}' ORDER BY id ASC;"
    )
    mapping_data = list(
        itertools.chain.from_iterable(baku_db.execute(query, cursor_factory=psycopg2.extras.NamedTupleCursor))
    )

    query = (
        f"SELECT *"
        f" FROM {config.env_config['catalog_schema']}.{config.env_config['rdbms_catalog_table']}"
        f" WHERE pipeline_id = '{baku_catalog.pipeline_id}' ORDER BY id ASC;"
    )
    rdbms_catalog_data = list(
        itertools.chain.from_iterable(baku_db.execute(query, cursor_factory=psycopg2.extras.NamedTupleCursor))
    )

    query = (
        f"SELECT *"
        f" FROM {config.env_config['catalog_schema']}.{config.env_config['s3_catalog_table']}"
        f" WHERE pipeline_id = '{baku_catalog.pipeline_id}' ORDER BY id ASC;"
    )
    s3_catalog_data = list(
        itertools.chain.from_iterable(baku_db.execute(query, cursor_factory=psycopg2.extras.NamedTupleCursor))
    )

    assert len(mapping_data) == 3
    for row in mapping_data:
        assert row.source_id == rdbms_catalog_data[0].id
        assert row.source_type == "RDBMS"
        assert row.destination_id in [s3_row.id for s3_row in s3_catalog_data]
        assert row.destination_type == "S3"

    assert len(rdbms_catalog_data) == 1
    assert rdbms_catalog_data[0].id in [m_row.source_id for m_row in mapping_data]
    assert rdbms_catalog_data[0].schema_name == source_metadata["schema_name"]
    assert rdbms_catalog_data[0].table_name == source_metadata["table_name"]
    assert rdbms_catalog_data[0].fetch_start == source_metadata["fetch_start"]
    assert rdbms_catalog_data[0].fetch_end == source_metadata["fetch_end"]
    assert rdbms_catalog_data[0].fetch_type == source_metadata["fetch_type"]
    assert rdbms_catalog_data[0].num_records == source_metadata["num_records"]
    assert rdbms_catalog_data[0].source_latency == source_metadata["source_latency"]

    assert len(s3_catalog_data) == 3
    for i, s3_row in enumerate(s3_catalog_data):
        assert s3_row.id in [m_row.destination_id for m_row in mapping_data]
        assert s3_row.bucket == destination_metadata[i]["bucket"]
        assert s3_row.file_path == destination_metadata[i]["file_path"]
        assert s3_row.data_level == destination_metadata[i]["data_level"]
        assert str(s3_row.batch_id) == destination_metadata[i]["batch_id"]
        assert s3_row.metadata["num_records"] == destination_metadata[i]["metadata"]["num_records"]


def test_rdbms_update_method(config, baku_catalog, reset_baku_db, baku_db):
    lock_query = f"""INSERT INTO {config.env_config['metadata_schema']}.{config.env_config['metadata_lock_table']}
        (lock_key, pipeline_name, pipeline_id, expires_at)
        VALUES ('{baku_catalog.pipeline_lock_key}', '{baku_catalog.pipeline_name}', '{baku_catalog.pipeline_id}', now()+interval '10 minutes')"""  # noqa: B950
    baku_db.execute(lock_query)
    test_value = """[{"partition": "2022-03-11", "event_id": 10}]"""
    baku_catalog.update_rdbms_state(test_value)
    fetch_state = baku_catalog.read_last_fetch_end_value_rdbms_audit_log(
        schema_name="auditing", table_name="audit_log_dml"
    )
    assert fetch_state[0] == date(year=2022, month=3, day=11)
    assert fetch_state[1] == 10


def test_fetch_audit_log_job_state():
    """TODO"""
    pass


def test_run_sql_job_query_hash_methods(config, baku_catalog, reset_baku_db, baku_db):
    """test query hash is correctly returned"""
    expected_query_hash = str(uuid4())
    db_name = "test_db"

    baku_catalog.write_run_sql_job_query_hash(db_name=db_name, query_hash=expected_query_hash)

    query_hash = baku_catalog.fetch_run_sql_job_query_hash()
    assert query_hash is not None
    assert query_hash[0] == expected_query_hash

    new_query_hash = str(uuid4())
    baku_catalog.write_run_sql_job_query_hash(db_name=db_name, query_hash=new_query_hash)
    query_hash = baku_catalog.fetch_run_sql_job_query_hash()
    assert query_hash is not None
    assert query_hash[0] == new_query_hash


def test_postgres_audit_log_migration_read_method(config, baku_catalog, reset_baku_db, baku_db):
    lock_query = f"""INSERT INTO {config.env_config['metadata_schema']}.{config.env_config['metadata_lock_table']}
        (lock_key, pipeline_name, pipeline_id, expires_at)
        VALUES ('{baku_catalog.pipeline_lock_key}', '{baku_catalog.pipeline_name}', '{baku_catalog.pipeline_id}', now()+interval '10 minutes')"""  # noqa: B950
    baku_db.execute(lock_query)

    # first the record produced by ExtractPostgreSQLTableJob for auditing.audit_log_dml writes fetch_end_migration_column
    # next a record from when it's migrated to ExtractPostgreSQLAuditLogJob

    query = f"""
        INSERT INTO baku_catalog.rdbms_catalog (
            pipeline_name, pipeline_id, job_name, job_id, schema_name, table_name,
            fetch_start, fetch_end, fetch_type, num_records, metadata, source_latency, fetch_end_audit_log_migration
         ) VALUES
        ('{baku_catalog.pipeline_name}', '9e10cb1f-6873-4073-82ec-618cd80ca907', '{baku_catalog.job_name}',
         'a4f1c0e9-9c00-4149-8aae-c3191db1f4f5', 'auditing', 'audit_log_dml',
          '2022-04-07 05:48:00.174825+00:00', '2022-04-07 06:52:53.665256+00:00',
           'timestamptz', 2, '{{"db_type": "PostgreSQL"}}',
            '2022-04-07 07:02:03.232332+00:00', '[{{"partition": "2022-04-07", "event_id": 497529771}}]');
    """
    baku_db.execute(query)

    result = baku_catalog.read_last_fetch_end_value_rdbms_audit_log(
        schema_name="auditing", table_name="audit_log_dml", fetch_end_column="fetch_end_audit_log_migration"
    )
    assert result[0] == date(year=2022, month=4, day=7)
    assert result[1] == 497529771

    # second job run
    query = f"""
    INSERT INTO baku_catalog.rdbms_catalog (pipeline_name, pipeline_id, job_name, job_id,
        schema_name, table_name, fetch_start, fetch_end, fetch_type, num_records,
         metadata, source_latency, fetch_end_audit_log_migration) VALUES
    ('{baku_catalog.pipeline_name}', '31dbd2d5-472f-4584-8e1d-9e88af1e3563',
     '{baku_catalog.job_name}', '80bc1133-e651-4a41-b7f6-b7301f30e3ca', 'auditing', 'audit_log_dml',
      '[{{"partition": "2022-04-07", "event_id": 497529771}}]',
       '[{{"partition": "2022-04-07", "event_id": 497614313}}]',
        'partition_date, event_id', 2, '{{"db_type": "PostgreSQL"}}', '2022-04-07 10:26:28.838050+00:00', null);
    """
    baku_db.execute(query)

    result = baku_catalog.read_last_fetch_end_value_rdbms_audit_log(schema_name="auditing", table_name="audit_log_dml")
    assert result[0] == date(year=2022, month=4, day=7)
    assert result[1] == 497614313


def test_s3_catalog_source_file_filter(config, baku_catalog, reset_baku_db, baku_db):
    lock_query = f"""INSERT INTO {config.env_config['metadata_schema']}.{config.env_config['metadata_lock_table']}
        (lock_key, pipeline_name, pipeline_id, expires_at)
        VALUES ('{baku_catalog.pipeline_lock_key}',
         '{baku_catalog.pipeline_name}', '{baku_catalog.pipeline_id}', now() + interval '10 minutes')"""
    baku_db.execute(lock_query)

    s3_prefix = "s3://n26-etl/baku/streams/rdbms/Barium_Audit_Log_Dml/extract-postgresql-table/level_4"
    output_s3_file_paths = [
        f"{s3_prefix}/2022_08_25/public/fee_statement_process/4e2ac5dc62dc646edb15466d2c29874132d0394e/f1.csv.gz",
        f"{s3_prefix}/2022_08_25/partitions/public__fee__2022_05/bcccc865dceee59b34898fde6c43e00203d7ae84/f2.csv.gz",
    ]

    destination_metadata = [
        {
            "catalog_type": "S3",
            "bucket": "n36-etl-test",
            "file_path": fp,
            "data_level": "level_4",
            "batch_id": str(uuid4()),
            "metadata": {"num_records": 10},
        }
        for fp in output_s3_file_paths
    ]
    source_latency = datetime.now()
    source_metadata = {
        "catalog_type": "RDBMS",
        "schema_name": "auditing",
        "table_name": "audit_log_dml",
        "fetch_start": "2020-02-13 16:50:25.611893",
        "fetch_end": "2020-02-18 17:50:25.611893",
        "fetch_type": "timestamp",
        "num_records": 30,
        "metadata": {"db_type": "PostgreSQL"},
        "source_latency": str(source_latency),
    }
    is_success = baku_catalog.write_catalog_entry_partitioned_output(
        source_metadata=source_metadata,
        destination_type="S3",
        destination_metadata=destination_metadata,
        check_pipeline_lock=True,
    )
    assert is_success

    # save the job name and then update to a new name to
    # mimic another job in a different pipeline fetching the files
    source_job_name = baku_catalog.job_name
    baku_catalog.job_name = "next-job"

    all_files = baku_catalog.get_s3_files_to_process(
        source_pipeline_name=baku_catalog.pipeline_name,
        source_job_name=[source_job_name],
        max_files_per_batch=1000,
        max_records_per_batch=10000,
    )

    assert len(all_files) == 2

    filtered_files = baku_catalog.get_s3_files_to_process(
        source_pipeline_name=baku_catalog.pipeline_name,
        source_job_name=[source_job_name],
        max_files_per_batch=10,
        source_file_filter=r"(?<=level_4/\d{4}_\d{2}_\d{2}/)partitions/public\_\_fee\_\_\d{4}_\d{2}(?=/[0-9a-f]{40}/)",
    )
    assert len(filtered_files) == 1
    assert filtered_files[0][2] == output_s3_file_paths[1]


def test_s3_catalog_multiple_source_pipelines(config, baku_catalog, reset_baku_db, baku_db):
    """Test multiple source pipelines in the get_s3_files_to_process catalog method"""
    origin_catalog_handlers = [
        catalog_handler.CatalogHandler(
            env_config=config.env_config,
            db_handler=baku_db,
            pipeline_name=f"Source_Pipeline_{c}",
            pipeline_id=str(uuid4()),
            pipeline_lock_key="test",
            job_name="some-source-job",
            job_id=str(uuid4()),
        )
        for c in range(3)
    ]

    source_latency = datetime.now()
    source_metadata = {
        "catalog_type": "RDBMS",
        "schema_name": "auditing",
        "table_name": "audit_log_dml",
        "fetch_start": "2020-02-13 16:50:25.611893",
        "fetch_end": "2020-02-18 17:50:25.611893",
        "fetch_type": "timestamp",
        "num_records": 30,
        "metadata": {"db_type": "PostgreSQL"},
        "source_latency": str(source_latency),
    }

    # Create multiple source pipeline entries in the catalog
    for origin_catalog_handler in origin_catalog_handlers:
        destination_metadata = [
            {
                "catalog_type": "S3",
                "bucket": "n36-etl-test",
                "file_path": f"file_{uuid4()}.tsv",
                "data_level": "level_3",
                "batch_id": str(uuid4()),
                "metadata": {"num_records": 10},
            }
        ]
        is_success = origin_catalog_handler.write_catalog_entry_partitioned_output(
            source_metadata=source_metadata,
            destination_type="S3",
            destination_metadata=destination_metadata,
            check_pipeline_lock=False,
        )
        assert is_success, "Failed to write entry to Baku catalog"

    # Test case #1: Single source pipeline
    files = baku_catalog.get_s3_files_to_process(
        source_pipeline_name="Source_Pipeline_0",
        source_job_name=["some-source-job"],
        max_files_per_batch=1000,
        max_records_per_batch=10000,
    )
    assert len(files) == 1

    # Test case #2: Multiple source pipelines
    files = baku_catalog.get_s3_files_to_process(
        source_pipeline_name=["Source_Pipeline_0", "Source_Pipeline_1", "Source_Pipeline_2"],
        source_job_name=["some-source-job"],
        max_files_per_batch=1000,
        max_records_per_batch=10000,
    )
    assert len(files) == 3
