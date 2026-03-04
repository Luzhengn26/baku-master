# Python Standard Library
import csv
import datetime as dt
import inspect
import itertools
import json
import logging
import pathlib
import random
import string
import uuid
from collections.abc import Callable, Generator, Iterable
from contextlib import contextmanager
from operator import itemgetter
from typing import Any

# Third Party Dependencies
import jinja2
import pyarrow as pa
import pyodbc
import pytest
from pyiceberg.exceptions import (
    NamespaceAlreadyExistsError,
    NamespaceNotEmptyError,
    NoSuchNamespaceError,
    NoSuchTableError,
)
from smart_open import open

# Baku Dependencies
from baku.handlers.catalog import catalog_handler
from baku.handlers.db import MSSQLHandler, RDBHandlerInterface
from baku.handlers.storage import AWSS3Handler
from baku.logger import get_logger
from config import load_configurations


@pytest.fixture(scope="session")
def config():
    test_config = load_configurations("local", "local")
    test_config.setup_logging(environment="local")
    return test_config


@pytest.fixture(scope="session")
def logger(config):
    logger = get_logger("baku.tests")
    logger.setLevel(logging.INFO)
    return logger


@pytest.fixture
def baku_db(config):
    return config.metadata_handler


@pytest.fixture
def redshift_dwh(config):
    secrets_handler = config.secrets_handler
    return secrets_handler.get_service("redshift_dwh", config.env_config)


@pytest.fixture
def aurora_odp(config):
    secrets_handler = config.secrets_handler
    return secrets_handler.get_service("aurora_odp", config.env_config)


@pytest.fixture
def baku_catalog(config, baku_db):
    # Just used for reading files from S3
    baku_catalog_handler = catalog_handler.CatalogHandler(
        env_config=config.env_config,
        db_handler=baku_db,
        pipeline_name="Some_Test_Pipeline",
        pipeline_id=str(uuid.uuid4()),
        pipeline_lock_key="test",
        job_name="some-job",
        job_id=str(uuid.uuid4()),
    )
    return baku_catalog_handler


@pytest.fixture
def baku_s3(config):
    secrets_handler = config.secrets_handler
    return secrets_handler.get_service("baku_s3", config.env_config)


@pytest.fixture
def baku_s3_other(config):
    secrets_handler = config.secrets_handler
    return secrets_handler.get_service("baku_s3_other", config.env_config)


@pytest.fixture
def reset_baku_db(config, baku_db):
    # terminate any locked or dangling processes
    baku_db.execute(
        """
            SELECT pg_terminate_backend(pid)
            FROM pg_stat_activity
            WHERE pid <> pg_backend_pid()
            AND usename = 'master'
            AND backend_type = 'client backend';"""
    )
    baku_db.execute(
        """
            TRUNCATE baku_metadata.pipeline_locks;
            TRUNCATE baku_metadata.pipeline_event_log;
            TRUNCATE baku_metadata.job_event_log;
            TRUNCATE baku_metadata.pipeline_control;
            TRUNCATE baku_metadata.pipeline_control_history;

            TRUNCATE baku_catalog.rdbms_catalog RESTART IDENTITY CASCADE;
            TRUNCATE baku_catalog.api_catalog RESTART IDENTITY CASCADE;
            TRUNCATE baku_catalog.kinesis_catalog RESTART IDENTITY CASCADE;
            TRUNCATE baku_catalog.kafka_catalog RESTART IDENTITY CASCADE;
            TRUNCATE baku_catalog.s3_catalog RESTART IDENTITY CASCADE;
            TRUNCATE baku_catalog.catalog_mapping RESTART IDENTITY CASCADE;
            TRUNCATE baku_catalog.redshift_copy_catalog RESTART IDENTITY CASCADE;
            TRUNCATE baku_catalog.redshift_varchar_lengths_catalog RESTART IDENTITY CASCADE;
            TRUNCATE baku_catalog.postgresql_copy_catalog RESTART IDENTITY CASCADE;
            TRUNCATE baku_catalog.file_catalog RESTART IDENTITY CASCADE;
            TRUNCATE baku_catalog.dynamodb_catalog RESTART IDENTITY CASCADE;
            TRUNCATE baku_catalog.rdbms_state;
            TRUNCATE baku_catalog.run_sql_job_hash;
            TRUNCATE baku_catalog.data_quality_checks_log RESTART IDENTITY CASCADE;
        """
    )


def load_fixture(file, base_path: str = ""):
    """Reads fixture files.
    By default the base_path will be set to the directory of the caller file.
    """
    if not base_path:
        caller_file = pathlib.Path((inspect.stack()[1])[1])
        base_path = caller_file.parent

    with open(pathlib.Path(base_path) / pathlib.Path(file)) as f:
        return f.read()


@pytest.fixture
def create_partial_success_env(redshift_dwh):
    redshift_dwh.execute(
        """
        CREATE SCHEMA IF NOT EXISTS public;
        CREATE TABLE IF NOT EXISTS public.table_one (
            doc_id              varchar(22),
            message_code        varchar(512),
            batch_id            varchar(36),
            etl_source_file     varchar(256),
            etl_updated         timestamp with time zone default ('now'::text)::timestamp without time zone not null
        );
        """
    )


@pytest.fixture
def setup_and_reset_db(logger):
    @contextmanager
    def _func(db_handler, schema=None, fixtures_path: pathlib.Path | None = None):
        """Run actions before and after each test case.

        It aims to setup fixtures and dependencies and also clean
        the state of the test environment after each test finishes running.
        By default the fixtures_path will be a folder called "fixtures" in the directory of the caller file.
        """
        try:
            if not fixtures_path:
                caller_file = pathlib.Path((inspect.stack()[2])[1])
                fixtures_path = caller_file.parent / "fixtures"

            schema = "".join(random.choices(string.ascii_lowercase, k=8)) if schema is None else schema
            db_connection = db_handler.connect()
            db_cursor = db_connection.cursor()
            db_fixtures = fixtures_path / "db"

            # 1- Create schema to wrap everything in one place.
            #   Disable triggers during setup.
            db_cursor.execute(
                f"""
                CREATE SCHEMA IF NOT EXISTS {schema};
                SET search_path TO {schema};
                SET session_replication_role = replica;
            """
            )
            db_connection.commit()

            # 2- Run fixtures using the test schema
            for filename in sorted(pathlib.Path(db_fixtures).glob("**/*.sql")):
                with open(filename, "r") as f:
                    db_cursor.execute(f.read())
                    db_connection.commit()

            # 3- Reenable triggers before running tests.
            db_cursor.execute("SET session_replication_role = DEFAULT;")
            db_connection.commit()

            # 4- Run tests
            yield
        except Exception as err:
            db_connection.rollback()
            logger.info(err)
            raise err
        finally:
            # 5- Drop the test schema and everthing it contains.
            db_cursor.execute(f"DROP SCHEMA {schema} CASCADE;")
            db_connection.commit()

    return _func


@pytest.fixture
def random_schema() -> str:
    """
    generates a random schema to isolate different test cases
    """
    stmp = dt.datetime.now().strftime("%Y%m%d%H%M%S%f")
    random_str = "".join(random.choices(string.ascii_lowercase, k=3))
    return f"test_schema_{stmp}_{random_str}"


@pytest.fixture(scope="session")
def mssql_handler(config) -> MSSQLHandler:
    """
    Establishes a connection to the MSSQL database, closes the connection at the end of the test session
    """
    secrets_handler = config.secrets_handler
    mssql_handler = secrets_handler.get_service("mssql_source_db", config.env_config)
    try:
        yield mssql_handler
    finally:
        mssql_handler.close()


@pytest.fixture
def sql_server_current_time(mssql_handler) -> dt.datetime:
    """
    returns the current time on the sql server
    """
    return list(mssql_handler.execute("SELECT CURRENT_TIMESTAMP as [current_time]"))[0].current_time


@pytest.fixture(scope="session")
def mssql_connection(mssql_handler) -> pyodbc.Connection:
    """
    Establishes a connection to the MSSQL database
    """
    yield mssql_handler.connect()


@pytest.fixture
def setup_and_reset_mssql_db(
    random_schema: str, mssql_connection: pyodbc.Connection, logger: logging.Logger, test_db: str = "master"
) -> Callable:
    @contextmanager
    def _func(
        fixtures_for_setup: list[tuple[str, dict[str, Any]]] | None = None,
        schema: str | None = None,
        # queries_to_execute: List[str] | None = None
    ) -> Generator[pyodbc.Cursor]:
        """Run actions before and after each test case.
        fixtures_for_setup - test specific fixtures

        It aims to setup fixtures and dependencies and also clean
        the state of the test environment after each test finishes running.
        By default the fixtures_path will be a folder called "fixtures" in the directory of the caller file.
        """
        db_cursor = None
        try:
            schema = schema if schema else random_schema
            db_cursor = mssql_connection.cursor()
            # 1- Create schema to wrap everything in one place.
            # A hack to create a schema using sp_executesql, otherwise sql server throws
            # an error 'CREATE SCHEMA' must be the first statement in a query batch.
            # https://www.kodyaz.com/t-sql/create-schema-and-table-on-other-sql-server-database.aspx
            db_cursor.execute(
                f"""
                declare @sql nvarchar(max)
                set @sql = 'CREATE SCHEMA {schema}'
                EXEC [{test_db}].dbo.sp_executesql @sql;
                """
            )
            db_cursor.commit()
            logger.info(f"created schema {test_db}.{random_schema}")
            # 2. Run all shared fixtures (the ones required for all the test cases) from fixtures/db/shared folder
            caller_file = pathlib.Path((inspect.stack()[2])[1])
            fixtures_base_path = caller_file.parent / "fixtures" / "db"
            shared_fixtures_path = fixtures_base_path / "shared"
            for filename in sorted(pathlib.Path(shared_fixtures_path).glob("**/*.sql")):
                content = jinja2.Template(load_fixture(filename)).render(schema=schema, db=test_db)
                db_cursor.execute(content)
                mssql_connection.commit()

            # 3. Run test-specific fixtures to set up the required environment for test
            if fixtures_for_setup:
                for f, kwargs in fixtures_for_setup:
                    kwargs = kwargs if kwargs else dict()
                    fixture_path = fixtures_base_path / f
                    content = jinja2.Template(load_fixture(fixture_path)).render(schema=schema, db=test_db, **kwargs)
                    db_cursor.execute(content)
                    mssql_connection.commit()

            # 4. Run tests
            yield db_cursor
        except Exception as e:
            mssql_connection.rollback()
            logger.error(f"Failure in setup of db: {e}, rollback")
            raise e

        finally:
            # 5. Drop the test schema and everything it contains.
            # we decided to not drop the schema in here, since the MSSQL does not support a cascade drop, thus one
            # need to explicitly drop all the objects created in the schema, including indexes, foreign keys,
            # primary keys, tables, views, etc.
            # An example drop script might look like https://gist.github.com/mwittmann/3be760f74f384e5a09e457fe390b722a
            # which is rather complicated, hard to debug, fragile and overkill in our usecase.
            # Thus, for the tests isolation we decided to rely on the random schema names on the test scope level
            mssql_connection.commit()

    return _func


@pytest.fixture
def setup_and_reset_localstack(logger):
    @contextmanager
    def _func(handler, fixtures_path: pathlib.Path | None = None):
        """
        It loads objects in the fixtures folder into localstack and removes all of them
        after the test finishes running.
        By default the fixtures_path will be a folder called "fixtures" in the directory of the caller file.
        """
        try:
            if not fixtures_path:
                caller_file = pathlib.Path((inspect.stack()[2])[1])
                fixtures_path = caller_file.parent / "fixtures"

            # 1- List all objects under fixtures path and copy to localstack
            ls_fixtures_path = fixtures_path / "localstack"

            for local_path in ls_fixtures_path.glob("**/*.*"):
                prefix = f"{ls_fixtures_path / handler.default_prefix}/"
                ls_path = str(local_path).replace(prefix, "")

                mode = "rb" if local_path.suffix in [".bin", ".avro"] else "r"

                with handler.open(ls_path, mode="wb" if mode == "rb" else "w", newline="") as ls_file:
                    with open(str(local_path), mode=mode) as local_file:
                        ls_file.write(local_file.read())

            # 2- Run tests
            yield
        finally:
            # 3- Remove fixtures from localstack
            for local_path in ls_fixtures_path.glob("**/*.*"):
                prefix = f"{ls_fixtures_path}/"
                ls_path = str(local_path).replace(prefix, "")
                handler.delete(ls_path)

    return _func


@pytest.fixture
def setup_and_reset_dynamodb(config, logger):
    @contextmanager
    def _func(client, fixtures_path: pathlib.Path | None = None):
        """Run actions before and after each test case.

        It aims to setup fixtures and dependencies and also clean
        the state of the test environment after each test finishes running.
        By default the fixtures_path will be a folder called "fixtures" in the directory of the caller file.
        """
        try:
            if not fixtures_path:
                caller_file = pathlib.Path((inspect.stack()[2])[1])
                fixtures_path = caller_file.parent / "fixtures"

            db_fixtures = fixtures_path / "dynamodb"

            # Parse fixtures and create resources in DynamoDB
            for filename in sorted(pathlib.Path(db_fixtures).glob("**/*.json")):
                with open(filename, "r") as f:
                    fixture = json.loads(f.read())

                    for table in fixture["tables"]:
                        client.create_table(**table)
                    for item in fixture["items"]:
                        client.put_item(**item)

            # Run test
            yield
        finally:
            tables = client.list_tables().get("TableNames", [])
            for table in tables:
                client.delete_table(TableName=table)

    return _func


@pytest.fixture
def iceberg_handler(config):
    yield config.secrets_handler.get_service("iceberg_catalog", config.env_config)


@pytest.fixture
def iceberg_namespace(logger, iceberg_handler):
    @contextmanager
    def create_namespace(catalog_name: str):
        try:
            iceberg_handler.catalog.create_namespace(catalog_name)
            yield
        except NamespaceAlreadyExistsError:
            logger.warning(f"Failed to create catalog {catalog_name}")
        finally:
            drop_namespace_with_tables(catalog_name)

    def drop_namespace_with_tables(catalog_name):
        try:
            iceberg_handler.catalog.drop_namespace(catalog_name)
            logger.info(f"The namespace: {catalog_name} was deleted")
        except NamespaceNotEmptyError:
            logger.warning(f"The namespace: {catalog_name} was not empty, nothing to delete")
            # Drop existing tables in the namespace
            tables = iceberg_handler.catalog.list_tables(catalog_name)
            for table in tables:
                try:
                    iceberg_handler.catalog.drop_table(table)
                    logger.info(f"The table: {table} was deleted")
                except NoSuchTableError:
                    logger.warning(f"The table: {table} did not exist, nothing to delete")
            # In such corner case it is safe to leave namespace created for next run
        except NoSuchNamespaceError:
            logger.warning(f"The namespace: {catalog_name} did not exist, nothing to delete")

    return create_namespace


@pytest.fixture
def iceberg_table(logger, iceberg_namespace, iceberg_handler):
    @contextmanager
    def create_table(
        catalog_name: str,
        table_name: str,
        bucket_name: str,
        table_path_name: str,
        schema: pa.Schema,
        partition_spec=None,
    ):
        """
        creates a table in the iceberg catalog and deletes it afterwords
        """
        params = dict(
            identifier=f"{catalog_name}.{table_name}",
            location=f"s3://{bucket_name}/{table_path_name}",
            schema=schema,
        )
        if partition_spec:
            params["partition_spec"] = partition_spec

        try:
            table: pa.Table = iceberg_handler.catalog.create_table(**params)
            yield table
        finally:
            try:
                iceberg_handler.catalog.drop_table(params["identifier"])
                logger.info(f"The table: {params["identifier"]} was deleted")
            except (NoSuchTableError, NameError):
                logger.warning(f'The table: "{params["identifier"]}" did not exist, nothing to delete')

    return create_table


def assert_table(db, expected: list, table: str, columns: list):
    # Check if the content of the test table matches a given list of dictionaries.
    # Compare everything as string and ignore data types.
    # 1- Count check.
    # 2- Sort both lists and compare values.

    def fetch_db_data(q: str, db: RDBHandlerInterface) -> list[Any]:
        return list(itertools.chain.from_iterable(db.execute(q)))

    def __compare_as_string__(val1, val2):
        # Cast any values to string and compare them.
        val1 = "\\N" if val1 is None else val1
        val2 = "\\N" if val2 is None else val2

        try:
            c_val1 = str(json.loads(val1))
        except (TypeError, json.decoder.JSONDecodeError):
            c_val1 = str(val1)

        try:
            c_val2 = str(json.loads(val2))
        except (TypeError, json.decoder.JSONDecodeError):
            c_val2 = str(val2)

        return c_val1 == c_val2

    expected.sort(key=itemgetter(columns[0]))

    """Count check"""
    test_result_query = f"SELECT COUNT(*) FROM {table};"
    output_count = fetch_db_data(test_result_query, db)
    assert output_count[0][0] == len(expected)

    """Values check"""
    query = f"SELECT {', '.join(columns)} FROM {table} ORDER BY {columns[0]} ASC;"
    for r_index, db_row in enumerate(fetch_db_data(query, db)):
        expected_r = expected[r_index]
        for f_index, f_name in enumerate(columns):
            assert __compare_as_string__(
                db_row[f_index], list(expected_r.values())[f_index]
            ), f"Row index {f_index}, Field '{f_name}': Expected {list(expected_r.values())[f_index]} Got {db_row[f_index]}."


def _convert_pyodbc_rows_to_list(rows: Iterable[pyodbc.Row]) -> list[dict]:
    """
    Converts a flat list of rows List[pyodbc.Row] to a single list with dicts
    """
    return [{row.cursor_description[i][0]: v for i, v in enumerate(row)} for row in rows]


def _alter_table_add_varchar_column(
    db_conn: RDBHandlerInterface, schema: str, table: str, column: str, varchar_length: int
) -> None:
    """
    Alters varchar length in the table
    """
    db_conn.execute(
        f"""
        ALTER TABLE {schema}.{table}
        ADD COLUMN {column} VARCHAR({varchar_length});
        """
    )


def _populate_table(
    db_conn: RDBHandlerInterface, schema: str, table: str, columns: list, values: list, standalone_column: bool = False
) -> None:
    if values:
        if standalone_column:
            db_conn.execute(
                f"""INSERT INTO {schema}.{table} ({", ".join('"' + col + '"' for col in columns)})
                VALUES {", ".join(f"('{value}')" if value is not None else "(NULL)" for value in values)};
                """
            )
        else:
            db_conn.execute(
                f"""INSERT INTO {schema}.{table} ({", ".join('"' + col + '"' for col in columns)})
                VALUES ({", ".join(f"'{value}'" if value is not None else "NULL" for value in values)});
                """
            )


def read_rows(
    baku_s3: AWSS3Handler, delimiter: str, extracted_files: list[tuple], fieldnames: list | None = None
) -> Generator[dict[str, Any]]:
    for s3_file in extracted_files:
        path = s3_file[2] if "s3://" in s3_file[2] else f"s3://{s3_file[1]}/{s3_file[2]}"
        with baku_s3.open(path, mode="r") as f:
            yield from csv.DictReader(f, fieldnames=fieldnames, delimiter=delimiter)
