# Python Standard Library
import pathlib

# Third Party Dependencies
import psycopg2.extras
import pytest

# Baku Dependencies
from baku.pipeline import load_pipeline
from baku.state import SUCCESS


@pytest.mark.parametrize(
    "input_params, output_params, expected_output",
    [
        (  # Should transform files with header but using custom schema
            {"header": True, "fields": ["_c1", "_c2", "_c3", "_c4"]},
            {"header": True, "fields": ["_c1", "_c2", "_c4.foo", "_c3"]},
            "_c1\t_c2\t_c4.foo\t_c3\n"
            "1\t2\tbar\tEvent.remove\n"
            "1\t2\tbar\tEvent.remove\n"
            "1\t2\tbar\t\n"
            "1\t\tbar\tEvent.update\n"
            "\t2\tbar\tEvent.insert\n",
        ),
        (  # Should transform files without header but using custom schema
            {"header": True, "fields": ["_c1", "_c2", "_c3", "_c4"]},
            {"header": False, "fields": ["_c1", "_c2", "_c3", "_c4.foo"]},
            "1\t2\tEvent.remove\tbar\n"
            "1\t2\tEvent.remove\tbar\n"
            "1\t2\t\tbar\n"
            "1\t\tEvent.update\tbar\n"
            "\t2\tEvent.insert\tbar\n",
        ),
        (  # Should transform using the header as schema
            {"header": True, "fields": []},
            {"header": False, "fields": ["_c1", "_c2", "_c3", "_c4.foo"]},
            "1\t2\tEvent.remove\tbar\n"
            "1\t2\tEvent.remove\tbar\n"
            "1\t2\t\tbar\n"
            "1\t\tEvent.update\tbar\n"
            "\t2\tEvent.insert\tbar\n",
        ),
        (  # Should transform using the header as schema and header in the output
            {"header": True, "fields": []},
            {"header": True, "fields": ["_c1", "_c2", "_c3", "_c4.foo"]},
            "_c1\t_c2\t_c3\t_c4.foo\n"
            "1\t2\tEvent.remove\tbar\n"
            "1\t2\tEvent.remove\tbar\n"
            "1\t2\t\tbar\n"
            "1\t\tEvent.update\tbar\n"
            "\t2\tEvent.insert\tbar\n",
        ),
        (  # Should transform using custom schema with less columns than the file
            {"header": True, "fields": ["_c1", "_c2", "_c3", "_c4"]},
            {"header": True, "fields": ["_c1", "_c2", "_c4.foo"]},
            "_c1\t_c2\t_c4.foo\n" "1\t2\tbar\n" "1\t2\tbar\n" "1\t2\tbar\n" "1\t\tbar\n" "\t2\tbar\n",
        ),
        (  # Should transform using custom schema with more columns than the file
            {"header": True, "fields": ["_c1", "_c2", "_c3", "_c4", "_c5"]},
            {"header": True, "fields": ["_c1", "_c2", "_c3", "_c4.foo", "_c5"]},
            "_c1\t_c2\t_c3\t_c4.foo\t_c5\n"
            "1\t2\tEvent.remove\tbar\t\\N\n"
            "1\t2\tEvent.remove\tbar\t\\N\n"
            "1\t2\t\tbar\t\\N\n"
            "1\t\tEvent.update\tbar\t\\N\n"
            "\t2\tEvent.insert\tbar\t\\N\n",
        ),
        (  # Should transform using custom schema with more columns, special delimiter and ignore column not included
            {"header": True, "fields": [], "delimiter": "\t", "include_source": "true"},
            {
                "header": True,
                "fields": ["_c1", "_c2", "empty_column", "_c3", "_c4.foo"],
                "nullchar": "\\N",
                "delimiter": ",",
            },
            "_c1,_c2,empty_column,_c3,_c4.foo\n"
            "1,2,\\N,Event.remove,bar\n"
            "1,2,\\N,Event.remove,bar\n"
            "1,2,\\N,,bar\n"
            "1,,\\N,Event.update,bar\n"
            ",2,\\N,Event.insert,bar\n",
        ),
        (  # Should transform using custom schema with more columns and source file path
            {"header": True, "fields": [], "delimiter": "\t", "include_source": "true"},
            {
                "header": True,
                "fields": ["_c1", "_c2", "empty_column", "_c3", "_c4.foo", "etl_source_file"],
                "nullchar": "\\N",
                "delimiter": ",",
            },
            "_c1,_c2,empty_column,_c3,_c4.foo,etl_source_file\n"
            "1,2,\\N,Event.remove,bar,test_file.csv\n"
            "1,2,\\N,Event.remove,bar,test_file.csv\n"
            "1,2,\\N,,bar,test_file.csv\n"
            "1,,\\N,Event.update,bar,test_file.csv\n"
            ",2,\\N,Event.insert,bar,test_file.csv\n",
        ),
    ],
)
def test_scan(
    input_params,
    output_params,
    expected_output,
    reset_baku_db,
    baku_db,
    baku_s3,
    config,
    logger,
    setup_and_reset_localstack,
) -> None:
    with setup_and_reset_localstack(baku_s3):
        # Load test pipeline with the transform job
        pipeline = load_pipeline(
            pipeline_path=f"{pathlib.Path(__file__).parent}/test_pipeline.yaml",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )

        # Override params for specific test cases
        for k, v in input_params.items():
            pipeline.pipeline_config["jobs"]["transform-raw-to-csv"]["params"]["input"][k] = v
        for k, v in output_params.items():
            pipeline.pipeline_config["jobs"]["transform-raw-to-csv"]["params"]["output"][k] = v

        pipeline_result = pipeline.run()
        assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result['state']}"

        output_files = list(
            baku_db.execute(
                f"""
            SELECT metadata -> 'num_records' as num_records, file_path, job_name
            FROM baku_catalog.s3_catalog
            WHERE pipeline_name = '{pipeline.name}'
                AND pipeline_id = '{pipeline.id}';
        """,
                cursor_factory=psycopg2.extras.RealDictCursor,
            )
        )[0]

        transformed_files = [f for f in output_files if f["job_name"] == "transform-raw-to-csv"]

        assert sum([f["num_records"] for f in transformed_files]) == 5, "Transform job should have processed 5 rows"

        try:
            for file in transformed_files:
                with baku_s3.open(file["file_path"]) as f:
                    assert f.read() == expected_output
        finally:
            # Delete files generated during this test
            for f in output_files:
                baku_s3.delete(f["file_path"])
