# Python Standard Library
import pathlib
import uuid
from datetime import datetime, timedelta

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import state
from baku.pipeline import load_pipeline
from tests.integration.conftest import _alter_table_add_varchar_column, _populate_table


def _get_table_oid(db_conn, schema: str, table: str) -> int:
    return int(
        list(
            db_conn.execute(
                f"""
                SELECT c.oid
                FROM pg_catalog.pg_class c
                JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = '{schema}'
                  AND c.relname = '{table}'
                  AND c.relkind = 'r';
                """
            )
        )[0][0][0]
    )


@pytest.mark.parametrize(
    "test_set",
    [
        {  # scenario: catalog entry doesn't exist, correction needed more than 20x
            "sys_tables": [
                {
                    "schema_name": "public",
                    "table_name": "stl_load_errors",
                    "columns": [
                        "session",
                        "colname",
                        "raw_field_value",
                        "type",
                        "starttime",
                        "col_length",
                        "tbl",
                        "err_code",
                    ],
                    "values": [
                        "1073797746",
                        "first_name",
                        "ThisIsAVeryVeryBigNameICantExplainHowLong",
                        "varchar",
                        datetime.now(tz=None).strftime("%Y-%m-%d %H:%M:%S.%f"),
                        "8",
                        "1",
                        "1204",
                    ],
                },
            ],
            "column_len": 8,
            "column_name": "first_name",
            "actual_len": 41,
            "applied_len": 64,
            "catalog_entries": [],
        },
        {  # scenario: catalog entry doesn't exist, correction needed
            "sys_tables": [
                {
                    "schema_name": "public",
                    "table_name": "stl_load_errors",
                    "columns": [
                        "session",
                        "colname",
                        "raw_field_value",
                        "type",
                        "starttime",
                        "col_length",
                        "tbl",
                        "err_code",
                    ],
                    "values": [
                        "1073797746",
                        "first_name",
                        ("A" * 1025)[:1024],  # stripped to 1024, actual value 1025 chars
                        "varchar",
                        datetime.now(tz=None).strftime("%Y-%m-%d %H:%M:%S.%f"),
                        "512",
                        "1",
                        "1204",
                    ],
                },
            ],
            "column_len": 512,
            "column_name": "first_name",
            "actual_len": 1024,
            "applied_len": 2048,
            "catalog_entries": [],
        },
        {  # scenario: catalog entry already exists, but error happens again
            "sys_tables": [
                {
                    "schema_name": "public",
                    "table_name": "stl_load_errors",
                    "columns": [
                        "session",
                        "colname",
                        "raw_field_value",
                        "type",
                        "starttime",
                        "col_length",
                        "tbl",
                        "err_code",
                    ],
                    "values": [
                        "1073797746",
                        "first_name",
                        ("A" * 1025)[:1024],  # stripped to 1024, actual value 1025 chars
                        "varchar",
                        (datetime.now(tz=None) + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S.%f"),
                        "1024",
                        "1",
                        "1204",
                    ],
                },
            ],
            "column_len": 1024,
            "column_name": "first_name",
            "actual_len": 1024,
            "applied_len": 2048,
            "catalog_entries": [
                {
                    "table_schema": "public",
                    "table_name": "test_table",
                    "column_name": "first_name",
                    "applied_character_maximum_length": 1024,
                    "original_character_maximum_length": 1024,
                    "actual_character_maximum_length": 512,
                    "pipeline_name": "Test_Varchar_Lengths_Extension",
                    "pipeline_id": uuid.uuid4(),
                    "job_name": "check-varchar-lengths",
                    "job_id": uuid.uuid4(),
                }
            ],
        },
        {  # scenario: catalog entry already exists, no need for correction
            "sys_tables": [
                {
                    "schema_name": "public",
                    "table_name": "stl_load_errors",
                    "columns": [
                        "session",
                        "colname",
                        "raw_field_value",
                        "type",
                        "starttime",
                        "col_length",
                        "tbl",
                        "err_code",
                    ],
                    "values": [
                        "1073797746",
                        "first_name",
                        ("A" * 1025)[:1024],  # stripped to 1025, actual value 1025 chars
                        "varchar",
                        (datetime.now(tz=None)).strftime("%Y-%m-%d %H:%M:%S.%f"),
                        "512",
                        "1",
                        "1204",
                    ],
                },
            ],
            "column_len": 1024,
            "column_name": "first_name",
            "actual_len": 512,
            "applied_len": None,
            "catalog_entries": [
                {
                    "table_schema": "public",
                    "table_name": "test_table",
                    "column_name": "first_name",
                    "applied_character_maximum_length": 1024,
                    "original_character_maximum_length": 1024,
                    "actual_character_maximum_length": 512,
                    "pipeline_name": "Test_Varchar_Lengths_Extension",
                    "pipeline_id": uuid.uuid4(),
                    "job_name": "check-varchar-lengths",
                    "job_id": uuid.uuid4(),
                }
            ],
        },
        {  # scenario: catalog entry already exists, but error value limited to 1024 chars
            "sys_tables": [
                {
                    "schema_name": "public",
                    "table_name": "stl_load_errors",
                    "columns": [
                        "session",
                        "colname",
                        "raw_field_value",
                        "type",
                        "starttime",
                        "col_length",
                        "tbl",
                        "err_code",
                    ],
                    "values": [
                        "1073797746",
                        "first_name",
                        ("A" * 1025)[:1024],  # stripped to 1024, actual value 2512 chars
                        "varchar",
                        (datetime.now(tz=None) + timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S.%f"),
                        "2048",
                        "1",
                        "1204",
                    ],
                },
            ],
            # * unfortunately the column raw_field_value in stl_load_errors can contain at max 1024 chars
            "column_len": 2048,
            "column_name": "first_name",
            "actual_len": 2048,  # *
            "applied_len": 4096,
            "catalog_entries": [
                {
                    "table_schema": "public",
                    "table_name": "test_table",
                    "column_name": "first_name",
                    "applied_character_maximum_length": 2048,
                    "original_character_maximum_length": 1024,
                    "actual_character_maximum_length": 1025,
                    "pipeline_name": "Test_Varchar_Lengths_Extension",
                    "pipeline_id": uuid.uuid4(),
                    "job_name": "check-varchar-lengths",
                    "job_id": uuid.uuid4(),
                }
            ],
        },
    ],
)
def test_redshift_varchar_length_extension_job(
    test_set,
    config,
    logger,
    reset_baku_db,
    setup_and_reset_db,
    redshift_dwh,
    baku_db,
    baku_catalog,
):
    test_schema = "public"
    test_table = "test_table"

    with setup_and_reset_db(
        redshift_dwh,
        schema="public",
    ):
        for entry in test_set["catalog_entries"]:
            baku_db.execute(
                f"""
                INSERT INTO baku_catalog.redshift_varchar_lengths_catalog (
                    pipeline_id,
                    pipeline_name,
                    job_id,
                    job_name,
                    table_schema,
                    table_name,
                    column_name,
                    applied_character_maximum_length,
                    original_character_maximum_length,
                    actual_character_maximum_length
                ) values (
                    '{entry["pipeline_id"]}',
                    '{entry["pipeline_name"]}',
                    '{entry["job_id"]}',
                    '{entry["job_name"]}',
                    '{entry["table_schema"]}',
                    '{entry["table_name"]}',
                    '{entry["column_name"]}',
                    '{entry["applied_character_maximum_length"]}',
                    '{entry["original_character_maximum_length"]}',
                    '{entry["actual_character_maximum_length"]}'
                );
                """
            )

        # Add column and populate table with test values
        _alter_table_add_varchar_column(
            db_conn=redshift_dwh,
            schema=test_schema,
            table=test_table,
            column=test_set["column_name"],
            varchar_length=test_set["column_len"],
        )

        test_table_oid = _get_table_oid(redshift_dwh, schema=test_schema, table=test_table)

        # Populate sys tables with test values
        for table in test_set["sys_tables"]:
            columns = list(table["columns"])
            values = list(table["values"])

            if table["table_name"] == "stl_load_errors":
                tbl_idx = columns.index("tbl")
                values[tbl_idx] = str(test_table_oid)

            _populate_table(
                db_conn=redshift_dwh,
                schema=table["schema_name"],
                table=table["table_name"],
                columns=columns,
                values=values,
            )

        # run pipeline
        pipeline = load_pipeline(
            pipeline_path=pathlib.Path(__file__).parent / "test-varchar-length-extension.yaml",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )
        pipeline_result = pipeline.run()

        assert pipeline_result["state"] == state.SUCCESS, f"Unexpected pipeline result{pipeline_result['state']}"

        # 1. check if a new record has been added to the catalog
        catalog_records = list(
            baku_db.execute(
                """
                SELECT
                    table_schema,
                    table_name,
                    column_name,
                    original_character_maximum_length,
                    applied_character_maximum_length,
                    actual_character_maximum_length
                FROM baku_catalog.redshift_varchar_lengths_catalog
                ORDER BY created DESC;
                """
            )
        )

        # 2. check if the column type has been changed
        column_len = list(
            redshift_dwh.execute(
                f"""
                    SELECT character_maximum_length
                    FROM information_schema.columns
                    WHERE table_schema = '{test_schema}'
                        AND table_name = '{test_table}'
                        AND column_name = 'first_name';
                """
            )
        )[0][0][0]

        if test_set["applied_len"] is not None:
            # Check if there is only 1 record in the catalog
            assert len(catalog_records[0]) == 1 + len(test_set["catalog_entries"])
            assert catalog_records[0][0] == (
                "public",
                "test_table",
                test_set["column_name"],
                test_set["column_len"],
                test_set["applied_len"],
                test_set["actual_len"],
            )
            # Check if the column length has been changed
            assert column_len == test_set["applied_len"]


@pytest.mark.parametrize(
    "test_set",
    [
        {  # Test case #1: there is an error on stl_load_errors related to a landing table,
            #               job extends lengths in 3 merge pattern tables
            "sys_tables": [
                {
                    "schema_name": "public",
                    "table_name": "stl_load_errors",
                    "columns": [
                        "session",
                        "colname",
                        "raw_field_value",
                        "type",
                        "starttime",
                        "col_length",
                        "tbl",
                        "err_code",
                    ],
                    "values": [
                        "1073797746",
                        "small_varchar_column",
                        "ThisIsAVeryVeryBigNameICantExplainHowLong",
                        "varchar",
                        datetime.now(tz=None).strftime("%Y-%m-%d %H:%M:%S.%f"),
                        "8",
                        "1",
                        "1204",
                    ],
                },
            ],
            "column_name": "small_varchar_column",
            "actual_len": 41,
            "applied_len": 64,
        },
    ],
)
def test_redshift_varchar_length_extension_job_merge_pattern_tables(
    test_set,
    config,
    logger,
    reset_baku_db,
    setup_and_reset_db,
    redshift_dwh,
    baku_db,
    baku_catalog,
):
    with setup_and_reset_db(redshift_dwh, schema="public"):
        landing_table_oid = _get_table_oid(redshift_dwh, schema="public", table="test_table_merge_pattern_landing")

        # Populate sys tables with test values
        for table in test_set["sys_tables"]:
            columns = list(table["columns"])
            values = list(table["values"])

            if table["table_name"] == "stl_load_errors":
                tbl_idx = columns.index("tbl")
                values[tbl_idx] = str(landing_table_oid)

            _populate_table(
                db_conn=redshift_dwh,
                schema=table["schema_name"],
                table=table["table_name"],
                columns=columns,
                values=values,
            )

        # run pipeline
        pipeline = load_pipeline(
            pipeline_path=pathlib.Path(__file__).parent / "test-varchar-length-extension.yaml",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )
        pipeline_result = pipeline.run()

        assert pipeline_result["state"] == state.SUCCESS, f"Unexpected pipeline result{pipeline_result['state']}"

        # 1. check if a 3 record have been added to the catalog
        catalog_records_total = list(
            baku_db.execute(
                """
                SELECT
                    table_schema,
                    table_name,
                    column_name,
                    original_character_maximum_length,
                    applied_character_maximum_length,
                    actual_character_maximum_length
                FROM baku_catalog.redshift_varchar_lengths_catalog
                ORDER BY created DESC;
                """
            )
        )[0]

        assert len(catalog_records_total) == 3  # records for _landing, _history, _current tables

        table_schema = catalog_records_total[0][0]
        base_table_name = catalog_records_total[0][1][:-8]
        for table_suffix in ("_landing", "_history", "_current"):
            # 2. check if a new record has been added to the catalog
            catalog_records = list(
                baku_db.execute(
                    f"""
                    SELECT 1
                    FROM baku_catalog.redshift_varchar_lengths_catalog
                    WHERE table_schema = '{table_schema}'
                        AND table_name = '{base_table_name + table_suffix}'
                        AND column_name = '{test_set['column_name']}'
                        AND applied_character_maximum_length = '{test_set['applied_len']}';
                    """
                )
            )[0]
            assert len(catalog_records) == 1

            # 3. check if the column type has been changed
            column_len = list(
                redshift_dwh.execute(
                    f"""
                    SELECT 1
                    FROM information_schema.columns
                    WHERE table_schema = '{table_schema}'
                        AND table_name = '{base_table_name + table_suffix}'
                        AND column_name = '{test_set['column_name']}'
                        AND character_maximum_length = '{test_set['applied_len']}';
                    """
                )
            )[0]
            assert len(column_len) == 1
