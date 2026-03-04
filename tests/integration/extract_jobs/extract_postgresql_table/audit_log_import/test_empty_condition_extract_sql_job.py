"""
Tests behaviour for if the where conditions of the job filter out all rows

"""

# Python Standard Library
import pathlib
from datetime import datetime

# Baku Dependencies
from baku.pipeline import load_pipeline


def test_empty_extract_job_result(
    config, logger, baku_db, baku_s3, reset_source_db, reset_baku_db, load_fixtures_on_source_db
):
    """Test that the 'tbl_name' filter successfully filters out other tables. Used for audit log extraction"""
    current_path = pathlib.Path(__file__).parent
    test_job_name = "extract-postgresql-test-table"
    # Run a test pipeline with the extract job
    pipeline = load_pipeline(
        pipeline_path=f"{current_path}/pipeline_audit_log_import.yaml",
        pipeline_parameters={},
        config=config,
        logger=logger,
    )
    pipeline.pipeline_config["jobs"][test_job_name]["params"]["input"]["source_where_conditions"] = [
        "tbl_name = 'this_table_does_not_exist'"
    ]
    pipeline.pipeline_config["jobs"][test_job_name]["params"]["input"]["audit_log_target_tables"] = [
        "this_table_does_not_exist"
    ]
    pipeline.run()

    # there should be now rows extracted since there is no matching data
    n_extracted = baku_db.execute(
        f"""
            SELECT COUNT(*) AS n
            FROM baku_catalog.s3_catalog
            WHERE pipeline_id = '{pipeline.id}';
        """
    )
    n_extracted = list(n_extracted)[0]
    assert n_extracted[0][0] == 0

    # but the source_latency should be saved to the rdbms_state table for the next iteration
    fetch_end = baku_db.execute(
        f"SELECT fetch_end::JSONB FROM baku_catalog.rdbms_state WHERE job_name = '{test_job_name}';"
    )
    fetch_end = list(fetch_end)[0][0][0]
    assert fetch_end[0]["partition"] == str(datetime.today().date())
    assert fetch_end[0]["event_id"] == 0
    assert len(fetch_end) == 1
