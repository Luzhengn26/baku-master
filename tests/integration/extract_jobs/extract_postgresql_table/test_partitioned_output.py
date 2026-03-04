# Python Standard Library
import itertools
import pathlib

# Baku Dependencies
from baku.jobs.transform_raw_file.decoders.decode_csv import decode as decode_csv
from baku.pipeline import load_pipeline

""" The TransformRawFileJob is not related to this test but it's a common job used to read CSV files.
    This test uses the same CSV decoder to make sure it will read the file in the same way
    other jobs in Baku would.

    TODO: The CSV decoding could be a more generic module outside the TransformRawFileJob.
"""


def test_partitioned_output(
    config, logger, baku_db, baku_s3, reset_baku_db, write_source_db_data, source_table_columns, audit_log_test_data
):
    """Test ExtractPostgreSQLTableJob output partitioning works and that output data is valid"""
    current_path = pathlib.Path(__file__).parent

    # Run a test pipeline with the extract job
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/pipeline_from_psql_table_to_s3.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    pipeline.pipeline_config["jobs"]["extract-postgresql-test-table"]["params"]["output"]["partition_keys"] = [
        "tbl_name"
    ]
    pipeline.pipeline_config["jobs"]["extract-postgresql-test-table"]["params"]["output"]["partition_count_limit"] = 100
    pipeline.run()

    # Get output path from the catalog.
    files = baku_db.execute(
        f"""
            SELECT file_path
            FROM baku_catalog.s3_catalog
            WHERE pipeline_id = '{pipeline.id}';
        """
    )
    files = list(files)[0]
    # Read output and compare with espected results.
    s3_content = []
    for file in files:
        file_path = file[0]
        with baku_s3.open(uri=file_path) as output:
            next(output)  # Skip header
            for line in output:
                parsed, run_time = decode_csv(
                    msg=line.encode("ascii"),
                    delimiter="\t",
                    nullchar="\\N",
                    fields=source_table_columns,
                    quotechar='"',
                    quoting=0,
                )
                s3_content += [parsed]

    s3_content = sorted(s3_content, key=lambda row: int(row["event_id"]))

    # 10 records in the fixtures partitioned by tbl_name and with count_limit=3
    # per partition generates 5 files.
    assert len(files) == 4
    assert s3_content == audit_log_test_data

    # double check the catalog is correct
    query = (
        f"SELECT * FROM {config.env_config['catalog_schema']}.{config.env_config['catalog_mapping_table']} "
        f"WHERE pipeline_id = '{pipeline.id}' ORDER BY id ASC;"
    )
    db_iter = baku_db.execute(query)
    mapping_data = list(itertools.chain.from_iterable(db_iter))

    query = (
        f"SELECT * FROM {config.env_config['catalog_schema']}.{config.env_config['rdbms_catalog_table']} "
        f"WHERE pipeline_id = '{pipeline.id}' ORDER BY id ASC;"
    )
    db_iter = baku_db.execute(query)
    rdbms_catalog_data = list(itertools.chain.from_iterable(db_iter))

    query = (
        f"SELECT * FROM {config.env_config['catalog_schema']}.{config.env_config['s3_catalog_table']} "
        f"WHERE pipeline_id = '{pipeline.id}' ORDER BY id ASC;"
    )
    db_iter = baku_db.execute(query)
    s3_catalog_data = list(itertools.chain.from_iterable(db_iter))

    assert len(mapping_data) == 4
    assert len(rdbms_catalog_data) == 1
    assert len(s3_catalog_data) == 4
