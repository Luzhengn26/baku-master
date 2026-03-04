# Python Standard Library
import itertools
import pathlib
import time
from math import isclose
from typing import Any
from uuid import uuid4

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import state
from baku.handlers.db import RDBHandlerInterface
from baku.pipeline import Pipeline, load_pipeline


def _load_pipeline_and_override_params(
    pipeline_filename, pipeline_config, pipeline_logger, topic_name, **params_to_override
) -> Pipeline:
    pipeline = load_pipeline(
        pipeline_path=pathlib.Path(__file__).parent / pipeline_filename,
        pipeline_parameters={},
        config=pipeline_config,
        logger=pipeline_logger,
    )
    pipeline.pipeline_config["jobs"]["extract-kafka-messages"]["source"]["topic"] = topic_name
    for param, new_value in params_to_override.items():
        pipeline.pipeline_config["jobs"]["extract-kafka-messages"]["params"][param] = new_value
    return pipeline


def _run_catalog_query(baku_db: RDBHandlerInterface, query: str, return_on_none: Any = None) -> Any:
    """
    Helper function that runs a SQL query and returns result or `return_on_none` value in case of empty result
    """
    query_result = list(itertools.chain.from_iterable(baku_db.execute(query)))
    if not query_result:
        return return_on_none
    return query_result[0][0]


@pytest.mark.skip("https://number26-jira.atlassian.net/browse/DWH-4726")
@pytest.mark.parametrize(
    "test_set",
    [
        {
            "consumer_group": "baku_v1",
            "topic_name": "baku_test_topic_1",
            "starting_offset": "latest",
            "expected_messages_number": 0,
        },
        {
            "consumer_group": "baku_v2",
            "topic_name": "baku_test_topic_2",
            "starting_offset": "earliest",
            "expected_messages_number": 20,  # <- batch size from pipeline definition
        },
    ],
)
def test_kafka_extract_and_transform_csv(
    test_set,
    baku_kafka,
    baku_db,
    setup_and_reset_kafka_topic,
    reset_baku_db,
    config,
    logger,
):
    """
    This test validates that pipeline runs successfully and checks amount of actual rows is equal to expected value.
    """
    with setup_and_reset_kafka_topic(handler=baku_kafka, topic_name=test_set["topic_name"]):
        pipeline = _load_pipeline_and_override_params(
            pipeline_filename="kafka-integration-test.yaml",
            pipeline_config=config,
            pipeline_logger=logger,
            topic_name=test_set["topic_name"],
            group_id=test_set["consumer_group"],
            starting_offset=test_set["starting_offset"],
        )

        pipeline_result = pipeline.run()

    assert pipeline_result["state"] == state.SUCCESS, Exception(
        f"Unexpected pipeline result: {pipeline_result['state']}"
    )

    # Check for entry in Kafka catalog
    kafka_catalog_query = f"""
        SELECT num_records
        FROM baku_catalog.kafka_catalog
        WHERE pipeline_name = '{pipeline.name}'
        ORDER BY id ASC;
    """
    catalog_num_records = _run_catalog_query(baku_db, kafka_catalog_query, 0)
    assert catalog_num_records == test_set["expected_messages_number"]

    # Check for number of consumed messages is equal to number of transformed lines
    num_extracted_messages_query = f"""
        SELECT SUM(CAST(JSONB_EXTRACT_PATH(metadata, 'num_records') AS BIGINT))
        FROM baku_catalog.s3_catalog
        WHERE TRUE
        AND pipeline_name = '{pipeline.name}'
        AND source_type = 'Kafka';
    """
    num_extracted_messages = _run_catalog_query(baku_db, num_extracted_messages_query, 0)

    num_transformed_messages_query = f"""
        SELECT SUM(CAST(JSONB_EXTRACT_PATH(metadata, 'num_records') AS BIGINT))
        FROM baku_catalog.s3_catalog
        WHERE TRUE
        AND pipeline_name = '{pipeline.name}'
        AND source_type = 'S3';
    """
    num_transformed_messages = _run_catalog_query(baku_db, num_transformed_messages_query, 0)

    assert num_extracted_messages == num_transformed_messages


@pytest.mark.skip("https://number26-jira.atlassian.net/browse/DWH-4726")
@pytest.mark.parametrize(
    "test_set",
    [
        {
            "consumer_group": "baku_v3",
            "topic_name": "baku_test_topic_3",
            "expected_messages_number": 21,  # <- total amount of rows in fixtures files
            "batch_size": 15,
        },
    ],
)
def test_three_subsequent_pipeline_runs(
    test_set,
    baku_kafka,
    baku_db,
    setup_and_reset_kafka_topic,
    reset_baku_db,
    config,
    logger,
):
    """
    This test checks actual and expected number of messages that pipeline has consumed
    """
    pipeline_params = dict(
        pipeline_filename="kafka-integration-test.yaml",
        pipeline_config=config,
        pipeline_logger=logger,
        topic_name=test_set["topic_name"],
        group_id=test_set["consumer_group"],
        batch_size=test_set["batch_size"],
        starting_offset="earliest",
    )
    kafka_catalog_query = """
        SELECT num_records
        FROM baku_catalog.kafka_catalog
        WHERE pipeline_id = '{pipeline_id}'
        ORDER BY id ASC;
    """

    with setup_and_reset_kafka_topic(handler=baku_kafka, topic_name=test_set["topic_name"]):
        # 1st pipeline run
        logger.info("============= Pipeline Run #1 ===================")
        pipeline_1 = _load_pipeline_and_override_params(**pipeline_params)
        pipeline_run_1st_result = pipeline_1.run()
        assert pipeline_run_1st_result["state"] == state.SUCCESS, Exception(
            f"Unexpected pipeline result: {pipeline_run_1st_result['state']}"
        )
        # Num extracted messages after first run should be equal to batch_size
        catalog_num_records_1st_run = _run_catalog_query(baku_db, kafka_catalog_query.format(pipeline_id=pipeline_1.id))
        assert catalog_num_records_1st_run == test_set["batch_size"]

        # 2nd pipeline run
        logger.info("============= Pipeline Run #2 ===================")
        pipeline_2 = _load_pipeline_and_override_params(**pipeline_params)
        pipeline_run_2nd_result = pipeline_2.run()
        assert pipeline_run_2nd_result["state"] == state.SUCCESS, Exception(
            f"Unexpected pipeline result: {pipeline_run_2nd_result['state']}"
        )
        # Num extracted messages after second run should be equal to total_messages - batch_size
        catalog_num_records_2nd_run = _run_catalog_query(baku_db, kafka_catalog_query.format(pipeline_id=pipeline_2.id))
        assert catalog_num_records_2nd_run == test_set["expected_messages_number"] - test_set["batch_size"]

        # 3rd pipeline run
        logger.info("============= Pipeline Run #3 ===================")
        pipeline_3 = _load_pipeline_and_override_params(**pipeline_params)
        pipeline_run_3rd_result = pipeline_3.run()
        assert pipeline_run_3rd_result["state"] == state.SUCCESS, Exception(
            f"Unexpected pipeline result: {pipeline_run_3rd_result['state']}"
        )
        # Num extracted messages after third run should be equal to 0 (all messages have been read at 2nd run)
        catalog_num_records_3rd_run = _run_catalog_query(
            baku_db, kafka_catalog_query.format(pipeline_id=pipeline_3.id), 0
        )
        assert catalog_num_records_3rd_run == 0


@pytest.mark.skip(reason="Skip because it runs too long")
@pytest.mark.parametrize(
    "test_set",
    [
        {
            "consumer_group": "baku_v3",
            "topic_name": "baku_test_topic_3",
            "expected_messages_number": 21,  # <- total amount of rows in fixtures files
            "batch_size": 20,
            "polling_period": 30,  # 30 seconds max for the whole polling process
        },
    ],
)
def test_three_subsequent_pipeline_runs_with_polling_period(
    test_set,
    baku_kafka,
    baku_db,
    setup_and_reset_kafka_topic,
    reset_baku_db,
    config,
    logger,
):
    """
    This test checks actual and expected number of messages that pipeline has consumed
    """
    pipeline_params = dict(
        pipeline_filename="kafka-integration-test.yaml",
        pipeline_config=config,
        pipeline_logger=logger,
        topic_name=test_set["topic_name"],
        group_id=test_set["consumer_group"],
        batch_size=test_set["batch_size"],
        polling_period=test_set["polling_period"],
        starting_offset="earliest",
    )
    kafka_catalog_query = """
        SELECT num_records
        FROM baku_catalog.kafka_catalog
        WHERE pipeline_id = '{pipeline_id}'
        ORDER BY id ASC;
    """

    with setup_and_reset_kafka_topic(handler=baku_kafka, topic_name=test_set["topic_name"]):
        # 1st pipeline run
        logger.info("============= Pipeline Run #1 ===================")
        pipeline_1 = _load_pipeline_and_override_params(**pipeline_params)
        pipeline_1st_begin_time = time.time()
        pipeline_run_1st_result = pipeline_1.run()
        pipeline_1st_end_time = time.time()
        assert pipeline_run_1st_result["state"] == state.SUCCESS, Exception(
            f"Unexpected pipeline result: {pipeline_run_1st_result['state']}"
        )
        # Num extracted messages after first run should be equal to batch_size
        catalog_num_records_1st_run = _run_catalog_query(baku_db, kafka_catalog_query.format(pipeline_id=pipeline_1.id))
        assert catalog_num_records_1st_run == test_set["batch_size"]

        # Pipeline running time should be less than polling period because
        # it supposes to fetch `batch_size` messages in a few seconds
        assert not isclose(pipeline_1st_end_time - pipeline_1st_begin_time, test_set["polling_period"], abs_tol=5)

        # 2st pipeline run
        logger.info("============= Pipeline Run #2 ===================")
        pipeline_2 = _load_pipeline_and_override_params(**pipeline_params)
        pipeline_2nd_begin_time = time.time()
        pipeline_run_2nd_result = pipeline_2.run()
        pipeline_2nd_end_time = time.time()
        assert pipeline_run_2nd_result["state"] == state.SUCCESS, Exception(
            f"Unexpected pipeline result: {pipeline_run_2nd_result['state']}"
        )
        # Num extracted messages after second run should be equal to total_messages - batch_size
        catalog_num_records_2nd_run = _run_catalog_query(baku_db, kafka_catalog_query.format(pipeline_id=pipeline_2.id))
        assert catalog_num_records_2nd_run == test_set["expected_messages_number"] - test_set["batch_size"]

        assert isclose(pipeline_2nd_end_time - pipeline_2nd_begin_time, test_set["polling_period"], abs_tol=5)

        # 3rd pipeline run
        logger.info("============= Pipeline Run #3 ===================")
        pipeline_3 = _load_pipeline_and_override_params(**pipeline_params)
        pipeline_3rd_begin_time = time.time()
        pipeline_run_3rd_result = pipeline_3.run()
        pipeline_3rd_end_time = time.time()
        assert pipeline_run_3rd_result["state"] == state.SUCCESS, Exception(
            f"Unexpected pipeline result: {pipeline_run_3rd_result['state']}"
        )
        # Num extracted messages after third run should be equal to 0 (all messages have been read at 2nd run)
        catalog_num_records_3rd_run = _run_catalog_query(
            baku_db, kafka_catalog_query.format(pipeline_id=pipeline_3.id), 0
        )
        assert catalog_num_records_3rd_run == 0

        assert isclose(pipeline_3rd_end_time - pipeline_3rd_begin_time, test_set["polling_period"], abs_tol=5)


@pytest.mark.skip("https://number26-jira.atlassian.net/browse/DWH-4726")
@pytest.mark.parametrize(
    "test_set",
    [
        {
            "consumer_group": "baku_v4",
            "topic_name": "baku_test_topic_4",
            "batch_size": 65,
            "polling_period": 10,  # 30 seconds max for the whole polling process
        },
    ],
)
def test_consumer_seek_partition_offsets(
    test_set,
    baku_kafka,
    baku_db,
    setup_and_reset_kafka_topic,
    reset_baku_db,
    config,
    logger,
):
    """
    This test validates that consumer reassigns on offsets from baku catalog if it differs from kafka cluster offsets
    """
    pipeline_params = dict(
        pipeline_filename="kafka-integration-test.yaml",
        pipeline_config=config,
        pipeline_logger=logger,
        topic_name=test_set["topic_name"],
        group_id=test_set["consumer_group"],
        batch_size=test_set["batch_size"],
        polling_period=test_set["polling_period"],
        starting_offset="earliest",
    )

    kafka_catalog_query = """
        SELECT num_records
        FROM baku_catalog.kafka_catalog
        WHERE pipeline_id = '{pipeline_id}'
        ORDER BY id ASC;
    """

    with setup_and_reset_kafka_topic(handler=baku_kafka, topic_name=test_set["topic_name"]):
        # make sure that every partition has at least 10 messages
        for partition_idx in range(3):
            for _ in range(15):
                baku_kafka.producer.produce(
                    topic=test_set["topic_name"],
                    key=f"partition_{partition_idx}",
                    value=str(uuid4()),
                    partition=partition_idx,
                )

        # by this moment there are 66 messages in the topic (66 = 21 from fixtures + 3 * 15 from code block above)

        # 1st pipeline run
        logger.info("============= Pipeline Run #1 ===================")
        pipeline_1 = _load_pipeline_and_override_params(**pipeline_params)
        pipeline_run_1st_result = pipeline_1.run()
        assert pipeline_run_1st_result["state"] == state.SUCCESS, Exception(
            f"Unexpected pipeline result: {pipeline_run_1st_result['state']}"
        )

        q = """
        UPDATE baku_catalog.kafka_catalog
        SET partition_offset = (
            '[' ||
            '{"topic": "' || (partition_offset -> 0 ->> 'topic')  || '", ' ||
            '"partition": ' || (partition_offset -> 0 ->> 'partition')  || ', ' ||
            '"offset": ' || (partition_offset -> 0 ->> 'offset')::smallint - 10  || '},' ||
            '{"topic": "' || (partition_offset -> 1 ->> 'topic')  || '", ' ||
            '"partition": ' || (partition_offset -> 1 ->> 'partition')  || ', ' ||
            '"offset": ' || (partition_offset -> 1 ->> 'offset')::smallint - 10  || '},' ||
            '{"topic": "' || (partition_offset -> 2 ->> 'topic')  || '", ' ||
            '"partition": ' || (partition_offset -> 2 ->> 'partition')  || ', ' ||
            '"offset": ' || (partition_offset -> 2 ->> 'offset')::smallint - 10  || '}' ||
            ']')::jsonb,
            num_records = num_records - 30
        where pipeline_name = 'Baku_Local_Test_Kafka_Extract';
        """
        _run_catalog_query(baku_db=baku_db, query=q)

        catalog_num_records_1st_run = _run_catalog_query(baku_db, kafka_catalog_query.format(pipeline_id=pipeline_1.id))
        assert catalog_num_records_1st_run == 35

        # 2st pipeline run
        logger.info("============= Pipeline Run #2 ===================")
        pipeline_2 = _load_pipeline_and_override_params(**pipeline_params)
        pipeline_run_2nd_result = pipeline_2.run()
        assert pipeline_run_2nd_result["state"] == state.SUCCESS, Exception(
            f"Unexpected pipeline result: {pipeline_run_2nd_result['state']}"
        )

        catalog_num_records_2nd_run = _run_catalog_query(baku_db, kafka_catalog_query.format(pipeline_id=pipeline_2.id))
        assert catalog_num_records_2nd_run == 31

        # 3rd pipeline run
        logger.info("============= Pipeline Run #3 ===================")
        # add 3 messages to topic
        for partition_idx in range(3):
            for _ in range(1):
                baku_kafka.producer.produce(
                    topic=test_set["topic_name"],
                    key=f"partition_{partition_idx}",
                    value=str(uuid4()),
                    partition=partition_idx,
                )

        pipeline_3 = _load_pipeline_and_override_params(**pipeline_params)
        pipeline_run_3rd_result = pipeline_3.run()
        assert pipeline_run_3rd_result["state"] == state.SUCCESS, Exception(
            f"Unexpected pipeline result: {pipeline_run_3rd_result['state']}"
        )
        # Num extracted messages after third run should be equal to 0 (all messages have been read at 2nd run)
        catalog_num_records_3rd_run = _run_catalog_query(
            baku_db, kafka_catalog_query.format(pipeline_id=pipeline_3.id), 0
        )
        assert catalog_num_records_3rd_run == 3
