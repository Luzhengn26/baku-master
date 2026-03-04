# Python Standard Library
import pathlib

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.jobs.transform_raw_file.decoders.decode_csv import decode as decode_csv
from baku.pipeline import load_pipeline
from baku.state import SUCCESS


@pytest.mark.parametrize(
    "test_inputs, expected_results, expected_output_files",
    [
        (  # Should scan table
            {
                "batch_size": 100,
                "exclusive_start_key": None,
                "filter_expression": None,
                "expression_attribute_names": None,
                "expression_attribute_values": None,
            },
            [
                {"id": "12345", "created": "2023-06-15 14:38:20.490724", "value": "foo"},
                {"id": "99999", "created": "2023-05-31 04:05:22.697624", "value": "coffee"},
                {"id": "67890", "created": "2023-06-16 09:12:20.477726", "value": "bar"},
            ],
            1,
        ),
        (  # Should scan table with custom limit
            {
                "batch_size": 1,
                "exclusive_start_key": None,
                "filter_expression": None,
                "expression_attribute_names": None,
                "expression_attribute_values": None,
            },
            [
                {"id": "12345", "created": "2023-06-15 14:38:20.490724", "value": "foo"},
            ],
            1,
        ),
        (  # Should scan table with start key
            {
                "batch_size": 1,
                "exclusive_start_key": {
                    "created": {"S": "2023-06-16 00:00:00.000000"},
                    "id": {"S": "00000"},
                },
                "filter_expression": None,
                "expression_attribute_names": None,
                "expression_attribute_values": None,
            },
            [
                {"value": "bar", "created": "2023-06-16 09:12:20.477726", "id": "67890"},
            ],
            1,
        ),
        (  # Should scan table with start key and limit.
            # Noticed that the item returned has `created` smaller than the start_key. This happens because
            # DynamoDB can't ensure order across partitions but it will nevertheless return items that were not scanned before.
            {
                "batch_size": 4,
                "exclusive_start_key": {
                    "created": {"S": "2023-06-15 14:38:20.490724"},
                    "id": {"S": "12345"},
                },
                "filter_expression": "#c < :limit",
                "expression_attribute_names": {"#c": "created"},
                "expression_attribute_values": {":limit": {"S": "2023-06-16 03:00:00.000000"}},
            },
            [
                {"id": "99999", "created": "2023-05-31 04:05:22.697624", "value": "coffee"},
            ],
            1,
        ),
    ],
)
def test_extract_from_dynamodb_table_to_s3(
    test_inputs,
    expected_results,
    expected_output_files,
    config,
    logger,
    baku_db,
    baku_s3,
    reset_baku_db,
    setup_and_reset_dynamodb,
):
    dynamodb_handler = config.secrets_handler.get_service("dynamodb", config.env_config)
    current_path = pathlib.Path(__file__).parent

    with setup_and_reset_dynamodb(dynamodb_handler.client):
        # Run a test pipeline with the extract job
        pipeline = load_pipeline(
            pipeline_path=f"{current_path}/extract_table_to_s3.yaml",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )
        for k, v in test_inputs.items():
            pipeline.pipeline_config["jobs"]["extract-dynamodb-table"]["params"]["input"][k] = v
        pipeline_result = pipeline.run()
        assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result['state']}"

        # Get output path from the catalog.
        files = baku_db.execute(
            f"""
                SELECT file_path
                FROM baku_catalog.s3_catalog
                WHERE pipeline_id = '{pipeline.id}';
            """
        )
        files = list(files)[0]
        assert len(files) == expected_output_files

        # # Read output and compare with expected results.
        s3_content = []
        for file in files:
            file_path = file[0]
            with baku_s3.open(uri=file_path) as output:
                header = next(output).strip().split("\t")
                for line in output:
                    parsed, run_time = decode_csv(
                        msg=line.encode("ascii"),
                        delimiter="\t",
                        nullchar="\\N",
                        fields=header,
                        quotechar='"',
                        quoting=0,
                    )
                    s3_content += [parsed]

        assert s3_content == expected_results
