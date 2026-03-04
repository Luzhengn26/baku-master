# Python Standard Library
import os
import pathlib
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import Mock

# Third Party Dependencies
import psycopg2
import pytest

# Baku Dependencies
from api import exceptions
from api.logger import get_logger


@pytest.fixture
def logger():
    return get_logger("test_api")


@pytest.fixture
def tests_root_path():
    return os.path.dirname(os.path.abspath(__file__))


@pytest.fixture
def db_credentials():
    return {
        "host": "postgresql_source_db",
        "database": "test26",
        "user": "test_baku_bl_sr",
        "password": "password",
        "port": "5432",
    }


@pytest.fixture
def sheet_credentials():
    return {"keyfile_dict": "test_keyfile_dict"}


@pytest.fixture
def sql_render_connection():
    """Provides a real database connection for rendering SQL strings in tests.

    This connection is used solely for psycopg2.sql.Composed.as_string() calls
    in test assertions and is independent of test parameters.
    """
    try:
        conn = psycopg2.connect(
            host="postgresql_source_db",
            port=5432,
            database="test26",
            user="test_baku_bl_sr",
            password="password",
        )
        yield conn
        conn.close()
    except psycopg2.Error:
        # If we can't connect to test DB, return None and tests can skip SQL string validation
        yield None


@pytest.fixture
def mock_db_connection(mock_db_cursor):
    """Mock database connection for test execution.

    Returns a Mock that intercepts all database calls with mock_db_cursor.
    For SQL string rendering in assertions, use sql_render_connection fixture.
    """
    db_connection = Mock(spec=["cursor", "close"])
    db_connection.cursor.return_value = mock_db_cursor
    return db_connection


@pytest.fixture
def mock_db_cursor():
    return Mock(spec=["execute", "close", "fetchall", "fetchone"])


@pytest.fixture
def db_connection(db_credentials):
    """Open connection with Postgresql container setup by Baku
    @see: https://github.com/n26/baku/blob/master/docker-compose-local.yaml#L95-L112
    """
    try:
        return psycopg2.connect(
            host=db_credentials["host"],
            port=db_credentials.get("port", 5432),
            database=db_credentials["database"],
            user=db_credentials["user"],
            password=db_credentials["password"],
        )
    except psycopg2.Error as err:
        raise exceptions.ConnectionError(f"Can't connect to database: {err}") from err


@pytest.fixture
def setup_and_reset_db(db_connection, logger, tests_root_path):
    @contextmanager
    def _func():
        """Run actions before and after each test case.

        It aims to setup fixtures and dependencies and also clean
        the state of the test environment after each test finishes running.
        """
        try:
            db_cursor = db_connection.cursor()
            db_fixtures = os.path.join(tests_root_path, "fixtures", "db", "shared")

            # 1- Create schema to wrap everything in one place.
            #   Disable triggers during setup.
            db_cursor.execute(
                """
                CREATE SCHEMA IF NOT EXISTS n26_audit_log_tests;
                SET search_path TO n26_audit_log_tests;
                SET session_replication_role = replica;
            """
            )
            db_connection.commit()

            # 2- Run fixtures using the test schema
            for filename in sorted(Path(db_fixtures).glob("**/*.sql")):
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
            db_cursor.execute("DROP SCHEMA n26_audit_log_tests CASCADE;")
            db_cursor.execute("DROP SCHEMA IF EXISTS auditing CASCADE;")
            db_cursor.execute("DROP SCHEMA IF EXISTS audit CASCADE;")
            db_connection.commit()

    return _func


def load_fixture(file_name):
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", file_name)) as f:
        return f.read()


@pytest.fixture
def customize_envs():
    @contextmanager
    def _func(custom_envs: dict | None = None):
        """Override environment variables with custom values for the scope of the test
        and set the previous values back again when the test case finishes running.
        """
        custom_envs = {} if custom_envs is None else custom_envs

        try:
            current_envs = {}
            for k, v in custom_envs.items():
                current_envs[k] = os.getenv(k) or v
                os.environ[k] = v

            yield
        finally:
            for k, v in current_envs.items():
                os.environ[k] = v

    return _func


@pytest.fixture
def pipelines_root() -> Path:
    base_path = Path("/app") if Path("/app").exists() else pathlib.Path(__file__).parent.parent.parent.parent
    pipelines_root = base_path / "pipelines"
    return pipelines_root
