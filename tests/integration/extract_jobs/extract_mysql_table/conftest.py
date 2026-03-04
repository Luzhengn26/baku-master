# Python Standard Library
import pathlib
import uuid

# Third Party Dependencies
import pytest


@pytest.fixture
def external_mysql_source_connection(config):
    """Connection to the mysql source db container"""
    secrets_handler = config.secrets_handler
    return secrets_handler.get_service("mysql_source_db", config.env_config)


def run_mysql_stmt(db_handler, stmt, returning=False, autocommit=True):
    """Utility function for running MySQL statements on the source DB"""
    connection = db_handler.connect()
    if autocommit:
        connection.autocommit = True
    cursor = connection.cursor()
    try:
        cursor.execute(stmt)
        if returning:
            return cursor.fetchall()
    except Exception as err:
        connection.rollback()
        cursor.close()
        connection.close()
        raise Exception from err
    else:
        if not autocommit:
            connection.commit()
        cursor.close()


@pytest.fixture
def n_records():
    """Number of dummy records to write to the source DB"""
    return 1000


@pytest.fixture
def setup_source_db(logger, external_mysql_source_connection, n_records):
    """Setup database test table and write n_records dummy records to the table"""
    fixtures_path = pathlib.Path(__file__).parent / "fixtures"
    for filename in fixtures_path.glob("**/*.sql"):
        run_mysql_stmt(db_handler=external_mysql_source_connection, stmt=filename.read_text())
    # write the records we want for the test
    insert_stmt = f"""
        INSERT INTO `test26`.`test_table` (`USER_ID`)
        VALUES ('{"'), ('".join(str(uuid.uuid4()) for x in range(n_records))}');
        """
    run_mysql_stmt(db_handler=external_mysql_source_connection, stmt=insert_stmt, autocommit=False)
    # check it was written for the test
    data = run_mysql_stmt(
        db_handler=external_mysql_source_connection,
        stmt="SELECT COUNT(*) AS n FROM `test26`.`test_table`;",
        returning=True,
    )
    logger.debug(f"MySQL DB table has {data[0]['n']} rows")
    if data[0]["n"] != n_records:
        raise Exception(f"Database setup failed. Rows created: {data[0]['n']}. Required: {n_records}")
    else:
        logger.debug(f"External MySQL source configured successfully with {n_records}")
