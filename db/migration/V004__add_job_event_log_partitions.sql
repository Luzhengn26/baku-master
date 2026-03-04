-- noqa: disable=all

---------
-- partitions
---------

---------
-- query to generate
---------

-- SELECT
--     'CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__' || to_char(m, 'YYYY_MM') || Chr(10) ||
--     '    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ' || '(''' || to_char(m, 'YYYY-MM-DD 00:00:00+00') || ''')' || ' TO ' || '(''' || to_char(m + interval '1 month', 'YYYY-MM-DD 00:00:00+00') || ''')' || ';' || Chr(10) ||
--     'CREATE INDEX job_event_log_' || to_char(m, 'YYYY_MM') || '_job_id_idx' || Chr(10) ||
--     '    ON partitions.baku_metadata__job_event_log__' || to_char(m, 'YYYY_MM') || ' USING btree (job_id);' || chr(10) ||
--     'CREATE INDEX job_event_log_' || to_char(m, 'YYYY_MM') || '_created_idx' || Chr(10) ||
--     '    ON partitions.baku_metadata__job_event_log__' || to_char(m, 'YYYY_MM') || ' USING btree (created);' || chr(10) ||
--     'CREATE INDEX job_event_log_' || to_char(m, 'YYYY_MM') || '_job_state_idx' || Chr(10) ||
--     '    ON partitions.baku_metadata__job_event_log__' || to_char(m, 'YYYY_MM') || ' USING btree (job_state);' || chr(10) ||
--     'CREATE INDEX job_event_log_' || to_char(m, 'YYYY_MM') || '_pipeline_id_idx' || Chr(10) ||
--     '    ON partitions.baku_metadata__job_event_log__' || to_char(m, 'YYYY_MM') || ' USING btree (pipeline_id);' || chr(10) ||
--     'CREATE INDEX job_event_log_' || to_char(m, 'YYYY_MM') || '_job_name_created_idx' || Chr(10) ||
--     '    ON partitions.baku_metadata__job_event_log__' || to_char(m, 'YYYY_MM') || ' USING btree (job_name asc, created desc);' || chr(10)
-- FROM generate_series('2023-01-01'::date, '2025-12-31'::date, interval '1 month') m;

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2023_01
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2023-01-01 00:00:00+00') TO ('2023-02-01 00:00:00+00');
CREATE INDEX job_event_log_2023_01_job_id_idx
    ON partitions.baku_metadata__job_event_log__2023_01 USING btree (job_id);
CREATE INDEX job_event_log_2023_01_created_idx
    ON partitions.baku_metadata__job_event_log__2023_01 USING btree (created);
CREATE INDEX job_event_log_2023_01_job_state_idx
    ON partitions.baku_metadata__job_event_log__2023_01 USING btree (job_state);
CREATE INDEX job_event_log_2023_01_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2023_01 USING btree (pipeline_id);
CREATE INDEX job_event_log_2023_01_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2023_01 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2023_02
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2023-02-01 00:00:00+00') TO ('2023-03-01 00:00:00+00');
CREATE INDEX job_event_log_2023_02_job_id_idx
    ON partitions.baku_metadata__job_event_log__2023_02 USING btree (job_id);
CREATE INDEX job_event_log_2023_02_created_idx
    ON partitions.baku_metadata__job_event_log__2023_02 USING btree (created);
CREATE INDEX job_event_log_2023_02_job_state_idx
    ON partitions.baku_metadata__job_event_log__2023_02 USING btree (job_state);
CREATE INDEX job_event_log_2023_02_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2023_02 USING btree (pipeline_id);
CREATE INDEX job_event_log_2023_02_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2023_02 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2023_03
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2023-03-01 00:00:00+00') TO ('2023-04-01 00:00:00+00');
CREATE INDEX job_event_log_2023_03_job_id_idx
    ON partitions.baku_metadata__job_event_log__2023_03 USING btree (job_id);
CREATE INDEX job_event_log_2023_03_created_idx
    ON partitions.baku_metadata__job_event_log__2023_03 USING btree (created);
CREATE INDEX job_event_log_2023_03_job_state_idx
    ON partitions.baku_metadata__job_event_log__2023_03 USING btree (job_state);
CREATE INDEX job_event_log_2023_03_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2023_03 USING btree (pipeline_id);
CREATE INDEX job_event_log_2023_03_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2023_03 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2023_04
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2023-04-01 00:00:00+00') TO ('2023-05-01 00:00:00+00');
CREATE INDEX job_event_log_2023_04_job_id_idx
    ON partitions.baku_metadata__job_event_log__2023_04 USING btree (job_id);
CREATE INDEX job_event_log_2023_04_created_idx
    ON partitions.baku_metadata__job_event_log__2023_04 USING btree (created);
CREATE INDEX job_event_log_2023_04_job_state_idx
    ON partitions.baku_metadata__job_event_log__2023_04 USING btree (job_state);
CREATE INDEX job_event_log_2023_04_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2023_04 USING btree (pipeline_id);
CREATE INDEX job_event_log_2023_04_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2023_04 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2023_05
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2023-05-01 00:00:00+00') TO ('2023-06-01 00:00:00+00');
CREATE INDEX job_event_log_2023_05_job_id_idx
    ON partitions.baku_metadata__job_event_log__2023_05 USING btree (job_id);
CREATE INDEX job_event_log_2023_05_created_idx
    ON partitions.baku_metadata__job_event_log__2023_05 USING btree (created);
CREATE INDEX job_event_log_2023_05_job_state_idx
    ON partitions.baku_metadata__job_event_log__2023_05 USING btree (job_state);
CREATE INDEX job_event_log_2023_05_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2023_05 USING btree (pipeline_id);
CREATE INDEX job_event_log_2023_05_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2023_05 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2023_06
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2023-06-01 00:00:00+00') TO ('2023-07-01 00:00:00+00');
CREATE INDEX job_event_log_2023_06_job_id_idx
    ON partitions.baku_metadata__job_event_log__2023_06 USING btree (job_id);
CREATE INDEX job_event_log_2023_06_created_idx
    ON partitions.baku_metadata__job_event_log__2023_06 USING btree (created);
CREATE INDEX job_event_log_2023_06_job_state_idx
    ON partitions.baku_metadata__job_event_log__2023_06 USING btree (job_state);
CREATE INDEX job_event_log_2023_06_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2023_06 USING btree (pipeline_id);
CREATE INDEX job_event_log_2023_06_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2023_06 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2023_07
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2023-07-01 00:00:00+00') TO ('2023-08-01 00:00:00+00');
CREATE INDEX job_event_log_2023_07_job_id_idx
    ON partitions.baku_metadata__job_event_log__2023_07 USING btree (job_id);
CREATE INDEX job_event_log_2023_07_created_idx
    ON partitions.baku_metadata__job_event_log__2023_07 USING btree (created);
CREATE INDEX job_event_log_2023_07_job_state_idx
    ON partitions.baku_metadata__job_event_log__2023_07 USING btree (job_state);
CREATE INDEX job_event_log_2023_07_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2023_07 USING btree (pipeline_id);
CREATE INDEX job_event_log_2023_07_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2023_07 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2023_08
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2023-08-01 00:00:00+00') TO ('2023-09-01 00:00:00+00');
CREATE INDEX job_event_log_2023_08_job_id_idx
    ON partitions.baku_metadata__job_event_log__2023_08 USING btree (job_id);
CREATE INDEX job_event_log_2023_08_created_idx
    ON partitions.baku_metadata__job_event_log__2023_08 USING btree (created);
CREATE INDEX job_event_log_2023_08_job_state_idx
    ON partitions.baku_metadata__job_event_log__2023_08 USING btree (job_state);
CREATE INDEX job_event_log_2023_08_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2023_08 USING btree (pipeline_id);
CREATE INDEX job_event_log_2023_08_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2023_08 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2023_09
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2023-09-01 00:00:00+00') TO ('2023-10-01 00:00:00+00');
CREATE INDEX job_event_log_2023_09_job_id_idx
    ON partitions.baku_metadata__job_event_log__2023_09 USING btree (job_id);
CREATE INDEX job_event_log_2023_09_created_idx
    ON partitions.baku_metadata__job_event_log__2023_09 USING btree (created);
CREATE INDEX job_event_log_2023_09_job_state_idx
    ON partitions.baku_metadata__job_event_log__2023_09 USING btree (job_state);
CREATE INDEX job_event_log_2023_09_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2023_09 USING btree (pipeline_id);
CREATE INDEX job_event_log_2023_09_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2023_09 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2023_10
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2023-10-01 00:00:00+00') TO ('2023-11-01 00:00:00+00');
CREATE INDEX job_event_log_2023_10_job_id_idx
    ON partitions.baku_metadata__job_event_log__2023_10 USING btree (job_id);
CREATE INDEX job_event_log_2023_10_created_idx
    ON partitions.baku_metadata__job_event_log__2023_10 USING btree (created);
CREATE INDEX job_event_log_2023_10_job_state_idx
    ON partitions.baku_metadata__job_event_log__2023_10 USING btree (job_state);
CREATE INDEX job_event_log_2023_10_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2023_10 USING btree (pipeline_id);
CREATE INDEX job_event_log_2023_10_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2023_10 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2023_11
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2023-11-01 00:00:00+00') TO ('2023-12-01 00:00:00+00');
CREATE INDEX job_event_log_2023_11_job_id_idx
    ON partitions.baku_metadata__job_event_log__2023_11 USING btree (job_id);
CREATE INDEX job_event_log_2023_11_created_idx
    ON partitions.baku_metadata__job_event_log__2023_11 USING btree (created);
CREATE INDEX job_event_log_2023_11_job_state_idx
    ON partitions.baku_metadata__job_event_log__2023_11 USING btree (job_state);
CREATE INDEX job_event_log_2023_11_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2023_11 USING btree (pipeline_id);
CREATE INDEX job_event_log_2023_11_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2023_11 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2023_12
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2023-12-01 00:00:00+00') TO ('2024-01-01 00:00:00+00');
CREATE INDEX job_event_log_2023_12_job_id_idx
    ON partitions.baku_metadata__job_event_log__2023_12 USING btree (job_id);
CREATE INDEX job_event_log_2023_12_created_idx
    ON partitions.baku_metadata__job_event_log__2023_12 USING btree (created);
CREATE INDEX job_event_log_2023_12_job_state_idx
    ON partitions.baku_metadata__job_event_log__2023_12 USING btree (job_state);
CREATE INDEX job_event_log_2023_12_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2023_12 USING btree (pipeline_id);
CREATE INDEX job_event_log_2023_12_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2023_12 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2024_01
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2024-01-01 00:00:00+00') TO ('2024-02-01 00:00:00+00');
CREATE INDEX job_event_log_2024_01_job_id_idx
    ON partitions.baku_metadata__job_event_log__2024_01 USING btree (job_id);
CREATE INDEX job_event_log_2024_01_created_idx
    ON partitions.baku_metadata__job_event_log__2024_01 USING btree (created);
CREATE INDEX job_event_log_2024_01_job_state_idx
    ON partitions.baku_metadata__job_event_log__2024_01 USING btree (job_state);
CREATE INDEX job_event_log_2024_01_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2024_01 USING btree (pipeline_id);
CREATE INDEX job_event_log_2024_01_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2024_01 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2024_02
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2024-02-01 00:00:00+00') TO ('2024-03-01 00:00:00+00');
CREATE INDEX job_event_log_2024_02_job_id_idx
    ON partitions.baku_metadata__job_event_log__2024_02 USING btree (job_id);
CREATE INDEX job_event_log_2024_02_created_idx
    ON partitions.baku_metadata__job_event_log__2024_02 USING btree (created);
CREATE INDEX job_event_log_2024_02_job_state_idx
    ON partitions.baku_metadata__job_event_log__2024_02 USING btree (job_state);
CREATE INDEX job_event_log_2024_02_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2024_02 USING btree (pipeline_id);
CREATE INDEX job_event_log_2024_02_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2024_02 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2024_03
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2024-03-01 00:00:00+00') TO ('2024-04-01 00:00:00+00');
CREATE INDEX job_event_log_2024_03_job_id_idx
    ON partitions.baku_metadata__job_event_log__2024_03 USING btree (job_id);
CREATE INDEX job_event_log_2024_03_created_idx
    ON partitions.baku_metadata__job_event_log__2024_03 USING btree (created);
CREATE INDEX job_event_log_2024_03_job_state_idx
    ON partitions.baku_metadata__job_event_log__2024_03 USING btree (job_state);
CREATE INDEX job_event_log_2024_03_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2024_03 USING btree (pipeline_id);
CREATE INDEX job_event_log_2024_03_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2024_03 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2024_04
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2024-04-01 00:00:00+00') TO ('2024-05-01 00:00:00+00');
CREATE INDEX job_event_log_2024_04_job_id_idx
    ON partitions.baku_metadata__job_event_log__2024_04 USING btree (job_id);
CREATE INDEX job_event_log_2024_04_created_idx
    ON partitions.baku_metadata__job_event_log__2024_04 USING btree (created);
CREATE INDEX job_event_log_2024_04_job_state_idx
    ON partitions.baku_metadata__job_event_log__2024_04 USING btree (job_state);
CREATE INDEX job_event_log_2024_04_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2024_04 USING btree (pipeline_id);
CREATE INDEX job_event_log_2024_04_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2024_04 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2024_05
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2024-05-01 00:00:00+00') TO ('2024-06-01 00:00:00+00');
CREATE INDEX job_event_log_2024_05_job_id_idx
    ON partitions.baku_metadata__job_event_log__2024_05 USING btree (job_id);
CREATE INDEX job_event_log_2024_05_created_idx
    ON partitions.baku_metadata__job_event_log__2024_05 USING btree (created);
CREATE INDEX job_event_log_2024_05_job_state_idx
    ON partitions.baku_metadata__job_event_log__2024_05 USING btree (job_state);
CREATE INDEX job_event_log_2024_05_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2024_05 USING btree (pipeline_id);
CREATE INDEX job_event_log_2024_05_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2024_05 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2024_06
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2024-06-01 00:00:00+00') TO ('2024-07-01 00:00:00+00');
CREATE INDEX job_event_log_2024_06_job_id_idx
    ON partitions.baku_metadata__job_event_log__2024_06 USING btree (job_id);
CREATE INDEX job_event_log_2024_06_created_idx
    ON partitions.baku_metadata__job_event_log__2024_06 USING btree (created);
CREATE INDEX job_event_log_2024_06_job_state_idx
    ON partitions.baku_metadata__job_event_log__2024_06 USING btree (job_state);
CREATE INDEX job_event_log_2024_06_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2024_06 USING btree (pipeline_id);
CREATE INDEX job_event_log_2024_06_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2024_06 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2024_07
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2024-07-01 00:00:00+00') TO ('2024-08-01 00:00:00+00');
CREATE INDEX job_event_log_2024_07_job_id_idx
    ON partitions.baku_metadata__job_event_log__2024_07 USING btree (job_id);
CREATE INDEX job_event_log_2024_07_created_idx
    ON partitions.baku_metadata__job_event_log__2024_07 USING btree (created);
CREATE INDEX job_event_log_2024_07_job_state_idx
    ON partitions.baku_metadata__job_event_log__2024_07 USING btree (job_state);
CREATE INDEX job_event_log_2024_07_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2024_07 USING btree (pipeline_id);
CREATE INDEX job_event_log_2024_07_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2024_07 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2024_08
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2024-08-01 00:00:00+00') TO ('2024-09-01 00:00:00+00');
CREATE INDEX job_event_log_2024_08_job_id_idx
    ON partitions.baku_metadata__job_event_log__2024_08 USING btree (job_id);
CREATE INDEX job_event_log_2024_08_created_idx
    ON partitions.baku_metadata__job_event_log__2024_08 USING btree (created);
CREATE INDEX job_event_log_2024_08_job_state_idx
    ON partitions.baku_metadata__job_event_log__2024_08 USING btree (job_state);
CREATE INDEX job_event_log_2024_08_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2024_08 USING btree (pipeline_id);
CREATE INDEX job_event_log_2024_08_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2024_08 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2024_09
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2024-09-01 00:00:00+00') TO ('2024-10-01 00:00:00+00');
CREATE INDEX job_event_log_2024_09_job_id_idx
    ON partitions.baku_metadata__job_event_log__2024_09 USING btree (job_id);
CREATE INDEX job_event_log_2024_09_created_idx
    ON partitions.baku_metadata__job_event_log__2024_09 USING btree (created);
CREATE INDEX job_event_log_2024_09_job_state_idx
    ON partitions.baku_metadata__job_event_log__2024_09 USING btree (job_state);
CREATE INDEX job_event_log_2024_09_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2024_09 USING btree (pipeline_id);
CREATE INDEX job_event_log_2024_09_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2024_09 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2024_10
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2024-10-01 00:00:00+00') TO ('2024-11-01 00:00:00+00');
CREATE INDEX job_event_log_2024_10_job_id_idx
    ON partitions.baku_metadata__job_event_log__2024_10 USING btree (job_id);
CREATE INDEX job_event_log_2024_10_created_idx
    ON partitions.baku_metadata__job_event_log__2024_10 USING btree (created);
CREATE INDEX job_event_log_2024_10_job_state_idx
    ON partitions.baku_metadata__job_event_log__2024_10 USING btree (job_state);
CREATE INDEX job_event_log_2024_10_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2024_10 USING btree (pipeline_id);
CREATE INDEX job_event_log_2024_10_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2024_10 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2024_11
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2024-11-01 00:00:00+00') TO ('2024-12-01 00:00:00+00');
CREATE INDEX job_event_log_2024_11_job_id_idx
    ON partitions.baku_metadata__job_event_log__2024_11 USING btree (job_id);
CREATE INDEX job_event_log_2024_11_created_idx
    ON partitions.baku_metadata__job_event_log__2024_11 USING btree (created);
CREATE INDEX job_event_log_2024_11_job_state_idx
    ON partitions.baku_metadata__job_event_log__2024_11 USING btree (job_state);
CREATE INDEX job_event_log_2024_11_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2024_11 USING btree (pipeline_id);
CREATE INDEX job_event_log_2024_11_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2024_11 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2024_12
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2024-12-01 00:00:00+00') TO ('2025-01-01 00:00:00+00');
CREATE INDEX job_event_log_2024_12_job_id_idx
    ON partitions.baku_metadata__job_event_log__2024_12 USING btree (job_id);
CREATE INDEX job_event_log_2024_12_created_idx
    ON partitions.baku_metadata__job_event_log__2024_12 USING btree (created);
CREATE INDEX job_event_log_2024_12_job_state_idx
    ON partitions.baku_metadata__job_event_log__2024_12 USING btree (job_state);
CREATE INDEX job_event_log_2024_12_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2024_12 USING btree (pipeline_id);
CREATE INDEX job_event_log_2024_12_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2024_12 USING btree (job_name asc, created desc);

-- noqa: enable=all
