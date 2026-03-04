# Python Standard Library
import datetime as dt
import json
import logging
import os
import random
import string
import sys
from collections.abc import Generator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from unittest.mock import MagicMock, Mock, PropertyMock, patch

# Third Party Dependencies
import psycopg2
import pytest
import yaml

# Allow n26_audit_log module to import itself
automation_root_path = os.path.abspath(os.path.join(__file__, "../../"))
sys.path.append(automation_root_path)

# Allow n26_audit_log module to import itself
automation_root_path = os.path.abspath(os.path.join(__file__, "../../../"))
sys.path.append(automation_root_path)

# Baku Dependencies
from automation.handlers.github import GithubRepo  # noqa: E402
from automation.handlers.redshift.redshift import Redshift  # noqa: E402


@pytest.fixture
def logger():
    return logging.getLogger("test_automation")


@pytest.fixture
def tests_root_path():
    return Path(__file__).parent


@pytest.fixture
def audit_logs_unit_tests_path():
    return Path(__file__).parent / "unit" / "generators" / "audit_logs"


@pytest.fixture
def salesforce_unit_tests_path():
    return Path(__file__).parent / "unit" / "generators" / "salesforce"


@pytest.fixture
def interfaces_unit_tests_path():
    return Path(__file__).parent / "unit" / "generators" / "interfaces"


@pytest.fixture
def github_unit_tests_path():
    return Path(__file__).parent / "unit" / "handlers" / "github"


@pytest.fixture
def audit_logs_workflows_unit_tests_path():
    return Path(__file__).parent / "unit" / "workflows" / "audit_logs"


@pytest.fixture
def salesforce_workflows_unit_tests_path():
    return Path(__file__).parent / "unit" / "workflows" / "salesforce"


@pytest.fixture
def permission_management_workflows_unit_tests_path():
    return Path(__file__).parent / "unit" / "workflows" / "permission_management"


@pytest.fixture
def permissions_pipeline_unit_tests_path():
    return Path(__file__).parent / "unit" / "generators" / "permission_management"


@pytest.fixture
def audit_logs_integration_tests_path():
    return Path(__file__).parent / "integration" / "generators" / "audit_logs"


@pytest.fixture
def github_integration_tests_path():
    return Path(__file__).parent / "integration" / "handlers" / "github"


@pytest.fixture
def audit_logs_workflows_integration_tests_path():
    return Path(__file__).parent / "integration" / "workflows" / "audit_logs"


@pytest.fixture
def salesforce_workflows_integration_tests_path():
    return Path(__file__).parent / "integration" / "workflows" / "salesforce"


@pytest.fixture
def audit_logs_generators_integration_tests_path():
    return Path(__file__).parent / "integration" / "generators" / "audit_logs"


@pytest.fixture
def fixtures_db_credentials():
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
def mock_db_connection(mock_db_cursor):
    db_connection = Mock(spec=["cursor", "close"])
    db_connection.cursor.return_value = mock_db_cursor
    return db_connection


@pytest.fixture
def mock_db_cursor():
    return Mock(spec=["execute", "close", "fetchall", "fetchone"])


@pytest.fixture
@patch(
    "automation.handlers.github.GithubRepo._get_github_credentials",
    return_value={"access_token": "fake-access-token"},
)
@patch(
    "git.Repo.__init__", return_value=None
)  # Needed because git.Repo.__init__ will check if the repo is a github one
def mock_github_repo(mock__get_github_credentials, mocker):
    mocker.patch(
        "automation.handlers.github.GithubRepo.repo_dir",
        new_callable=PropertyMock,
        return_value=Path(__file__),
    )
    github_repo = GithubRepo("fake-repo")

    github_repo.clone = MagicMock(return_value=None)
    github_repo.create_pull_request = MagicMock(return_value={"html_url": "test_url"})

    return github_repo


@pytest.fixture
def mock_redshift(monkeypatch):
    """
    Mock Redshift with fake environment variables for testing.

    Uses monkeypatch to set environment variables that Redshift._get_db_credentials reads.
    By default, identity_exists returns True to simplify testing scenarios where identity
    existence checks are not the focus.
    """
    monkeypatch.setenv("REDSHIFT_DWH_HOST", "fake-host")
    monkeypatch.setenv("REDSHIFT_DWH_DB_NAME", "fake-database")
    monkeypatch.setenv("REDSHIFT_DWH_USER", "fake-user")
    monkeypatch.setenv("REDSHIFT_DWH_PASSWORD", "fake-password")
    monkeypatch.setenv("REDSHIFT_DWH_PORT", "5432")

    redshift = Redshift()

    # Mock identity_exists to return True by default
    redshift.identity_exists = Mock(return_value=True)

    return redshift


@pytest.fixture
def db_connection(fixtures_db_credentials):
    """Open connection with Postgresql container setup by Baku
    @see: https://github.com/n26/baku/blob/master/docker-compose-local.yaml#L95-L112
    """
    try:
        return psycopg2.connect(
            host=fixtures_db_credentials["host"],
            port=fixtures_db_credentials.get("port", 5432),
            database=fixtures_db_credentials["database"],
            user=fixtures_db_credentials["user"],
            password=fixtures_db_credentials["password"],
        )
    except psycopg2.Error as err:
        raise psycopg2.Error(f"Can't connect to database: {err}") from err


@pytest.fixture
def random_schema() -> str:
    """
    generates a random schema to isolate different test cases
    """
    stmp = dt.datetime.now().strftime("%Y_%m_%d_%H_%M_%S")
    random_str = "".join(random.choices(string.ascii_lowercase, k=8))
    return f"test_{stmp}_{random_str}"


@pytest.fixture
def setup_and_reset_db(
    db_connection, logger: logging.Logger, random_schema: str, tests_root_path: Path
) -> AbstractContextManager:
    @contextmanager
    def _func(fixtures_for_setup: list[str] | None = None) -> Generator:
        """Run actions before and after each test case.

        It aims to set up fixtures and dependencies and also clean
        the state of the test environment after each test finishes running.
        """
        db_cursor = None
        try:
            db_cursor = db_connection.cursor()

            # 1. Create schema to wrap everything in one place.
            # Disable triggers during setup.
            db_cursor.execute(
                f"""
                CREATE SCHEMA IF NOT EXISTS {random_schema};
                SET search_path TO {random_schema};
                SET session_replication_role = replica;
                """
            )
            db_connection.commit()

            # 2. Run all shared fixtures (the ones required for all the test cases) from fixtures/db/shared folder
            shared_db_fixtures_folder = Path(tests_root_path, "fixtures", "db", "shared")

            for filename in sorted(Path(shared_db_fixtures_folder).glob("**/*.sql")):
                with open(filename, "r", encoding="utf-8") as f:
                    db_cursor.execute(f.read())
                    db_connection.commit()

            # 3. Run test-specific fixtures to set up the required environment for test
            if fixtures_for_setup:
                specific_db_fixtures_folder = Path(tests_root_path, "fixtures", "db")
                for fixture_filename in fixtures_for_setup:
                    with open(Path(specific_db_fixtures_folder, fixture_filename), "r", encoding="utf-8") as f:
                        db_cursor.execute(f.read())
                        db_connection.commit()

            # 4. Reenable triggers before running tests.
            db_cursor.execute("SET session_replication_role = DEFAULT;")
            db_connection.commit()

            # 5. Run tests. yield cursor in case any extra interactions needs to be done in db within the test case
            yield db_cursor

        except Exception as e:
            db_connection.rollback()
            logger.error(e)
            raise e

        finally:
            # 5. Drop the test schema and everything it contains.
            if db_cursor:
                db_cursor.execute(f"DROP SCHEMA {random_schema} CASCADE;")
                db_cursor.execute("DROP SCHEMA IF EXISTS admin CASCADE;")
                db_cursor.execute("DROP SCHEMA IF EXISTS dbt CASCADE;")
                db_cursor.execute("DROP SCHEMA IF EXISTS geneva CASCADE;")
                db_cursor.execute("DROP SCHEMA IF EXISTS salesforce_exports CASCADE;")
                db_cursor.execute("DROP SCHEMA IF EXISTS dev_test CASCADE;")
                db_cursor.execute("DROP SCHEMA IF EXISTS test_depr CASCADE;")
                db_cursor.execute("DROP SCHEMA IF EXISTS dbt_test_empty CASCADE;")
                db_cursor.execute("DROP SCHEMA IF EXISTS public CASCADE;")
                db_cursor.execute("DROP GROUP IF EXISTS test_group;")
                db_cursor.execute("DROP USER IF EXISTS test_user;")
            db_connection.commit()

    return _func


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
def salesforce_generator_unit_test_pipeline():
    with open(
        Path(__file__).parent
        / "unit"
        / "generators"
        / "salesforce"
        / "fixtures"
        / "salesforce-generator-unit-test-pipeline.yaml",
        "r",
    ) as f:
        return yaml.safe_load(f)


@pytest.fixture
def mock_salesforce_describe_response():
    with open(
        Path(__file__).parent
        / "integration"
        / "workflows"
        / "salesforce"
        / "fixtures"
        / "salesforce_describe_response.json",
        "r",
    ) as f:
        return json.load(f)


@pytest.fixture
def mock_salesforce_describe_response_schema_evolution():
    with open(
        Path(__file__).parent
        / "integration"
        / "workflows"
        / "salesforce"
        / "fixtures"
        / "salesforce_describe_response_schema_evolution.json",
        "r",
    ) as f:
        return json.load(f)


def drop_all_user_roles(db_connection):
    """
    Drop all user-created roles from PostgreSQL database.

    Args:
        db_connection: Active psycopg2 connection object

    Returns:
        tuple: (successful_drops, failed_drops) - lists of role names
    """
    db_cursor = db_connection.cursor()

    # Always exclude these
    protected_roles = ["postgres", "rds_superuser", "rdsadmin", "test_baku_bl_sr"]

    successful_drops = []
    failed_drops = []

    try:
        # Get current user to exclude it
        db_cursor.execute("SELECT current_user")
        current_user = db_cursor.fetchone()[0]
        protected_roles.append(current_user)

        # Get all user roles to drop
        db_cursor.execute(
            """
            SELECT rolname
            FROM pg_roles
            WHERE rolname NOT LIKE 'pg_%%'
              AND rolname != ANY(%s)
            ORDER BY rolname
        """,
            (protected_roles,),
        )

        roles = db_cursor.fetchall()

        if not roles:
            print("No user roles to drop.")
            return successful_drops, failed_drops

        print(f"Found {len(roles)} roles to drop:")
        for role in roles:
            print(f"  - {role[0]}")

        # Drop each role
        for role in roles:
            role_name = role[0]
            try:
                # Handle dependencies
                # db_cursor.execute(f"REASSIGN OWNED BY {role_name} TO postgres")
                db_cursor.execute(f"DROP OWNED BY {role_name}")
                db_cursor.execute(f"DROP ROLE IF EXISTS {role_name}")
                db_connection.commit()

                successful_drops.append(role_name)
                print(f"✓ Dropped role: {role_name}")

            except Exception as e:
                failed_drops.append(role_name)
                print(f"✗ Failed to drop {role_name}: {e}")

        print(f"\nSummary: {len(successful_drops)} dropped, {len(failed_drops)} failed")

    except Exception as e:
        print(f"Error during role deletion: {e}")
        raise

    return successful_drops, failed_drops
