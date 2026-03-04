# Python Standard Library
import multiprocessing
import os
import pathlib
import uuid
from collections import Counter
from functools import partial
from time import sleep

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import exceptions, state
from baku.handlers.catalog.catalog_handler import CatalogHandler
from baku.pipeline import load_pipeline


def run_pipeline(proc_num, current_path, logger, config):
    """Wrapper method to load and run a pipeline. Needed for running pipelines in parallel"""
    try:
        logger.info(f"Starting pipeline run no {proc_num} with process_id: {os.getpid()}")
        # load_pipeline initialises the pipeline_lock and is where the error should be raised
        pipeline = load_pipeline(
            pipeline_path=f"{current_path}/pg-sleep-query.yaml",
            pipeline_parameters={},
            config=config,
            logger=logger,
        )
        pipeline.run()
        return pipeline.state
    except exceptions.PipelineLockNotAvailableError as err:
        logger.error(f"Exception running pipeline: {err}")
        return state.SKIPPED_LOCKED
    except exceptions.LockNotAvailableError as err:
        logger.error(f"Exception running pipeline: {err}")
        return state.SKIPPED_LOCKED


def test_lock_functionality(config, logger, baku_db, reset_baku_db):
    """Test that a single pipeline out of 'num_processes' wins the lock and all other pipelines fail"""
    current_path = pathlib.Path(__file__).parent
    num_process = 20
    with multiprocessing.Pool(processes=num_process) as mp_pool:
        results = mp_pool.map(
            partial(run_pipeline, current_path=current_path, logger=logger, config=config), range(num_process)
        )

    result_state_counts = Counter([r.name for r in results])
    # Only one can run
    assert result_state_counts["LOCKED"] == num_process - 1
    assert result_state_counts["SUCCESS"] == 1
    logger.info(
        f'Locks allowed {result_state_counts["SUCCESS"]} successful pipelines and failed: {result_state_counts["LOCKED"]}'
    )


def test_lock_catalog_update_behaviour(config, logger, baku_db, reset_baku_db):
    """Test that pipeline.run() method will fail when another process holds the pipeline lock first
    This failure occurs in the DELETE statement of the pipeline after all the jobs have run
    TODO: revisit this - the job itself should fail rather than the pipeline
    """
    current_path = pathlib.Path(__file__).parent
    # Pipeline init creates the lock before .run() method is called from __main__.py
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/pg-sleep-query.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )

    # Create a new catalog handler and lock the pipeline_lock row of the pipeline separately
    catalog_handler = CatalogHandler(
        env_config=config.env_config,
        db_handler=baku_db,
        pipeline_name=pipeline.name,
        pipeline_id=pipeline.id,
        pipeline_lock_key=pipeline._get_lock_key(),
        job_name="some-job",
        job_id=str(uuid.uuid4()),
    )
    # Lock the pipeline lock row FOR UPDATE using the baku_db handler
    # To be released later in the test by running baku_db.commit()
    catalog_handler._check_pipeline_lock()
    # Try to run the pipeline
    with pytest.raises(
        exceptions.LockNotAvailableError,
        match=r"\[SQLState 55P03\] LockNotAvailable error caused by query SET lock_timeout TO '1';",
    ) as _:
        pipeline.run()

    baku_db.commit()
    # the SELECT .. FOR UPDATE lock has now been released but the lock row remains valid for 0.05 minutes
    # That is, the pipeline_lock is valid for 3 seconds (60 * 0.05)
    # To make sure the pipeline has completed we sleep for 3 + 0.1 seconds
    wait_time = (pipeline.pipeline_config["pipeline_lock_time_minutes"] * 60) + 0.1
    sleep(wait_time)

    # Next pipeline can now delete the pipeline_locks row that has expired due to waiting/sleep (expired_at > now)
    pipeline_2 = load_pipeline(
        pipeline_path=f"{current_path}/pg-sleep-query.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    result = pipeline_2.run()
    assert result["state"] == state.SUCCESS, f"Pipeline failed. Output result is {result}"


def test_catalog_fails_when_pipeline_lock_not_found(config, logger, baku_db, reset_baku_db):
    """Test CatalogHandler._check_pipeline_lock() method fails when the lock does not exist"""
    current_path = pathlib.Path(__file__).parent
    # Pipeline init creates the lock before .run() method is called from __main__.py
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/pg-sleep-query.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    pipeline._delete_pipeline_lock()
    catalog_handler = CatalogHandler(
        env_config=config.env_config,
        db_handler=baku_db,
        pipeline_name=pipeline.name,
        pipeline_id=pipeline.id,
        pipeline_lock_key=pipeline._get_lock_key(),
        job_name="some-job",
        job_id=str(uuid.uuid4()),
    )

    # Lock the pipeline lock row FOR UPDATE using the baku_db handler
    # To be released later in the test by running baku_db.commit()
    with pytest.raises(exceptions.PipelineLockError, match=r"Error fetching lock table data") as _:
        catalog_handler._check_pipeline_lock()


def test_pipeline_lock_creation_unique_violation_failure(config, logger, baku_db, reset_baku_db):
    """Test that `DELETE STATEMENT` must fail when another pipeline holds the same lock combination"""
    current_path = pathlib.Path(__file__).parent
    # Pipeline init creates the lock before .run() method is called from __main__.py
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/pg-sleep-query.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    # create the lock
    catalog_handler = CatalogHandler(
        env_config=config.env_config,
        db_handler=baku_db,
        pipeline_name=pipeline.name,
        pipeline_id=pipeline.id,
        pipeline_lock_key=pipeline._get_lock_key(),
        job_name="some-job",
        job_id=str(uuid.uuid4()),
    )
    catalog_handler._check_pipeline_lock()

    # i.e., test the method below fails
    with pytest.raises(exceptions.PipelineLockNotAvailableError, match=r"Pipeline lock already exists for"):
        pipeline._create_pipeline_lock()
