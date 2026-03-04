# Python Standard Library
from datetime import datetime, timedelta

# Third Party Dependencies
import psycopg2
from psycopg2 import sql
from psycopg2.extras import RealDictCursor

# Baku Dependencies
from api.logger import get_logger

from .utils import get_baku_db_credentials

logger = get_logger("api")


def add_pipeline_to_execution_queue(
    pipeline_path: str, created_by: str, run_after_in_minutes: int | None = None
) -> None:
    insert_data = {
        "pipeline_config": pipeline_path,
        "created_by": created_by,
    }

    if run_after_in_minutes:
        insert_data["run_after"] = datetime.now() + timedelta(minutes=run_after_in_minutes)

    query = sql.SQL(
        """
        INSERT INTO baku_metadata.pipeline_execution_queue ({insert_columns})
        VALUES ({insert_values});
        """
    ).format(
        insert_columns=sql.SQL(", ").join(sql.Identifier(col) for col in insert_data.keys()),
        insert_values=sql.SQL(", ").join(sql.Literal(val) for val in insert_data.values()),
    )

    with psycopg2.connect(**get_baku_db_credentials()) as conn:
        conn.autocommit = True
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query)

    logger.info(f"Pipeline {pipeline_path} has been added by {created_by} to the execution queue")
