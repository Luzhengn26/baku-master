-- noqa: disable=all

---------
-- tables
---------

-- pipeline_event_log ------------------------------------------
CREATE TABLE IF NOT EXISTS baku_metadata.pipeline_event_log (
    id UUID        NOT NULL,
    created        TIMESTAMPTZ NOT NULL,
    updated        TIMESTAMPTZ NOT NULL,
    pipeline_id    UUID NOT NULL,
    pipeline_name  TEXT NOT NULL,
    pipeline_state SMALLINT NOT NULL,
    PRIMARY KEY (id, created)
) PARTITION BY RANGE (created);

-- indexes
CREATE INDEX IF NOT EXISTS pipeline_event_log_pipeline_id_idx
    ON baku_metadata.pipeline_event_log USING btree(pipeline_id);
CREATE INDEX IF NOT EXISTS pipeline_event_log_pipeline_name_idx
    ON baku_metadata.pipeline_event_log USING btree(pipeline_name);
CREATE INDEX IF NOT EXISTS pipeline_event_log_created_idx
    ON baku_metadata.pipeline_event_log USING btree(created);
CREATE INDEX IF NOT EXISTS pipeline_event_log_pipeline_state_idx
    ON baku_metadata.pipeline_event_log USING btree(pipeline_state);
----------------------------------------------------------------

-- job_event_log -----------------------------------------------
CREATE TABLE IF NOT EXISTS baku_metadata.job_event_log (
    id          UUID NOT NULL,
    created     TIMESTAMPTZ NOT NULL,
    updated     TIMESTAMPTZ NOT NULL,
    job_id      UUID NOT NULL,
    job_name    TEXT NOT NULL,
    job_type    TEXT NOT NULL,
    pipeline_id UUID NOT NULL,
    job_state   SMALLINT NOT NULL,
    event_info  JSONB,
    metrics     JSONB,
    PRIMARY KEY (id, created)
) PARTITION BY RANGE (created);

-- indexes
CREATE INDEX IF NOT EXISTS job_event_log_job_id_idx
    ON baku_metadata.job_event_log USING btree(job_id);
CREATE INDEX IF NOT EXISTS job_event_log_created_idx
    ON baku_metadata.job_event_log USING btree(created);
CREATE INDEX IF NOT EXISTS job_event_log_job_state_idx
    ON baku_metadata.job_event_log USING btree(job_state);
CREATE INDEX IF NOT EXISTS job_event_log_pipeline_id_idx
    ON baku_metadata.job_event_log USING btree(pipeline_id);
CREATE INDEX IF NOT EXISTS job_event_log_job_name_created_idx
    ON baku_metadata.job_event_log USING btree(job_name asc, created desc);
----------------------------------------------------------------

-- pipeline_control --------------------------------------------
CREATE TABLE baku_metadata.pipeline_control (
    namespace     TEXT NOT NULL,
    pipeline_name TEXT NOT NULL,
    is_active     BOOLEAN NOT NULL,
    is_paused     BOOLEAN NOT NULL DEFAULT FALSE,
    created       TIMESTAMPTZ NOT NULL,
    updated       TIMESTAMPTZ NOT NULL,
    CONSTRAINT pipeline_control_pkey PRIMARY KEY (namespace, pipeline_name)
);

----------------------------------------------------------------

-- pipeline_control_history ------------------------------------
CREATE TABLE baku_metadata.pipeline_control_history (
    history_created  TIMESTAMPTZ NOT NULL,
    history_action   TEXT NOT NULL,
    namespace        TEXT NOT NULL,
    pipeline_name    TEXT NOT NULL,
    is_active        BOOLEAN NOT NULL,
    is_paused        BOOLEAN NOT NULL DEFAULT FALSE,
    session_username TEXT,
    created          TIMESTAMPTZ NOT NULL,
    updated          TIMESTAMPTZ NOT NULL,
    CONSTRAINT pipeline_control_history_pkey PRIMARY KEY (namespace, pipeline_name, history_created)
);

----------------------------------------------------------------

------------
-- functions
------------

-- Helper aggregate for merging event_info fields.
CREATE FUNCTION jsonb_merge(JSONB, JSONB)
    RETURNS JSONB
    LANGUAGE 'sql'
AS $BODY$
    SELECT $1 || $2;
$BODY$;

CREATE AGGREGATE jsonb_merge (JSONB) (
    sfunc = jsonb_merge,
    stype = JSONB,
    initcond = '{}'
);

-- this view is intended to fetch job error messages of a pipeline by looking up pipeline_name
-- usage: SELECT * FROM baku_metadata.job_exception_messages  where pipeline_name = 'Cerium_Devices';

CREATE OR REPLACE VIEW baku_metadata.job_exception_messages
AS
WITH l AS (
    SELECT DISTINCT
        pipeline_name,
        FIRST_VALUE(
            pipeline_id
        ) OVER (PARTITION BY pipeline_name ORDER BY created DESC) AS pipeline_id
    FROM baku_metadata.pipeline_event_log
)
SELECT
    pipeline_name AS "pipeline_name",
    baku_metadata.job_event_log.job_name AS "job_name",
    baku_metadata.job_event_log.pipeline_id AS "pipeline_id",
    baku_metadata.job_event_log.created AS "created",
    baku_metadata.job_event_log.job_state::INTEGER AS "job_state",
    baku_metadata.job_event_log.event_info ->> 'exception_class' AS "exception_type",
    COALESCE(
        (
            baku_metadata.job_event_log.event_info #> '{exception_object, message}'
        )::TEXT,
        baku_metadata.job_event_log.event_info ->> 'exception_message'::TEXT
    ) AS "exception_message",
    baku_metadata.job_event_log.event_info ->> 'exception_traceback' AS "exception_traceback"
FROM baku_metadata.job_event_log
INNER JOIN l
    ON job_event_log.pipeline_id = l.pipeline_id
WHERE baku_metadata.job_event_log.job_state = 300;

CREATE TABLE IF NOT EXISTS baku_metadata.pipeline_execution_queue (
    execution_id        UUID NOT NULL DEFAULT UUID_GENERATE_V4() PRIMARY KEY,
    pipeline_config     TEXT NOT NULL,
    pipeline_parameters TEXT,
    created_by          TEXT NOT NULL DEFAULT CURRENT_USER,
    created             TIMESTAMPTZ NOT NULL,
    updated             TIMESTAMPTZ NOT NULL,
    run_after           TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Archive pipeline execution when they are removed from execution queue.
CREATE TABLE IF NOT EXISTS baku_metadata.pipeline_execution_queue_archive (
    execution_id        UUID NOT NULL PRIMARY KEY,
    pipeline_config     TEXT NOT NULL,
    pipeline_parameters TEXT,
    created_by          TEXT NOT NULL,
    created             TIMESTAMPTZ NOT NULL,
    updated             TIMESTAMPTZ NOT NULL,
    run_after           TIMESTAMPTZ NOT NULL,
    archived            TIMESTAMPTZ NOT NULL
);


CREATE OR REPLACE FUNCTION ARCHIVE_PIPELINE_EXECUTION() RETURNS TRIGGER AS
$$BEGIN
    INSERT INTO baku_metadata.pipeline_execution_queue_archive(execution_id, pipeline_config, pipeline_parameters, created_by, created, updated, run_after)
        VALUES (OLD.execution_id, OLD.pipeline_config, OLD.pipeline_parameters, OLD.created_by, OLD.created, OLD.updated, OLD.run_after);
   RETURN OLD;
END;$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS archive_pipeline_execution ON baku_metadata.pipeline_execution_queue;
CREATE TRIGGER archive_pipeline_execution
BEFORE DELETE ON baku_metadata.pipeline_execution_queue FOR EACH ROW
EXECUTE PROCEDURE ARCHIVE_PIPELINE_EXECUTION();

CREATE TABLE IF NOT EXISTS baku_metadata.pipeline_status_codes (
    status_code  INTEGER PRIMARY KEY,
    status_name  TEXT,
    status_group TEXT,
    created      TIMESTAMPTZ NOT NULL,
    updated      TIMESTAMPTZ NOT NULL
);

INSERT INTO baku_metadata.pipeline_status_codes (
    status_code, status_name, status_group
)
VALUES
(0, 'NOT STARTED', 'NOT STARTED'),
(100, 'IN PROGRESS', 'IN PROGRESS'),
(200, 'SUCCESS', 'SUCCESS'),
(201, 'SKIPPED', 'SKIPPED'),
(202, 'INACTIVE', 'SKIPPED'),
(203, 'LOCKED', 'SKIPPED'),
(206, 'WARNING', 'SUCCESS'),
(300, 'FAILED', 'FAILED');

---------------
-- views
---------------

-- view for baku_metadata.jobs
CREATE OR REPLACE VIEW baku_metadata.jobs AS
SELECT
    DISTINCT ON (j.job_id) j.job_id                                                                  AS id,
    j.pipeline_id,
    j.job_name                                                                                       AS name,
    last_value(j.job_state)
    OVER (PARTITION BY j.job_id ORDER BY j.created ROWS BETWEEN CURRENT ROW AND UNBOUNDED FOLLOWING) AS state,
    first_value(j.created) OVER (PARTITION BY j.job_id ORDER BY j.created)                           AS created,
    last_value(j.created)
    OVER (PARTITION BY j.job_id ORDER BY j.created ROWS BETWEEN CURRENT ROW AND UNBOUNDED FOLLOWING) AS updated,
    min(
        CASE
            WHEN j.job_state = 100 THEN j.created
            ELSE NULL::timestamp with time zone
        END
    )
    OVER (PARTITION BY j.job_id)                                                                     AS start_time,
    max(
        CASE
            WHEN j.job_state = ANY (ARRAY [200, 300]) THEN j.created
            ELSE NULL::timestamp with time zone
        END
    )
    OVER (PARTITION BY j.job_id)                                                                     AS end_time,
    last_value(j.event_info)
    OVER (PARTITION BY j.job_id ORDER BY j.created ROWS BETWEEN CURRENT ROW AND UNBOUNDED FOLLOWING) AS event_info
FROM baku_metadata.job_event_log j;


-- view for baku_metadata.pipeline_state
CREATE OR REPLACE VIEW baku_metadata.pipeline_state AS
WITH status_codes AS (
    SELECT
        0                   AS status_id,
        'Not started'::text AS status_name
    UNION ALL
    SELECT
        100,
        'Running'::text AS text
    UNION ALL
    SELECT
        200,
        'Success'::text AS text
    UNION ALL
    SELECT
        300,
        'Failed'::text AS text
), pipeline_names AS (
    SELECT DISTINCT
        pipeline_event_log.pipeline_id,
        pipeline_event_log.pipeline_name
    FROM baku_metadata.pipeline_event_log
), job_log AS (
    SELECT DISTINCT
        job_event_log.pipeline_id,
        job_event_log.job_id,
        job_event_log.job_name,
        first_value(job_event_log.created)
        OVER (PARTITION BY job_event_log.pipeline_id, job_event_log.job_id ORDER BY job_event_log.created ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS job_started,
        last_value(job_event_log.created)
        OVER (PARTITION BY job_event_log.pipeline_id, job_event_log.job_id ORDER BY job_event_log.created ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS last_update,
        last_value(job_event_log.job_state)
        OVER (PARTITION BY job_event_log.pipeline_id, job_event_log.job_id ORDER BY job_event_log.created ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS current_state
    FROM baku_metadata.job_event_log
)
SELECT
    job_log.pipeline_id,
    pipeline_names.pipeline_name,
    job_log.job_id,
    job_log.job_name,
    job_log.job_started,
    job_log.last_update,
    status_codes.status_name AS current_status
FROM job_log
INNER JOIN pipeline_names
    USING (pipeline_id)
INNER JOIN status_codes
    ON status_codes.status_id = job_log.current_state;


-- view for baku_metadata.pipelines
CREATE OR REPLACE VIEW baku_metadata.pipelines AS
SELECT
    p.pipeline_id         AS id,
    p.pipeline_name       AS name,
    max(p.pipeline_state) AS state,
    min(p.created)        AS created,
    max(p.created)        AS updated,
    min(
        CASE
            WHEN p.pipeline_state = 100 THEN p.created
            ELSE NULL::timestamp with time zone
        END
    )                     AS start_time,
    max(
        CASE
            WHEN s.status_group = ANY (ARRAY ['SUCCESS'::text, 'SKIPPED'::text, 'FAILED'::text]) THEN p.created
            ELSE NULL::timestamp with time zone
        END
    )                     AS end_time
FROM baku_metadata.pipeline_event_log p
INNER JOIN baku_metadata.pipeline_status_codes s
    ON p.pipeline_state = s.status_code
GROUP BY p.pipeline_id, p.pipeline_name;

-- noqa: enable=all
