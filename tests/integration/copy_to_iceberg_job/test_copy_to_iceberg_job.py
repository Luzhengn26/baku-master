# Python Standard Library
import pathlib
from datetime import date, datetime
from os import getenv

# Third Party Dependencies
import psycopg2.extras
import pyarrow as pa
import pytest

# Baku Dependencies
from baku.pipeline import load_pipeline
from baku.state import SUCCESS

DEFAULT_TEST_SCHEMA = pa.schema(
    [
        pa.field("_c1", pa.large_string()),
        pa.field("_c2", pa.large_string()),
        pa.field("_c3", pa.large_string()),
        pa.field("_c4.foo", pa.large_string()),
        pa.field("created_date", pa.date32()),
        # Removes timezone while keeping the precision. Mimics TIMESTAMP limitation in Athena DDLs
        pa.field("created_ts", pa.timestamp("us")),
        pa.field("observation_end", pa.int64()),
        pa.field("etl_updated", pa.timestamp("us")),
    ]
)


def create_test_schema_dynamically(param_list):
    input_schema_fields = []
    for field in param_list["fields"]:
        if field == "created_date":
            input_schema_fields.append(pa.field(field, pa.date32()))
        elif field == "created_ts":
            input_schema_fields.append(pa.field(field, pa.timestamp("us")))
        elif field == "observation_end":
            input_schema_fields.append(pa.field(field, pa.int64()))
        else:
            input_schema_fields.append(pa.field(field, pa.large_string()))
    input_schema_fields.append(pa.field("etl_updated", pa.timestamp("us")))
    input_schema: pa.Schema = pa.schema(input_schema_fields)
    return input_schema


@pytest.mark.parametrize(
    "table_name, input_params, output_params, iceberg_input_params, iceberg_output_params, expected_shape, expected_output",
    [
        (  # Should run on transform files with header same structure as in transform job output
            "table_with_original_schema",
            # transform job setup
            {"header": True, "fields": ["_c1", "_c2", "_c3", "_c4", "created_date", "created_ts", "observation_end"]},
            {
                "header": True,
                "fields": ["_c1", "_c2", "_c3", "_c4.foo", "created_date", "created_ts", "observation_end"],
            },
            # iceberg input and output.  Fields are omitted to use column names from CSV
            {"header": True, "fields": None},
            None,
            # output
            (5, 8),
            {
                "_c1": ["1", "1", "1", "1", None],
                "_c2": ["2", "2", "2", None, "2"],
                "_c3": ["Event.remove", "Event.remove", None, "Event.update", "Event.insert"],
                "_c4.foo": ["bar", "bar", "bar", "bar", "bar"],
                "created_date": [
                    date(2024, 11, 24),
                    date(2024, 11, 24),
                    date(2024, 11, 24),
                    date(2024, 11, 24),
                    date(2024, 11, 25),
                ],
                "created_ts": [
                    datetime(2024, 11, 24, 10, 18, 9, 106892),
                    datetime(2024, 11, 24, 10, 18, 9, 106892),
                    datetime(2024, 11, 24, 12, 18, 9, 106892),
                    datetime(2024, 11, 24, 12, 18, 9, 106892),
                    datetime(2024, 11, 25, 14, 18, 9, 106892),
                ],
                "observation_end": [20230809, 20230809, 20230809, 20230809, 20230809],
            },
        ),
        (  # Should run on transform files with header but using custom schema and column renaming
            # (with additional reordering if needed)
            "table_with_renamed_columns",
            # transform job setup
            {"header": True, "fields": ["_c1", "_c2", "_c3", "_c4", "created_date", "created_ts", "observation_end"]},
            {"header": True, "fields": ["_c1", "_c2", "_c3", "_c4.foo"]},
            # iceberg input and output. Rename columns by using new field names and renaming columns set to True
            {"header": True, "fields": None},
            {"rename_columns": True, "fields": ["_c1", "_c2", "_c3_new", "_c4_new"]},
            # output
            (5, 5),
            {
                "_c1": ["1", "1", "1", "1", None],
                "_c2": ["2", "2", "2", None, "2"],
                "_c3_new": ["Event.remove", "Event.remove", None, "Event.update", "Event.insert"],
                "_c4_new": ["bar", "bar", "bar", "bar", "bar"],
            },
        ),
        (  # Should run on transform files and being able to import column without order
            "table_with_reordered_schema",
            # transform job setup
            {"header": True, "fields": ["_c1", "_c2", "_c3", "_c4"]},
            {"header": True, "fields": ["_c1", "_c2", "_c3", "_c4.foo"]},
            # iceberg input and output.  Fields are omitted to use column names from CSV
            {"header": True, "fields": None},
            {"fields": ["_c4.foo", "_c2", "_c1", "_c3"]},
            # output
            (5, 5),
            {
                "_c1": ["1", "1", "1", "1", None],
                "_c2": ["2", "2", "2", None, "2"],
                "_c3": ["Event.remove", "Event.remove", None, "Event.update", "Event.insert"],
                "_c4.foo": ["bar", "bar", "bar", "bar", "bar"],
            },
        ),
        (  # Should run on transform files and being able to import column without order
            "table_with_original_order",
            # transform job setup
            {"header": True, "fields": ["_c1", "_c2", "_c3", "_c4", "created_date", "created_ts"]},
            {"header": True, "fields": ["_c1", "_c2", "_c3", "_c4.foo", "created_date", "created_ts"]},
            # iceberg input and output
            {"header": True, "fields": None},
            {"fields": ["created_ts", "_c2", "_c1", "_c3", "_c4.foo"]},
            # output
            (5, 6),
            {
                "_c1": ["1", "1", "1", "1", None],
                "_c2": ["2", "2", "2", None, "2"],
                "_c3": ["Event.remove", "Event.remove", None, "Event.update", "Event.insert"],
                "_c4.foo": ["bar", "bar", "bar", "bar", "bar"],
                "created_ts": [
                    datetime(2024, 11, 24, 10, 18, 9, 106892),
                    datetime(2024, 11, 24, 10, 18, 9, 106892),
                    datetime(2024, 11, 24, 12, 18, 9, 106892),
                    datetime(2024, 11, 24, 12, 18, 9, 106892),
                    datetime(2024, 11, 25, 14, 18, 9, 106892),
                ],
            },
        ),
        (  # Should run on transform files and being able to import less columns
            "table_with_less_columns",
            # transform job setup
            {"header": True, "fields": ["_c1", "_c2", "_c3", "_c4"]},
            {"header": True, "fields": ["_c1", "_c2", "_c3", "_c4.foo"]},
            # iceberg input and output. Fields are omitted to use column names from CSV
            {"header": True, "fields": None},
            {"fields": ["_c1", "_c2"]},
            # output
            (5, 3),
            {
                "_c1": ["1", "1", "1", "1", None],
                "_c2": ["2", "2", "2", None, "2"],
            },
        ),
        (  # test for timestamp_formatter and non-ISO time format in input CSV
            "table_with_non_iso_time_format",
            # transform job setup
            {"header": True, "fields": ["_c1", "_c2", "_c3", "_c4", "created_date", "created_ts", "observation_end"]},
            {"header": True, "fields": ["_c1", "_c2", "_c3", "_c4.foo", "observation_end"]},
            # iceberg input and output
            {
                "header": True,
                "fields": ["_c1", "_c2", "_c3", "_c4.foo", "observation_end"],
                "timestamp_formatter": ["%Y%m%d", "%Y%m%d %H:%M:%S"],
            },
            None,
            # output
            (5, 6),
            {
                "_c1": ["1", "1", "1", "1", None],
                "_c2": ["2", "2", "2", None, "2"],
                "_c3": ["Event.remove", "Event.remove", None, "Event.update", "Event.insert"],
                "_c4.foo": ["bar", "bar", "bar", "bar", "bar"],
                "observation_end": [20230809, 20230809, 20230809, 20230809, 20230809],
            },
        ),
    ],
)
def test_copy_to_iceberg_job(
    table_name,
    input_params,
    output_params,
    iceberg_input_params,
    iceberg_output_params,
    expected_shape,
    expected_output,
    reset_baku_db,
    baku_db,
    baku_s3,
    config,
    logger,
    setup_and_reset_localstack,
    iceberg_handler,
    iceberg_table,
    iceberg_namespace,
) -> None:
    with setup_and_reset_localstack(baku_s3):
        # Load test pipeline with the transform job
        pipeline = load_pipeline(
            pipeline_path=f"{pathlib.Path(__file__).parent}/test_pipeline_iceberg.yaml",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )

        catalog_name = pipeline.pipeline_config["jobs"]["import-to-iceberg-table"]["params"]["schema_name"]
        # create new table for each test case as schemas might differ
        pipeline.pipeline_config["jobs"]["import-to-iceberg-table"]["params"]["table_name"] = table_name

        # Create input schema dynamically based on iceberg_input_params
        # Schema below is used as an example and also for test case without provided input fields
        if iceberg_input_params["fields"]:
            input_schema = create_test_schema_dynamically(iceberg_input_params)
        elif iceberg_output_params and iceberg_output_params["fields"]:
            input_schema = create_test_schema_dynamically(iceberg_output_params)
        else:
            # use example schema in no input fields are provided
            # add date field to test corner case with TIMESTAMPTZ limitation
            input_schema: pa.Schema = DEFAULT_TEST_SCHEMA

        # Override params for specific test cases
        for k, v in input_params.items():
            pipeline.pipeline_config["jobs"]["transform-raw-to-csv"]["params"]["input"][k] = v
        for k, v in output_params.items():
            pipeline.pipeline_config["jobs"]["transform-raw-to-csv"]["params"]["output"][k] = v
        for k, v in iceberg_input_params.items():
            pipeline.pipeline_config["jobs"]["import-to-iceberg-table"]["params"]["input"][k] = v
        if iceberg_output_params:
            pipeline.pipeline_config["jobs"]["import-to-iceberg-table"]["params"]["output"] = {}
            for k, v in iceberg_output_params.items():
                pipeline.pipeline_config["jobs"]["import-to-iceberg-table"]["params"]["output"][k] = v

        output_files = []
        try:
            bucket_prefix = "baku/iceberg"
            raw_s3_table_path = f"{bucket_prefix}/{table_name}"

            with iceberg_namespace(catalog_name):
                with iceberg_table(
                    catalog_name, table_name, getenv("AWS_S3_LOCAL_BUCKET"), raw_s3_table_path, input_schema
                ):

                    pipeline_result = pipeline.run()
                    assert (
                        pipeline_result["state"] == SUCCESS
                    ), f"Unexpected pipeline result: {pipeline_result['state']}"

                    output_files = list(
                        baku_db.execute(
                            f"""
                        SELECT
                            metadata -> 'num_records' as num_records,
                            metadata -> 'format' AS format,
                            metadata -> 'content_length' AS content_length,
                            file_path,
                            job_name
                        FROM baku_catalog.s3_catalog
                        WHERE pipeline_name = '{pipeline.name}'
                            AND pipeline_id = '{pipeline.id}';
                    """,
                            cursor_factory=psycopg2.extras.RealDictCursor,
                        )
                    )[0]

                    transformed_files = [f for f in output_files if f["job_name"] == "transform-raw-to-csv"]

                    assert all(
                        [f["format"] == "csv" for f in transformed_files]
                    ), "Transform job should have transformed all files to parquet format"
                    assert (
                        sum([f["num_records"] for f in transformed_files]) == 5
                    ), "Transform job should have processed 5 rows"

                    # Read table again, table should be non-empty
                    table = iceberg_handler.catalog.load_table(f"{catalog_name}.{table_name}")

                    pa_table = table.scan().to_arrow()
                    assert pa_table.shape == expected_shape  # table should be non-empty

                    iceberg_schema: pa.Schema = table.schema().as_arrow()
                    # Extract only the field information to compare the schemas
                    fields = [pa.field(field.name, field.type) for field in iceberg_schema]
                    cleaned_iceberg_schema = pa.schema(fields)
                    assert pa_table.schema.equals(cleaned_iceberg_schema)

                    # raw table should be written into expected s3 path
                    snapshots: pa.lib.Table = table.inspect.snapshots()
                    assert snapshots.column("operation")[0].as_py() == "append"
                    assert (
                        snapshots.column("manifest_list")[0]
                        .as_py()
                        .startswith(f"s3://{getenv("AWS_S3_LOCAL_BUCKET")}/{raw_s3_table_path}")
                    )

                    for column, expected_values in expected_output.items():
                        assert pa_table.column(column).to_pylist() == expected_values
                    assert pa_table.column("etl_updated").length() == pa_table.num_rows

        finally:
            # Delete files generated during this test
            for f in output_files:
                baku_s3.delete(f["file_path"])
