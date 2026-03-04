# Python Standard Library
import os
import pathlib

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.pipeline import load_pipeline
from tests.integration.conftest import read_rows


@pytest.mark.parametrize(
    "expected_data",
    [
        [
            {
                # the tokenRequestor is defined
                "event_id": "1",
                "rev_timestamp": "2024-10-01 00:48:01.677519+00:00",
                "tbl_schema": "partitions",
                "tbl_name": "public__transaction_requests__2024_10_01",
                "operation": "U",
                "row_data.id": "17cf7c66-95ed-30c8-99fc-4708918631e1",
                "row_data.updated": "2024-10-01T00:48:01.677462+00:00",
                "row_data.original_message.mptsTransmissionDateTime": "[2024, 10, 1, 2, 48, 1]",
                "row_data.original_message.tokenRequestor.id": "1",
                "row_data.original_message.tokenRequestor.name": "UNKNOWN",
            },
            {
                # the tokenRequestor is null in the source csv file
                "event_id": "2",
                "rev_timestamp": "2024-10-01 00:48:01.677519+00:00",
                "tbl_schema": "partitions",
                "tbl_name": "public__transaction_requests__2024_10_01",
                "operation": "U",
                "row_data.id": "27cf7m66-85ed-30c8-99fc-4708918631e1",
                "row_data.updated": "2024-10-01T00:48:01.677462+00:00",
                "row_data.original_message.mptsTransmissionDateTime": "[2024, 10, 1, 2, 48, 1]",
                "row_data.original_message.tokenRequestor.id": "\\N",
                "row_data.original_message.tokenRequestor.name": "\\N",
            },
            {
                # the tokenRequestor is completely missing in the source csv file
                "event_id": "3",
                "rev_timestamp": "2024-10-01 00:48:01.677519+00:00",
                "tbl_schema": "partitions",
                "tbl_name": "public__transaction_requests__2024_10_01",
                "operation": "U",
                "row_data.id": "37cf7l66-55ed-30c8-99fc-4708918631e1",
                "row_data.updated": "2024-10-01T00:48:01.677462+00:00",
                "row_data.original_message.mptsTransmissionDateTime": "[2024, 10, 1, 2, 48, 1]",
                "row_data.original_message.tokenRequestor.id": "\\N",
                "row_data.original_message.tokenRequestor.name": "\\N",
            },
            {
                # original_message is completely missing in the source csv file
                "event_id": "4",
                "rev_timestamp": "2024-10-01 00:48:01.677519+00:00",
                "tbl_schema": "partitions",
                "tbl_name": "public__transaction_requests__2024_10_01",
                "operation": "U",
                "row_data.id": "47cf7k66-65ed-30c8-99fc-4708918631e1",
                "row_data.updated": "2024-10-01T00:48:01.677462+00:00",
                "row_data.original_message.mptsTransmissionDateTime": "\\N",
                "row_data.original_message.tokenRequestor.id": "\\N",
                "row_data.original_message.tokenRequestor.name": "\\N",
            },
        ]
    ],
)
def test_audit_log_partition_extraction(
    expected_data,
    config,
    logger,
    baku_db,
    baku_s3,
    reset_source_db,
    reset_baku_db,
    load_fixtures_on_source_db,
    external_psql_source,
    baku_catalog,
):
    """Test checks the adamantium decoder, it assumes that there was an audit log pipeline that extracted a data file"""
    current_dir = pathlib.Path(__file__).resolve().parent
    filename = "12b4e064-531b-4c16-844b-718772c6fe87_1727744599249.csv.gz"
    extracted_file = os.path.join(current_dir, filename)
    s3_file_path = (
        f"baku/streams/rdbms/Adamantium_Transaction_Requests/transform-raw-to-csv/level_4/"
        f"2024_11_21/partitions/public__transaction_requests__2024_11_21/{filename}"
    )

    baku_db.execute(
        """
        INSERT INTO baku_catalog.catalog_mapping
            (
             id,
             pipeline_name,
             pipeline_id,
             source_type,
             source_id,
             destination_type,
             destination_id,
             created,
             updated,
             job_id,
             job_name)
        VALUES (
            123,
            'Adamantium_Audit_Log_Test',
            '7ebbccf3-362d-4ac7-803c-56775d413ab2',
            'RDBMS',
            22,
            'S3',
            33,
            '2024-11-05 14:06:56.105947 +00:00',
            '2024-11-05 14:06:56.105947 +00:00',
            '2788a1ef-443b-44c7-8476-58be2310d0e1',
            'extract-postgresql-table'
        );
        """
    )

    fill_s3_catalog = f"""
        INSERT INTO baku_catalog.s3_catalog
        (
            id,
            pipeline_name,
            pipeline_id,
            bucket,
            file_path,
            data_level,
            metadata,
            created,
            updated,
            job_id,
            job_name,
            batch_id,
            source_type,
            label,
            is_active
        )
        VALUES
            (
             33,
             'Adamantium_Audit_Log_Test',
             '7ebbccf3-362d-4ac7-803c-56775d413ab2',
             'n26-etl',
             's3://n26-etl-local/{s3_file_path}',
             'level_3',
             '{{"format": "csv", "fetch_end": "2024-11-20 17:43:47.669865+00:00", "num_records": 49768, "content_length": null}}',
             '2024-11-05 14:06:56.105947 +00:00',
             '2024-11-05 14:06:56.105947 +00:00',
             '2788a1ef-443b-44c7-8476-58be2310d0e1',
             'extract-postgresql-table',
             '349c2279-6a2a-4172-b698-d39e5422d628',
             'S3',
             NUll,
             true
        );
        """
    # fake the preceding audit log pipeline run: create entries in the catalog
    baku_db.execute(fill_s3_catalog)
    # fake the preceding audit log pipeline run: upload the audit log file
    baku_s3.client.upload_file(extracted_file, baku_s3.bucket_name, s3_file_path)
    pipeline_path = pathlib.Path(__file__).parent
    pipeline = load_pipeline(
        pipeline_path=f"{pipeline_path}/pipeline_audit_log_import_adamantium.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    pipeline.run()

    transformed_files = baku_catalog.get_s3_files_to_process(
        source_pipeline_name=pipeline.pipeline_config["name"],
        source_job_name=["transform-raw-to-csv"],
        max_files_per_batch=pipeline.pipeline_config["jobs"]["transform-raw-to-csv"]["params"]["max_files_per_batch"],
        max_records_per_batch=pipeline.pipeline_config["jobs"]["transform-raw-to-csv"]["params"][
            "max_records_per_batch"
        ],
    )
    data = list(read_rows(baku_s3, "\t", transformed_files))
    data_without_batch_id = [{k: v for k, v in d.items() if k != "batch_id"} for d in data]
    assert data_without_batch_id == expected_data
