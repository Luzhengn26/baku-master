# Python Standard Library
import copy
import datetime
import itertools
import pathlib

# Third Party Dependencies
import pytest
from psycopg2.extras import RealDictCursor

# Baku Dependencies
from baku.pipeline import load_pipeline
from baku.state import SUCCESS

SERVICE = "oxygenium"
DATABASE = "demodatastore"
PASSWORD = "test_user"
MASTER_USER = "data_admin"


@pytest.fixture
def dwh_auto_commit_mode(aurora_odp):
    """Needed because the Baku handler does not have a true Auto commit mode
    This is required for running some commands such as creating a new DB"""
    conn = aurora_odp.connect()
    conn.autocommit = True
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    yield cursor
    cursor.close()
    conn.close()


@pytest.fixture
def create_new_db(dwh_auto_commit_mode, aurora_odp):
    """Start the test from a blank state"""
    drop_db = f"DROP DATABASE IF EXISTS {DATABASE};"
    dwh_auto_commit_mode.execute(drop_db)
    create_db = f"""
            CREATE DATABASE {DATABASE} WITH
                OWNER = {MASTER_USER}
                ENCODING = 'UTF8'
                LC_COLLATE = 'en_US.utf8'
                LC_CTYPE = 'en_US.utf8';
        """
    dwh_auto_commit_mode.execute(create_db)


@pytest.fixture
def create_partman_schema(aurora_odp):
    """Use an existing DBHandler to connect in the newly created database.
    The credentials should be the same but it's not possible to reuse the password
    so it had to be hardcoded.

    TODO: Find a better way to connect to the newly created database.
    """
    # Third Party Dependencies
    import psycopg2.extensions

    current_conn = aurora_odp.connect()
    dsn_params = current_conn.get_dsn_parameters()
    dsn_params["dbname"] = DATABASE
    dsn_params["password"] = PASSWORD
    # Use psycopg2's make_dsn() to properly construct the DSN string
    new_db_dsn = psycopg2.extensions.make_dsn(**dsn_params)
    new_db = copy.copy(aurora_odp)
    new_db.dsn = new_db_dsn
    del new_db.connection
    new_db.connect()
    new_db.execute("CREATE SCHEMA partman;")
    new_db.execute("CREATE TABLE IF NOT EXISTS partman.part_config();")
    new_db.execute("CREATE TABLE IF NOT EXISTS partman.part_config_sub();")


@pytest.fixture
def clean_up_test_user(dwh_auto_commit_mode, create_new_db):
    """Try to drop everything so the test applies the template from a blank state"""
    check_if_test_user_exists_query = f"""
        SELECT count(1) FROM pg_user WHERE usename in ('{SERVICE}_writer', '{SERVICE}_reader')
    """
    dwh_auto_commit_mode.execute(check_if_test_user_exists_query)
    result = dwh_auto_commit_mode.fetchone()

    drop_obj_owned_by_writer_stmt = ""
    if result["count"] > 0:
        drop_obj_owned_by_writer_stmt = f"DROP OWNED BY {SERVICE}_writer CASCADE;"
    clean_up_query = f"""
        {drop_obj_owned_by_writer_stmt}
        DROP USER IF EXISTS {SERVICE}_writer;
        DROP USER IF EXISTS {SERVICE}_reader;
    """
    dwh_auto_commit_mode.execute(clean_up_query)


def test_run_boostrap(aurora_odp, reset_baku_db, clean_up_test_user, create_partman_schema, config, logger):
    """Test that a pipeline with a single RunSQLJob."""
    current_path = pathlib.Path(__file__).parent
    test_started_at = datetime.datetime.now(tz=datetime.UTC)
    etl_admin_pipeline_path = f"{current_path.parents[2]}/pipelines/maintenance/odp/etl-admin/odp-etl-admin.yaml"

    # run the etl_admin schema setup pipeline
    # this uses the databases master user to configure the new schema and it's owning user
    pipeline = load_pipeline(
        pipeline_path=etl_admin_pipeline_path,
        config=config,
        logger=logger,
    )
    pipeline_result = pipeline.run()
    assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result}"

    # service schema setup maintenance pipeline
    schema_pipeline_path = f"{current_path.parents[2]}/pipelines/maintenance/odp/schema-setup/odp-schema-setup.yaml"

    pipeline = load_pipeline(
        pipeline_path=schema_pipeline_path,
        config=config,
        logger=logger,
    )
    # re-enable the job because it has been temporarily disabled pending BDP-72
    pipeline.pipeline_config["jobs"]["oxygenium-schema"]["skip_job"] = False
    pipeline.pipeline_config["jobs"]["oxygenium-schema"]["params"]["run_on_template_change"] = False

    # exclude any other jobs that may be added at a later date for now
    # for this test the jobs in the pipeline will be limited to `oxygenium` and `oyxgenium-partitions`
    pipeline.pipeline_config["jobs"] = {k: v for k, v in pipeline.pipeline_config["jobs"].items() if SERVICE in k}
    pipeline.pipeline_config["jobs"]["oxygenium-schema"]["params"]["template_variables"]["database_name"] = DATABASE
    pipeline.graph = pipeline._generate_dependency_graph()

    pipeline_result = pipeline.run()
    assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result}"

    # Run the demo ETL pipeline
    pipeline = load_pipeline(
        pipeline_path=current_path / "test-etl-pipeline.yaml",
        config=config,
        logger=logger,
    )

    pipeline_result = pipeline.run()
    assert pipeline_result["state"] == SUCCESS, f"Unexpected pipeline result: {pipeline_result}"

    test_case = "SELECT * FROM oxygenium.test;"
    secrets_handler = config.secrets_handler
    ds_example_handler = secrets_handler.get_service("odp_oxygenium", config.env_config)
    table_contents = list(itertools.chain.from_iterable(ds_example_handler.execute(test_case)))
    assert len(table_contents) == 2
    for r in table_contents:
        # each etl_updated entry should be populated
        assert r[1] > test_started_at
