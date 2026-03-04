# Python Standard Library
import logging
import re
from unittest.mock import patch

# Baku Dependencies
from baku.scheduler import Scheduler


def test_fetch_pipelines_from_execution_queue(metadata_handler, queued_pipelines):
    filtered_pipelines = [p for p in queued_pipelines if p[4] == "ec2"]
    metadata_handler.execute.return_value = [filtered_pipelines]
    expected_result = filtered_pipelines
    expected_query = """
        SELECT
            execution_id,
            pipeline_config,
            pipeline_parameters,
            created_by
        FROM baku_metadata.pipeline_execution_queue
        WHERE run_after < CURRENT_TIMESTAMP
        ORDER BY created;
    """

    # Get results and return a flattened list.
    scheduler = Scheduler(
        metadata_handler,
        env="test",
        region="",
        elk_addr="",
        logger=logging.getLogger("test"),
    )
    results = list(scheduler.fetch_pipelines())

    metadata_handler.execute.assert_called_with(re.sub(" +|\n", " ", expected_query.strip()))
    assert results == expected_result


def test_trigger_execution_in_subprocesses(metadata_handler, queued_pipelines):
    filtered_pipelines = [p for p in queued_pipelines if p[4] == "ec2"]
    metadata_handler.execute.return_value = [filtered_pipelines]

    with patch("multiprocessing.Process", autospec=True) as MockProcessClass:
        mock_process = MockProcessClass.return_value
        scheduler = Scheduler(
            metadata_handler,
            env="test",
            region="",
            elk_addr="",
            logger=logging.getLogger("test"),
        )
        scheduler.run()

        # It should initialize a new sub process using 'multiprocessing' with
        #   attributes from each pipeline and calls the internal interface
        #   to run pipelines.
        MockProcessClass.assert_called_with(
            target=scheduler._run_pipeline,
            kwargs={
                "execution_id": "c2101852-9499-4c7f-be85-577f1d41482d",
                "pipeline_config": "./pipelines/some/test/pipeline_config.yaml",
                "pipeline_parameters": '\'{"run-sql-job": {"limit": 10"}"}\'',
                "created_by": "data_admin",
            },
        )

        # It should start the sub process imediately
        assert mock_process.start.called

        # It should also remove the pipeline from the execution queue
        #   as soon as the sub process starts.
        metadata_handler.execute.assert_called_with(
            "DELETE FROM baku_metadata.pipeline_execution_queue WHERE execution_id = 'c2101852-9499-4c7f-be85-577f1d41482d';"
        )
