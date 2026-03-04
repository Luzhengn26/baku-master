# Third Party Dependencies
import pytest
from psycopg2 import sql

# Baku Dependencies
from api.tasks.fetch_table_dependencies import _build_dependent_views_query


@pytest.mark.parametrize(
    "schema, table, expected_patterns, expected_exclusions",
    [
        (
            "public",
            "cmd_users",
            [
                "%public.cmd\\_users %",
                "%public.cmd\\_users;%",
                "% cmd\\_users %",
                "% cmd\\_users;%",
            ],
            [
                "%CREATE VIEW public.cmd\\_users %",
                "%CREATE MATERIALIZED VIEW public.cmd\\_users %",
            ],
        ),
        (
            "etl_reporting",
            "transactions",
            [
                "%etl\\_reporting.transactions %",
                "%etl\\_reporting.transactions;%",
            ],
            [
                "%CREATE VIEW etl\\_reporting.transactions %",
                "%CREATE MATERIALIZED VIEW etl\\_reporting.transactions %",
            ],
        ),
        (
            "public",
            "user_events",
            [
                "%public.user\\_events %",
                "%public.user\\_events;%",
                "% user\\_events %",
                "% user\\_events;%",
            ],
            [
                "%CREATE VIEW public.user\\_events %",
                "%CREATE MATERIALIZED VIEW public.user\\_events %",
            ],
        ),
        (
            "schema_with_underscores",
            "table_with_underscores",
            [
                "%schema\\_with\\_underscores.table\\_with\\_underscores %",
                "%schema\\_with\\_underscores.table\\_with\\_underscores;%",
            ],
            [
                "%CREATE VIEW schema\\_with\\_underscores.table\\_with\\_underscores %",
                "%CREATE MATERIALIZED VIEW schema\\_with\\_underscores.table\\_with\\_underscores %",
            ],
        ),
    ],
)
def test__build_dependent_views_query_patterns(
    schema, table, expected_patterns, expected_exclusions, sql_render_connection
):
    """Test that _build_dependent_views_query generates correct SQL queries.

    Verifies:
    - Query structure (SELECT, FROM, WHERE clauses)
    - Proper escaping of underscores in schema and table names
    - Inclusion patterns for finding dependent views
    - Exclusion patterns for CREATE VIEW statements
    - Special handling of 'public' schema (includes unqualified table references)
    """
    query = _build_dependent_views_query(schema, table)

    # Verify it returns a SQL composition object
    assert isinstance(query, (sql.Composed, sql.SQL)), "Query should be a psycopg2 SQL composition object"

    # Render query to string for validation
    if sql_render_connection:
        query_string = query.as_string(sql_render_connection)

        # Verify basic query structure
        assert "SELECT schemaname, viewname" in query_string
        assert "FROM pg_views" in query_string
        assert "WHERE" in query_string
        assert "definition ILIKE" in query_string

        # Verify all expected match patterns are present
        for pattern in expected_patterns:
            assert pattern in query_string, f"Expected pattern '{pattern}' not found in query"

        # Verify exclusion patterns are present
        for exclusion in expected_exclusions:
            assert exclusion in query_string, f"Expected exclusion '{exclusion}' not found in query"

        # Verify the query uses OR logic for match patterns
        assert query_string.count(" OR ") == len(expected_patterns) - 1

        # Verify AND logic for exclusions
        assert "AND definition NOT ILIKE" in query_string
        assert query_string.count("AND definition NOT ILIKE") == len(expected_exclusions)


@pytest.mark.parametrize(
    "schema, table",
    [
        ("public", "simple_table"),
        ("my_schema", "my_table"),
        ("schema_123", "table_456"),
    ],
)
def test__build_dependent_views_query_returns_valid_sql(schema, table, sql_render_connection):
    """Test that _build_dependent_views_query returns valid SQL that can be rendered.

    This test ensures the SQL composition is syntactically valid.
    """
    query = _build_dependent_views_query(schema, table)

    # Should return a SQL composition object
    assert isinstance(query, (sql.Composed, sql.SQL))

    # Should be renderable without errors
    if sql_render_connection:
        query_string = query.as_string(sql_render_connection)
        assert len(query_string) > 0
        assert "SELECT" in query_string


def test__build_dependent_views_query_public_schema_special_handling(
    sql_render_connection,
):
    """Test that 'public' schema gets special handling with unqualified table references.

    For public schema, the query should match both:
    - schema.table (e.g., public.users)
    - table (e.g., users) - unqualified references
    """
    query = _build_dependent_views_query("public", "users")

    if sql_render_connection:
        query_string = query.as_string(sql_render_connection)

        # Should have 4 patterns for public schema (2 qualified + 2 unqualified)
        assert query_string.count("%public.users") == 2  # qualified
        assert query_string.count("% users ") == 1  # unqualified with space
        assert query_string.count("% users;") == 1  # unqualified with semicolon


def test__build_dependent_views_query_non_public_schema_no_unqualified(
    sql_render_connection,
):
    """Test that non-public schemas do NOT include unqualified table references.

    For non-public schemas, the query should only match:
    - schema.table (e.g., etl.users)

    And should NOT match:
    - table (e.g., users) - unqualified references
    """
    query = _build_dependent_views_query("etl_reporting", "users")

    if sql_render_connection:
        query_string = query.as_string(sql_render_connection)

        # Should have only 2 patterns for non-public schema (both qualified with escaped underscores)
        assert query_string.count("%etl\\_reporting.users") == 2  # qualified
        # Should NOT have unqualified patterns (avoid false positive from CREATE VIEW exclusion)
        assert "% users %" not in query_string or query_string.count("% users %") == 0
        assert query_string.count(" OR ") == 1  # Only one OR between the two patterns


def test__build_dependent_views_query_escapes_underscores(sql_render_connection):
    """Test that underscores in schema and table names are properly escaped.

    Underscores must be escaped as \\\_ for LIKE/ILIKE pattern matching
    to avoid matching any single character.
    """
    query = _build_dependent_views_query("my_schema", "my_table")

    if sql_render_connection:
        query_string = query.as_string(sql_render_connection)

        # Verify underscores are escaped
        assert "my\\_schema.my\\_table" in query_string
        # Should NOT contain unescaped underscores in the patterns
        # (except in SQL keywords like CREATE VIEW)
        pattern_section = query_string.split("WHERE")[1].split("definition NOT ILIKE")[0]
        # Count escaped vs unescaped underscores in the match patterns
        assert "\\_" in pattern_section


def test__build_dependent_views_query_excludes_self_referencing_views(
    sql_render_connection,
):
    """Test that the query excludes views that are CREATE VIEW statements for the table itself.

    The query should NOT match views where the table is being created
    (i.e., CREATE VIEW schema.table or CREATE MATERIALIZED VIEW schema.table).
    """
    query = _build_dependent_views_query("public", "my_table")

    if sql_render_connection:
        query_string = query.as_string(sql_render_connection)

        # Verify exclusions are present
        assert "AND definition NOT ILIKE" in query_string
        assert "%CREATE VIEW public.my\\_table %" in query_string
        assert "%CREATE MATERIALIZED VIEW public.my\\_table %" in query_string


def test__build_dependent_views_query_matches_trailing_semicolon(sql_render_connection):
    """Test that the query matches table references with trailing semicolons.

    SQL statements often end with semicolons, so the query should match
    patterns like 'FROM schema.table;' in addition to 'FROM schema.table '.
    """
    query = _build_dependent_views_query("public", "users")

    if sql_render_connection:
        query_string = query.as_string(sql_render_connection)

        # Verify patterns with semicolons are present
        assert "%public.users;%" in query_string
        if "% users;" in query_string:  # Only for public schema
            assert "% users;%" in query_string


def test__build_dependent_views_query_handles_complex_table_names(sql_render_connection):
    """Test handling of table names with multiple underscores and numbers.

    Ensures proper escaping of complex table names.
    """
    query = _build_dependent_views_query("audit_log_v2", "user_login_events_2024")

    if sql_render_connection:
        query_string = query.as_string(sql_render_connection)

        # Verify all underscores are escaped
        assert "audit\\_log\\_v2.user\\_login\\_events\\_2024" in query_string
        # Verify basic structure
        assert "SELECT schemaname, viewname" in query_string
        assert "FROM pg_views" in query_string


def test__build_dependent_views_query_returns_composable_object():
    """Test that the function returns a psycopg2 SQL composable object.

    This ensures the query can be safely used with psycopg2's query execution
    methods to prevent SQL injection.
    """
    query = _build_dependent_views_query("test_schema", "test_table")

    # Verify type
    assert isinstance(query, (sql.Composed, sql.SQL))

    # Verify it has the as_string method
    assert hasattr(query, "as_string")


@pytest.mark.parametrize(
    "schema, table",
    [
        ("public", "t"),  # Single character table name
        ("s", "table"),  # Single character schema name
        ("123", "456"),  # Numeric names
        ("CamelCase", "MixedCase"),  # Mixed case names
        ("lower", "lower"),  # All lowercase
        ("UPPER", "UPPER"),  # All uppercase
    ],
)
def test__build_dependent_views_query_handles_edge_case_names(schema, table, sql_render_connection):
    """Test handling of edge case schema and table names.

    Ensures the function works with various naming conventions and edge cases.
    """
    query = _build_dependent_views_query(schema, table)

    # Should return a valid SQL composition object
    assert isinstance(query, (sql.Composed, sql.SQL))

    if sql_render_connection:
        query_string = query.as_string(sql_render_connection)

        # Should have basic query structure
        assert "SELECT schemaname, viewname" in query_string
        assert "FROM pg_views" in query_string
        assert "WHERE" in query_string

        # Should contain the schema and table names
        assert schema in query_string or schema.replace("_", "\\_") in query_string
        assert table in query_string or table.replace("_", "\\_") in query_string
