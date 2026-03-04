# Python Standard Library
import pathlib

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import state
from baku.pipeline import load_pipeline
from tests.integration.conftest import _alter_table_add_varchar_column, _populate_table


@pytest.mark.parametrize(
    "test_set",
    [
        # Test case #1 - Change column len from 2048 to 32
        {
            "pipeline": "test-varchar-length-reduction.yaml",
            "varchar_length_threshold": 1024,
            "minimal_rows_in_table": 1,
            "column_len": 2048,
            "column_name": "office",
            "values": ["Michael Scott", "Dwight Schrute", "Toby Flenderson"],  # longest string - 15
            "actual_len": 15,
            "applied_len": 32,
        },
        # Test case #2 - No changes because a table has 4 records but minimal is 5
        {
            "pipeline": "test-varchar-length-reduction.yaml",
            "varchar_length_threshold": 1024,
            "minimal_rows_in_table": 5,
            "column_len": 2048,
            "column_name": "silicon_valley",
            "values": ["Richard Hendricks", "Erlich Bachman", "Bertram Gilfoyle", "Monica Hall"],
            "actual_len": None,
            "applied_len": None,
        },
        # Test case #3 - No changes because the longest value in the column is close to big enough
        {
            "pipeline": "test-varchar-length-reduction.yaml",
            "varchar_length_threshold": 1024,
            "minimal_rows_in_table": 2,
            "column_len": 2048,
            "column_name": "scrubs",
            "values": [
                "A" * 2046,  # longest string - 2046
                "John Dorian",
                "Elliot Reid",
            ],
            "actual_len": 2046,
            "applied_len": 2048,
        },
        # Test case #4 - Column is filled with the Null values so the job should apply a default VARCHAR len
        {
            "pipeline": "test-varchar-length-reduction.yaml",
            "varchar_length_threshold": 8,
            "minimal_rows_in_table": 0,
            "column_len": 2048,
            "column_name": "dark",
            "values": [None, None, None],
            "actual_len": None,
            "applied_len": 256,
        },
        # Test case #5 - Column length is lower than VARCHAR threshold so test should skip this table
        {
            "pipeline": "test-varchar-length-reduction.yaml",
            "varchar_length_threshold": 1024,
            "minimal_rows_in_table": 1,
            "column_len": 1023,
            "column_name": "friends",
            "values": ["Joey Tribbiani", "Phoebe Buffay"],
            "actual_len": None,
            "applied_len": None,
        },
        # Test case #6 - Table matches exclusion criteria
        {
            "pipeline": "test-varchar-length-reduction-table-exclusion.yaml",
            "varchar_length_threshold": 1024,
            "minimal_rows_in_table": 1,
            "column_len": 2048,
            "column_name": "topgun",
            "values": ["Maverick", "Iceman", "Phoenix", "Hangman", "Bob"],
            "actual_len": None,
            "applied_len": None,
        },
    ],
)
def test_redshift_varchar_length_reduction_job(
    test_set,
    config,
    logger,
    reset_baku_db,
    setup_and_reset_db,
    redshift_dwh,
    baku_db,
    baku_catalog,
):
    test_schema_name = "test_schema"
    test_table_name = "test_table"

    with setup_and_reset_db(
        redshift_dwh,
        schema=test_schema_name,
    ):
        # Add column and populate table with test values
        _alter_table_add_varchar_column(
            db_conn=redshift_dwh,
            schema=test_schema_name,
            table=test_table_name,
            column=test_set["column_name"],
            varchar_length=test_set["column_len"],
        )

        _populate_table(
            db_conn=redshift_dwh,
            schema=test_schema_name,
            table=test_table_name,
            columns=[test_set["column_name"]],
            values=test_set["values"],
            standalone_column=True,
        )

        # run pipeline
        pipeline = load_pipeline(
            pipeline_path=pathlib.Path(__file__).parent / test_set["pipeline"],
            pipeline_parameters={},
            config=config,
            logger=logger,
        )

        for job_param in ("varchar_length_threshold", "minimal_rows_in_table"):
            pipeline.pipeline_config["jobs"]["check-varchar-lengths"]["params"][job_param] = test_set[job_param]

        pipeline_result = pipeline.run()

        assert pipeline_result["state"] == state.SUCCESS, f"Unexpected pipeline result: {pipeline_result['state']}"

        # 1. check if a new record has been added to the catalog
        catalog_records = list(
            baku_db.execute(
                """
                SELECT
                    table_schema,
                    table_name,
                    column_name,
                    original_character_maximum_length,
                    actual_character_maximum_length,
                    applied_character_maximum_length
                FROM baku_catalog.redshift_varchar_lengths_catalog;
                """
            )
        )

        # 2. check if the column type has been changed
        column_len = list(
            redshift_dwh.execute(
                f"""
                SELECT character_maximum_length
                FROM information_schema.columns
                WHERE table_schema = '{test_schema_name}'
                AND table_name = '{test_table_name}'
                AND column_name = '{test_set['column_name']}';
                """
            )
        )[0][0][0]

        if test_set["applied_len"] is not None:
            # Check if there is only 1 record in the catalog
            try:
                assert len(catalog_records[0]) == 1
            except IndexError as exc:
                raise AssertionError("Expected 1 record but the catalog is empty") from exc
            # Check if the record in the catalog matches the expected values
            assert catalog_records[0][0] == (
                test_schema_name,
                test_table_name,
                test_set["column_name"],
                test_set["column_len"],
                test_set["actual_len"],
                test_set["applied_len"],
            )
            # Check if the column length has been changed
            assert column_len == test_set["applied_len"]
        else:
            # Check if there is no any record in the catalog since no changes applied
            assert not catalog_records

            # Check if the column length hasn't been changed
            assert column_len == test_set["column_len"]


@pytest.mark.parametrize(
    "test_set",
    [
        # Test case #1 - Check if a second run doesn't apply any change
        {
            "varchar_length_threshold": 1024,
            "minimal_rows_in_table": 2,
            "column_len": 8096,
            "column_name": "scrubs",
            "values": [
                "A" * 2046,  # longest string - 2046
                "John Dorian",
                "Elliot Reid",
            ],
        },
    ],
)
def test_redshift_varchar_length_reduction_job_two_consecutive_runs(
    test_set,
    config,
    logger,
    reset_baku_db,
    setup_and_reset_db,
    redshift_dwh,
    baku_db,
    baku_catalog,
):
    test_schema_name = "test_schema"
    test_table_name = "test_table"

    with setup_and_reset_db(
        redshift_dwh,
        schema=test_schema_name,
    ):
        # Add column and populate table with test values
        _alter_table_add_varchar_column(
            db_conn=redshift_dwh,
            schema=test_schema_name,
            table=test_table_name,
            column=test_set["column_name"],
            varchar_length=test_set["column_len"],
        )

        _populate_table(
            db_conn=redshift_dwh,
            schema=test_schema_name,
            table=test_table_name,
            columns=[test_set["column_name"]],
            values=test_set["values"],
            standalone_column=True,
        )

        # run pipeline
        pipeline = load_pipeline(
            pipeline_path=pathlib.Path(__file__).parent / "test-varchar-length-reduction.yaml",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )

        for job_param in ("varchar_length_threshold", "minimal_rows_in_table"):
            pipeline.pipeline_config["jobs"]["check-varchar-lengths"]["params"][job_param] = test_set[job_param]

        pipeline_result_1st_run = pipeline.run()
        assert (
            pipeline_result_1st_run["state"] == state.SUCCESS
        ), f"Unexpected pipeline result: {pipeline_result_1st_run['state']}"
        pipeline_result_2nd_run = pipeline.run()
        assert (
            pipeline_result_2nd_run["state"] == state.SUCCESS
        ), f"Unexpected pipeline result: {pipeline_result_2nd_run['state']}"

        catalog_records_num = list(
            baku_db.execute("SELECT count(1) as num_records FROM baku_catalog.redshift_varchar_lengths_catalog;")
        )[0][0][0]

        # Check if only 1 record has been added
        assert catalog_records_num == 1


@pytest.mark.parametrize(
    "test_set",
    [
        # Test case #1 - Need to change _history table. It causes changes in _landing table
        {
            "pipeline": "test-varchar-length-reduction.yaml",
            "test_table_name": "test_table_merge_pattern",
            "what_tables_to_populate": ["_history"],
            "varchar_length_threshold": 1024,
            "minimal_rows_in_table": 1,
            "column_len": 2048,
            "column_name": "office",
            "values": ["Michael Scott", "Dwight Schrute", "Toby Flenderson"],  # longest string - 15
            "actual_len": 15,
            "applied_len": 32,
            "expected_records_in_catalog": 2,
        },
        # Test case #2 - Need to change _current table. It causes changes in _landing table
        {
            "pipeline": "test-varchar-length-reduction.yaml",
            "test_table_name": "test_table_merge_pattern",
            "what_tables_to_populate": ["_current"],
            "varchar_length_threshold": 1024,
            "minimal_rows_in_table": 1,
            "column_len": 2048,
            "column_name": "office",
            "values": ["Michael Scott", "Dwight Schrute", "Toby Flenderson"],  # longest string - 15
            "actual_len": 15,
            "applied_len": 32,
            "expected_records_in_catalog": 2,
        },
        # Test case #3 - Need to change _current / _history tables. It causes changes in _landing table and not fails
        {
            "pipeline": "test-varchar-length-reduction.yaml",
            "test_table_name": "test_table_merge_pattern",
            "what_tables_to_populate": ["_current", "_history"],
            "varchar_length_threshold": 1024,
            "minimal_rows_in_table": 1,
            "column_len": 2048,
            "column_name": "office",
            "values": ["Michael Scott", "Dwight Schrute", "Toby Flenderson"],  # longest string - 15
            "actual_len": 15,
            "applied_len": 32,
            "expected_records_in_catalog": 3,
        },
    ],
)
def test_redshift_varchar_length_reduction_job_merge_pattern_tables(
    test_set,
    config,
    logger,
    reset_baku_db,
    setup_and_reset_db,
    redshift_dwh,
    baku_db,
    baku_catalog,
):
    test_schema_name = "test_schema"
    table_suffixes = test_set["what_tables_to_populate"] + ["_landing"]

    with setup_and_reset_db(
        redshift_dwh,
        schema=test_schema_name,
    ):
        for table_suffix in table_suffixes:
            # Add column and populate table with test values
            _alter_table_add_varchar_column(
                db_conn=redshift_dwh,
                schema=test_schema_name,
                table=test_set["test_table_name"] + table_suffix,
                column=test_set["column_name"],
                varchar_length=test_set["column_len"],
            )

            if table_suffix == "_landing":
                # keep landing table empty
                continue

            _populate_table(
                db_conn=redshift_dwh,
                schema=test_schema_name,
                table=test_set["test_table_name"] + table_suffix,
                columns=[test_set["column_name"]],
                values=test_set["values"],
                standalone_column=True,
            )

        # run pipeline
        pipeline = load_pipeline(
            pipeline_path=pathlib.Path(__file__).parent / test_set["pipeline"],
            pipeline_parameters={},
            config=config,
            logger=logger,
        )

        for job_param in ("varchar_length_threshold", "minimal_rows_in_table"):
            pipeline.pipeline_config["jobs"]["check-varchar-lengths"]["params"][job_param] = test_set[job_param]

        pipeline_result = pipeline.run()

        assert pipeline_result["state"] == state.SUCCESS, f"Unexpected pipeline result: {pipeline_result['state']}"

        # 1. check if a expected records have been added to the catalog
        catalog_records_total = list(
            baku_db.execute(
                """
                SELECT
                    table_schema,
                    table_name,
                    column_name,
                    original_character_maximum_length,
                    actual_character_maximum_length,
                    applied_character_maximum_length
                FROM baku_catalog.redshift_varchar_lengths_catalog;
                """
            )
        )[0]

        assert len(catalog_records_total) == test_set["expected_records_in_catalog"]

        for table_suffix in table_suffixes:
            # 2. check if a new record has been added to the catalog
            catalog_records = list(
                baku_db.execute(
                    f"""
                    SELECT 1
                    FROM baku_catalog.redshift_varchar_lengths_catalog
                    WHERE table_schema = '{test_schema_name}'
                        AND table_name = '{test_set['test_table_name'] + table_suffix}'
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
                    WHERE table_schema = '{test_schema_name}'
                        AND table_name = '{test_set['test_table_name'] + table_suffix}'
                        AND column_name = '{test_set['column_name']}'
                        AND character_maximum_length = '{test_set['applied_len']}';
                    """
                )
            )[0]
            assert len(column_len) == 1
