# Python Standard Library
from math import isclose

# Third Party Dependencies
import psycopg2
import pytest
from psycopg2.extras import RealDictCursor

# Baku Dependencies
from api.tasks.add_pipeline_to_execution_queue import add_pipeline_to_execution_queue
from api.tasks.utils import get_baku_db_credentials


@pytest.mark.parametrize(
    "pipeline_path, created_by, run_after_in_minutes",
    [
        (
            "./pipelines/test/baku-test-pipeline.yaml",
            "test_user@n26.com",
            None,
        ),
        (
            "./pipelines/test/baku-test-pipeline-v2.yaml",
            "test_user_v2@n26.com",
            30,
        ),
    ],
)
def test_add_pipeline_to_execution_queue(pipeline_path, created_by, run_after_in_minutes, db_connection):
    """Testing function in "api.tasks.add_pipeline_to_execution_queue"

    The outcome of this function is a new record in the baku_metadata.pipeline_execution_queue table
    and the test is verifies the existence of the new record and its values
    """

    # clean up env
    cleanup_query = "TRUNCATE baku_metadata.pipeline_execution_queue;"

    with psycopg2.connect(**get_baku_db_credentials()) as conn:
        conn.autocommit = True
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(cleanup_query)

    # add pipeline to queue
    add_pipeline_to_execution_queue(
        pipeline_path=pipeline_path,
        created_by=created_by,
        run_after_in_minutes=run_after_in_minutes,
    )

    # check results
    select_query = """
        SELECT
            pipeline_config,
            created_by,
            run_after,
            created
        FROM baku_metadata.pipeline_execution_queue;
    """

    with psycopg2.connect(**get_baku_db_credentials()) as conn:
        conn.autocommit = True
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(select_query)
            query_result = cur.fetchall()

    assert len(query_result) == 1, AssertionError(
        "baku_metadata.pipeline_execution_queue is empty or contains more than 1 entry"
    )

    assert query_result[0]["pipeline_config"] == pipeline_path
    assert query_result[0]["created_by"] == created_by

    if run_after_in_minutes is not None:
        assert isclose(
            (query_result[0]["run_after"] - query_result[0]["created"]).seconds / 60, run_after_in_minutes, abs_tol=0.1
        )
