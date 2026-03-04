# Third Party Dependencies
import pytest

# Baku Dependencies
from scripts.iam_automation.redshift import RedshiftClient


@pytest.fixture()
def _redshift_env(monkeypatch):
    """Set the four required REDSHIFT_* env vars."""
    monkeypatch.setenv("REDSHIFT_HOST", "test-host.example.com")
    monkeypatch.setenv("REDSHIFT_PORT", "5439")
    monkeypatch.setenv("REDSHIFT_USER", "admin")
    monkeypatch.setenv("REDSHIFT_PASSWORD", "admin-secret")


class TestRedshiftClientConnect:
    @pytest.mark.usefixtures("_redshift_env")
    def test_connect_reads_env_vars(self, mocker):
        # Given
        mock_connect = mocker.patch("scripts.iam_automation.redshift.psycopg2.connect")

        # When
        client = RedshiftClient()
        client.connect()

        # Then
        mock_connect.assert_called_once_with(
            host="test-host.example.com",
            port=5439,
            user="admin",
            password="admin-secret",
            dbname="n26",
        )

    @pytest.mark.usefixtures("_redshift_env")
    def test_connect_sets_autocommit(self, mocker):
        # Given
        mock_conn = mocker.MagicMock()
        mocker.patch("scripts.iam_automation.redshift.psycopg2.connect", return_value=mock_conn)

        # When
        client = RedshiftClient()
        client.connect()

        # Then
        assert mock_conn.autocommit is True

    def test_connect_raises_when_env_var_missing(self, monkeypatch):
        # Given — ensure none of the vars are set
        for var in ("REDSHIFT_HOST", "REDSHIFT_PORT", "REDSHIFT_USER", "REDSHIFT_PASSWORD"):
            monkeypatch.delenv(var, raising=False)

        # When / Then
        with pytest.raises(KeyError):
            RedshiftClient()


class TestRedshiftClientContextManager:
    @pytest.mark.usefixtures("_redshift_env")
    def test_context_manager_opens_and_closes(self, mocker):
        # Given
        mock_conn = mocker.MagicMock()
        mocker.patch("scripts.iam_automation.redshift.psycopg2.connect", return_value=mock_conn)

        # When
        with RedshiftClient() as client:
            assert client._conn is mock_conn

        # Then
        mock_conn.close.assert_called_once()

    @pytest.mark.usefixtures("_redshift_env")
    def test_context_manager_closes_on_exception(self, mocker):
        # Given
        mock_conn = mocker.MagicMock()
        mocker.patch("scripts.iam_automation.redshift.psycopg2.connect", return_value=mock_conn)

        # When
        with pytest.raises(RuntimeError):
            with RedshiftClient():
                raise RuntimeError("boom")

        # Then
        mock_conn.close.assert_called_once()


class TestBuildCreateUserStatements:
    def test_returns_two_sql_statements(self):
        password_md5 = "md5d8578edf8458ce06fbc5bb76a58c5ca4"
        stmts = RedshiftClient.build_create_user_statements("jane_doe", password_md5)

        assert len(stmts) == 2
        assert 'CREATE USER "jane_doe"' in stmts[0]
        assert password_md5 in stmts[0]
        assert "CONNECTION LIMIT 3" in stmts[0]
        assert "SESSION TIMEOUT 1800" in stmts[0]
        assert 'ALTER USER "jane_doe"' in stmts[1]
        assert "enable_case_sensitive_super_attribute" in stmts[1]

    def test_rejects_invalid_username(self):
        with pytest.raises(ValueError, match="Invalid Redshift username"):
            RedshiftClient.build_create_user_statements("; DROP TABLE users", "md5abc123")


class TestRedshiftClientCreateUser:
    @pytest.mark.usefixtures("_redshift_env")
    def test_create_user_executes_statements_from_build(self, mocker):
        # Given
        mock_conn = mocker.MagicMock()
        mock_cursor = mocker.MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        mocker.patch("scripts.iam_automation.redshift.psycopg2.connect", return_value=mock_conn)

        password_md5 = "md5abc123"
        expected = RedshiftClient.build_create_user_statements("jane_doe", password_md5)

        # When
        with RedshiftClient() as client:
            client.create_user("jane_doe", password_md5)

        # Then — executes exactly the statements from build_create_user_statements
        assert mock_cursor.execute.call_count == 2
        for i, stmt in enumerate(expected):
            assert mock_cursor.execute.call_args_list[i][0][0] == stmt

        mock_cursor.close.assert_called_once()

    @pytest.mark.usefixtures("_redshift_env")
    def test_create_user_rejects_invalid_username(self, mocker):
        # Given
        mock_conn = mocker.MagicMock()
        mocker.patch("scripts.iam_automation.redshift.psycopg2.connect", return_value=mock_conn)

        invalid_usernames = ["; DROP TABLE users", "user@name", "", "UpperCase", "123start"]

        with RedshiftClient() as client:
            for bad_name in invalid_usernames:
                with pytest.raises(ValueError, match="Invalid Redshift username"):
                    client.create_user(bad_name, "md5abc123")
