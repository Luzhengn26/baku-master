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
            {"fields": ["id", "_c1", "_c2", "_c3", "_c4"]},
            {"header": True, "fields": ["_c1", "_c2", "_c4.foo", "_c3"]},
            "_c1\t_c2\t_c4.foo\t_c3\n" "1\t2\tbar\tEvent.remove\n"
            # "1\t2\tbar\tEvent.remove\n" # Won't match because of None in c4 field
            "1\t2\tbar\t\\N\n" "1\t\\N\tbar\tEvent.update\n" "\\N\t2\tbar\tEvent.insert\n",
        ),
    ],
)
def test_avro_file_processing(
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
    """
    Test the transformation of Avro files to CSV format using a custom schema
    for a pipeline defined at /test_pipeline_avro.yaml.

    This test uses pytest's parametrize to run the test with different input and output parameters.
    It sets up the localstack environment, loads the pipeline, overrides the parameters, runs the pipeline,
    and verifies the output.

    Args:
        input_params (dict): Parameters for the input schema.
        output_params (dict): Parameters for the output schema.
        expected_output (str): The expected output in CSV format.
        reset_baku_db (fixture): Fixture to reset the Baku database.
        baku_db (fixture): Fixture to interact with the Baku database.
        baku_s3 (fixture): Fixture to interact with the Baku S3.
        config (fixture): Fixture to provide configuration.
        logger (fixture): Fixture to provide logging.
        setup_and_reset_localstack (fixture): Fixture to set up and reset localstack.

    Returns:
        None
    """
    with setup_and_reset_localstack(baku_s3):
        # Load test pipeline with the transform job
        pipeline = load_pipeline(
            pipeline_path=f"{pathlib.Path(__file__).parent}/test_pipeline_avro.yaml",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )

        # Override params for specific test cases
        for k, v in input_params.items():
            pipeline.pipeline_config["jobs"]["transform-avro-to-csv"]["params"]["input"][k] = v
        for k, v in output_params.items():
            pipeline.pipeline_config["jobs"]["transform-avro-to-csv"]["params"]["output"][k] = v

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

        transformed_files = [f for f in output_files if f["job_name"] == "transform-avro-to-csv"]

        assert sum([f["num_records"] for f in transformed_files]) == 4, "Transform job should have processed 7 rows"

        try:
            for file in transformed_files:
                with baku_s3.open(file["file_path"]) as f:
                    assert f.read() == expected_output
        finally:
            # Delete files generated during this test
            for f in output_files:
                baku_s3.delete(f["file_path"])
