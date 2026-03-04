# Third Party Dependencies
from psycopg2 import sql

# Baku Dependencies
from api import tasks
from api.logger import get_logger
from api.tasks.utils import run_query

logger = get_logger("api")


def fetch_table_dependencies(schema, table) -> dict:
    redshift_credentials = tasks.get_redshift_credentials()
    return {
        "metabase": _fetch_metabase_dependencies(schema, table, redshift_credentials, logger),
        "redshift_dwh_views": _fetch_dependent_views(schema, table, redshift_credentials, logger),
        "files": _fetch_dependent_files(table, logger),
    }


def _fetch_dependent_files(table, logger) -> dict:
    """Return all files from Github where specified table is mentioned"""
    results = {}
    github_files = tasks.github_search_files(term=table)
    for repo, files in github_files.items():
        paths = [f["path"] for f in files]
        results[repo] = paths
        logger.info(f"{len(paths)} files found in {repo} repository.")
    return results


def _build_dependent_views_query(schema, table):
    """Builds the SQL query to fetch dependent views for a given table."""
    # Escape underscores for LIKE pattern matching
    schema_escaped = schema.replace("_", "\\_")
    table_escaped = table.replace("_", "\\_")

    # Build match patterns using sql.Literal for safe injection
    match_patterns = [
        sql.Literal(f"%{schema_escaped}.{table_escaped} %"),
        sql.Literal(f"%{schema_escaped}.{table_escaped};%"),
    ]
    if schema == "public":
        match_patterns.extend(
            [
                sql.Literal(f"% {table_escaped} %"),
                sql.Literal(f"% {table_escaped};%"),
            ]
        )

    # Build query with safe composition
    like_conditions = sql.SQL(" OR ").join(
        [sql.SQL("definition ILIKE {}").format(pattern) for pattern in match_patterns]
    )

    query = sql.SQL(
        """
        SELECT schemaname, viewname
        FROM pg_views
        WHERE ({like_conditions})
            AND definition NOT ILIKE {exclude_view}
            AND definition NOT ILIKE {exclude_mat_view};
    """
    ).format(
        like_conditions=like_conditions,
        exclude_view=sql.Literal(f"%CREATE VIEW {schema_escaped}.{table_escaped} %"),
        exclude_mat_view=sql.Literal(f"%CREATE MATERIALIZED VIEW {schema_escaped}.{table_escaped} %"),
    )
    return query


def _fetch_dependent_views(schema, table, db_credentials, logger) -> list:
    """Returns views that use a given table as reference.

    Example:
        >>> _fetch_dependent_views('etl_reporting', 'cmd_users', <db-credentials>)
        ['public.cmd_users']
    """
    query = _build_dependent_views_query(schema, table)

    views = [f"{item['schemaname']}.{item['viewname']}" for item in run_query(query, db_credentials)]
    logger.info(f"{len(views)} views found in database {db_credentials['database']}.")
    return views


def _fetch_metabase_dependencies(schema, table, db_credentials, logger) -> dict:
    """Return all Dashboards and Questions in any instance of Metabase that contains references for
    a specific table. It only return items that were used in the last 60 days.

    Example:
        >>> _fetch_metabase_dependencies('etl_reporting', 'cmd_users', <db-credentials>)
        [{
            "playground": {
                "dashboards": [],
                "questions": ["https://metabase-playground.tech26.de/question/123"]
            },
            "marketing": {
              "dashboards": [],
              "questions": ["https://metabase-marketing.tech26.de/question/321"]
            }
        }]
    """

    # Build regex pattern for matching table references using sql.Literal for safety
    if schema == "public":
        # Match optional schema prefix for public schema
        pattern = r"\\b(" + schema + r"\\.)?" + table + r"\\b"
    else:
        # Require schema prefix for non-public schemas
        pattern = r"\\b" + schema + r"\\." + table + r"\\b"

    query = sql.SQL(
        """
        WITH
          all_queries AS (
            SELECT
                cluster_name,
                query_text,
                start_time,
                user_id
            FROM sys_serverless.sys_query_history
            UNION ALL
            SELECT
                cluster_name,
                query_text,
                start_time,
                user_id
            FROM sys.sys_query_history
          ),
          all_users AS (
            SELECT
                user_id,
                user_name,
                cluster_name
            FROM sys_serverless.sys_users
            UNION ALL
            SELECT
                user_id,
                user_name,
                cluster_name
            FROM sys.sys_users
           ),
           qualifying_queries AS (
            SELECT
                q.cluster_name,
                u.user_name,
                CASE WHEN q.cluster_name in ('generic', 'provisioned')
                    THEN REGEXP_REPLACE(
                            u.user_name, '(mb_+|mba_+|_pii_reader|_reader|_pseudonymized|__.*)', ''
                        )
                    ELSE q.cluster_name
                END AS mb_instance,
                split_part(split_part(q.query_text, '*/', 1), 'partner: "metabase", ', 2) AS mb_metadata,
                JSON_EXTRACT_PATH_TEXT(mb_metadata, 'dashboard_id') AS dashboard_id,
                JSON_EXTRACT_PATH_TEXT(mb_metadata, 'chart_id') AS chart_id
            FROM all_queries AS q
            JOIN all_users AS u
                ON u.user_id = q.user_id
                AND u.cluster_name = q.cluster_name
            WHERE q.start_time > (CURRENT_TIMESTAMP - interval '60 days')
                AND q.query_text LIKE '-- /* partner: "metabase"%'
                AND q.query_text ~ {pattern}
            ORDER BY q.start_time DESC
        )

        SELECT DISTINCT
            mb_instance,
            CASE
                WHEN len(dashboard_id) > 0
                THEN 'https://metabase-'|| mb_instance || '.tech26.de/dashboard/'|| dashboard_id
            END AS dashboard,
            CASE
                WHEN len(chart_id) > 0
                THEN 'https://metabase-'|| mb_instance || '.tech26.de/question/'|| chart_id
            END AS question
        FROM qualifying_queries
        WHERE (dashboard IS NOT NULL OR question IS NOT NULL);
    """
    ).format(pattern=sql.Literal(pattern))

    mb_items = {}
    for item in run_query(query, db_credentials):
        if item["mb_instance"] not in mb_items:
            mb_items[item["mb_instance"]] = {"dashboards": set(), "questions": set()}
        if item["dashboard"]:
            mb_items[item["mb_instance"]]["dashboards"].add(item["dashboard"])
        if item["question"]:
            mb_items[item["mb_instance"]]["questions"].add(item["question"])

    count = 0
    for mb_instance in mb_items.keys():
        for dep_type in mb_items[mb_instance].keys():
            count += len(mb_items[mb_instance][dep_type])
            mb_items[mb_instance][dep_type] = list(mb_items[mb_instance][dep_type])

    logger.info(f"{count} dashboards/questions found in Metabase.")
    return mb_items
