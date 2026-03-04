# Python Standard Library
import pathlib

# Third Party Dependencies
import pytest


@pytest.fixture(scope="session")
def external_psql_source(config):
    secrets_handler = config.secrets_handler
    return secrets_handler.get_service("postgresql_source_db", config.env_config)


@pytest.fixture(scope="session")
def load_fixtures_on_source_db(config, external_psql_source):
    fixtures_path = pathlib.Path(__file__).parent / "fixtures"
    for filename in fixtures_path.glob("**/*.sql"):
        external_psql_source.execute(filename.read_text())
    external_psql_source.close()


@pytest.fixture
def reset_source_db(external_psql_source):
    external_psql_source.execute(
        """
           SELECT pg_terminate_backend(pid)
           FROM pg_stat_activity
           WHERE pid <> pg_backend_pid()
           AND usename = 'test_baku_bl_sr'
           AND datname = 'test26'
        """
    )
    external_psql_source.execute(
        """
        TRUNCATE auditing.audit_log_dml RESTART IDENTITY CASCADE;
        """
    )
    external_psql_source.close()


@pytest.fixture
def audit_log_test_data():
    data = [
        {
            "event_id": "1",
            "rev_timestamp": "2020-02-18 16:50:25.611893+00:00",
            "rev_timestamp_int_ms": "1582044625612",
            "rev_timestamp_int": "1582044626",
            "tbl_schema": "public",
            "tbl_name": "device \t delimiter inside value",
            "operation": "I",
            "row_data": '{"id": 1}',
        },
        {
            "event_id": "2",
            "rev_timestamp": "2020-02-18 16:50:25.659954+00:00",
            "rev_timestamp_int_ms": "1582044625660",
            "rev_timestamp_int": "1582044626",
            "tbl_schema": "public",
            "tbl_name": "pairing_confirmation",
            "operation": "I",
            "row_data": '{"id": 2}',
        },
        {
            "event_id": "3",
            "rev_timestamp": "2020-02-18 16:50:26.113154+00:00",
            "rev_timestamp_int_ms": "1582044626113",
            "rev_timestamp_int": "1582044626",
            "tbl_schema": "public",
            "tbl_name": "device",
            "operation": "U",
            "row_data": '{"id": 3}',
        },
        {
            "event_id": "4",
            "rev_timestamp": "2020-02-18 16:50:26.115886+00:00",
            "rev_timestamp_int_ms": "1582044626116",
            "rev_timestamp_int": "1582044626",
            "tbl_schema": "public",
            "tbl_name": "pairing_confirmation",
            "operation": "D",
            "row_data": '{"id": 4}',
        },
        {
            "event_id": "5",
            "rev_timestamp": "2020-02-18 16:50:27.457272+00:00",
            "rev_timestamp_int_ms": "1582044627457",
            "rev_timestamp_int": "1582044627",
            "tbl_schema": "public",
            "tbl_name": "pin",
            "operation": "I",
            "row_data": '{"id": 5}',
        },
        {
            "event_id": "6",
            "rev_timestamp": "2020-02-18 16:56:54.801934+00:00",
            "rev_timestamp_int_ms": "1582045014802",
            "rev_timestamp_int": "1582045015",
            "tbl_schema": "public",
            "tbl_name": "device",
            "operation": "I",
            "row_data": '{"id": 6}',
        },
        {
            "event_id": "7",
            "rev_timestamp": "2020-02-18 16:56:54.805890+00:00",
            "rev_timestamp_int_ms": "1582045014806",
            "rev_timestamp_int": "1582045015",
            "tbl_schema": "public",
            "tbl_name": "pairing_confirmation",
            "operation": "I",
            "row_data": '{"id": 7}',
        },
        {
            "event_id": "8",
            "rev_timestamp": "2020-02-18 16:56:55.263999+00:00",
            "rev_timestamp_int_ms": "1582045015264",
            "rev_timestamp_int": "1582045015",
            "tbl_schema": "public",
            "tbl_name": "device",
            "operation": "U",
            "row_data": '{"id": 8}',
        },
        {
            "event_id": "9",
            "rev_timestamp": "2020-02-18 16:56:55.301483+00:00",
            "rev_timestamp_int_ms": "1582045015301",
            "rev_timestamp_int": "1582045015",
            "tbl_schema": "public",
            "tbl_name": "pairing_confirmation",
            "operation": "D",
            "row_data": '{"id": 9}',
        },
        {
            "event_id": "10",
            "rev_timestamp": "2020-02-18 16:56:56.961314+00:00",
            "rev_timestamp_int_ms": "1582045016961",
            "rev_timestamp_int": "1582045017",
            "tbl_schema": "public",
            "tbl_name": "pin",
            "operation": "I",
            "row_data": '{"id": 10}',
        },
    ]
    return data


@pytest.fixture
def source_table_columns():
    return [
        "event_id",
        "rev_timestamp",
        "rev_timestamp_int_ms",
        "rev_timestamp_int",
        "tbl_schema",
        "tbl_name",
        "operation",
        "row_data",
    ]


@pytest.fixture
def write_source_db_data(
    external_psql_source, audit_log_test_data, load_fixtures_on_source_db, source_table_columns, reset_source_db
):
    formatted_rows = []
    for row in audit_log_test_data:
        row_values = []
        for column in source_table_columns:
            row_values.append(row[column])
        formatted_rows.append(f"""'{("', '".join(row_values))}'""")

    new_line = "\n"
    query_data = f"{f'),{new_line}('.join(formatted_rows)}"
    query = f"INSERT INTO auditing.audit_log_dml ({', '.join(source_table_columns)}) VALUES " f"({query_data}); "
    external_psql_source.execute(query)
    external_psql_source.close()
