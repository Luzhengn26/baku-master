# Python Standard Library
import os

# Third Party Dependencies
import psycopg2
from psycopg2.extras import DictCursor


def run_query(sql):
    result = []
    try:
        con = psycopg2.connect(os.environ["BAKU_METADATA_DB_DSN"])
        with con.cursor(cursor_factory=DictCursor) as cur:
            cur.execute(sql)
            result = cur.fetchall()
    except Exception as err:
        print(f"Query failed: {err}")
    finally:
        try:
            con.close()
        except Exception as err:
            print(f"Could not close connection: {err}")
    return result


def get_pipeline_last_run(read_namespace):
    return run_query(
        """
SELECT
  pipeline_name,
  round(EXTRACT(EPOCH FROM CURRENT_TIMESTAMP - created) / 60) :: INT AS duration_since_last_run,
  CASE
    WHEN pipeline_state < 200 THEN 'Running'
    WHEN pipeline_state = 200 THEN 'Success'
    WHEN pipeline_state IN (201, 202, 203) THEN 'Skipped'
    WHEN pipeline_state = 300 THEN 'Failed'
  END AS last_status
FROM baku_metadata.pipeline_event_log a
JOIN (
  SELECT
    pipeline_name,
    max(created) AS created
  FROM baku_metadata.pipeline_event_log
  WHERE created >= CURRENT_TIMESTAMP - INTERVAL '24 hours'
  GROUP BY pipeline_name
) b USING (pipeline_name, created);
    """
    )


def get_pipeline_status(read_namespace):
    return run_query(
        f"""
SELECT
  c.pipeline_name,
  c.is_active,
  l.pipeline_name IS NOT NULL AS is_locked
FROM baku_metadata.pipeline_control c
LEFT JOIN baku_metadata.pipeline_locks l ON l.pipeline_name = c.pipeline_name
                                         AND l.write_namespace = c.namespace
WHERE c.namespace = '{read_namespace}';
    """
    )
