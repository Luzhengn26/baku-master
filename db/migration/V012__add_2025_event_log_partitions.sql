-- noqa: disable=all

------------------------------------------------------------------------------------------------------------------------
-- job_event_log
------------------------------------------------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2025_01
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2025-01-01 00:00:00+00') TO ('2025-02-01 00:00:00+00');
CREATE INDEX job_event_log_2025_01_job_id_idx
    ON partitions.baku_metadata__job_event_log__2025_01 USING btree (job_id);
CREATE INDEX job_event_log_2025_01_created_idx
    ON partitions.baku_metadata__job_event_log__2025_01 USING btree (created);
CREATE INDEX job_event_log_2025_01_job_state_idx
    ON partitions.baku_metadata__job_event_log__2025_01 USING btree (job_state);
CREATE INDEX job_event_log_2025_01_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2025_01 USING btree (pipeline_id);
CREATE INDEX job_event_log_2025_01_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2025_01 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2025_02
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2025-02-01 00:00:00+00') TO ('2025-03-01 00:00:00+00');
CREATE INDEX job_event_log_2025_02_job_id_idx
    ON partitions.baku_metadata__job_event_log__2025_02 USING btree (job_id);
CREATE INDEX job_event_log_2025_02_created_idx
    ON partitions.baku_metadata__job_event_log__2025_02 USING btree (created);
CREATE INDEX job_event_log_2025_02_job_state_idx
    ON partitions.baku_metadata__job_event_log__2025_02 USING btree (job_state);
CREATE INDEX job_event_log_2025_02_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2025_02 USING btree (pipeline_id);
CREATE INDEX job_event_log_2025_02_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2025_02 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2025_03
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2025-03-01 00:00:00+00') TO ('2025-04-01 00:00:00+00');
CREATE INDEX job_event_log_2025_03_job_id_idx
    ON partitions.baku_metadata__job_event_log__2025_03 USING btree (job_id);
CREATE INDEX job_event_log_2025_03_created_idx
    ON partitions.baku_metadata__job_event_log__2025_03 USING btree (created);
CREATE INDEX job_event_log_2025_03_job_state_idx
    ON partitions.baku_metadata__job_event_log__2025_03 USING btree (job_state);
CREATE INDEX job_event_log_2025_03_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2025_03 USING btree (pipeline_id);
CREATE INDEX job_event_log_2025_03_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2025_03 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2025_04
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2025-04-01 00:00:00+00') TO ('2025-05-01 00:00:00+00');
CREATE INDEX job_event_log_2025_04_job_id_idx
    ON partitions.baku_metadata__job_event_log__2025_04 USING btree (job_id);
CREATE INDEX job_event_log_2025_04_created_idx
    ON partitions.baku_metadata__job_event_log__2025_04 USING btree (created);
CREATE INDEX job_event_log_2025_04_job_state_idx
    ON partitions.baku_metadata__job_event_log__2025_04 USING btree (job_state);
CREATE INDEX job_event_log_2025_04_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2025_04 USING btree (pipeline_id);
CREATE INDEX job_event_log_2025_04_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2025_04 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2025_05
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2025-05-01 00:00:00+00') TO ('2025-06-01 00:00:00+00');
CREATE INDEX job_event_log_2025_05_job_id_idx
    ON partitions.baku_metadata__job_event_log__2025_05 USING btree (job_id);
CREATE INDEX job_event_log_2025_05_created_idx
    ON partitions.baku_metadata__job_event_log__2025_05 USING btree (created);
CREATE INDEX job_event_log_2025_05_job_state_idx
    ON partitions.baku_metadata__job_event_log__2025_05 USING btree (job_state);
CREATE INDEX job_event_log_2025_05_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2025_05 USING btree (pipeline_id);
CREATE INDEX job_event_log_2025_05_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2025_05 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2025_06
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2025-06-01 00:00:00+00') TO ('2025-07-01 00:00:00+00');
CREATE INDEX job_event_log_2025_06_job_id_idx
    ON partitions.baku_metadata__job_event_log__2025_06 USING btree (job_id);
CREATE INDEX job_event_log_2025_06_created_idx
    ON partitions.baku_metadata__job_event_log__2025_06 USING btree (created);
CREATE INDEX job_event_log_2025_06_job_state_idx
    ON partitions.baku_metadata__job_event_log__2025_06 USING btree (job_state);
CREATE INDEX job_event_log_2025_06_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2025_06 USING btree (pipeline_id);
CREATE INDEX job_event_log_2025_06_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2025_06 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2025_07
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2025-07-01 00:00:00+00') TO ('2025-08-01 00:00:00+00');
CREATE INDEX job_event_log_2025_07_job_id_idx
    ON partitions.baku_metadata__job_event_log__2025_07 USING btree (job_id);
CREATE INDEX job_event_log_2025_07_created_idx
    ON partitions.baku_metadata__job_event_log__2025_07 USING btree (created);
CREATE INDEX job_event_log_2025_07_job_state_idx
    ON partitions.baku_metadata__job_event_log__2025_07 USING btree (job_state);
CREATE INDEX job_event_log_2025_07_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2025_07 USING btree (pipeline_id);
CREATE INDEX job_event_log_2025_07_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2025_07 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2025_08
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2025-08-01 00:00:00+00') TO ('2025-09-01 00:00:00+00');
CREATE INDEX job_event_log_2025_08_job_id_idx
    ON partitions.baku_metadata__job_event_log__2025_08 USING btree (job_id);
CREATE INDEX job_event_log_2025_08_created_idx
    ON partitions.baku_metadata__job_event_log__2025_08 USING btree (created);
CREATE INDEX job_event_log_2025_08_job_state_idx
    ON partitions.baku_metadata__job_event_log__2025_08 USING btree (job_state);
CREATE INDEX job_event_log_2025_08_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2025_08 USING btree (pipeline_id);
CREATE INDEX job_event_log_2025_08_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2025_08 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2025_09
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2025-09-01 00:00:00+00') TO ('2025-10-01 00:00:00+00');
CREATE INDEX job_event_log_2025_09_job_id_idx
    ON partitions.baku_metadata__job_event_log__2025_09 USING btree (job_id);
CREATE INDEX job_event_log_2025_09_created_idx
    ON partitions.baku_metadata__job_event_log__2025_09 USING btree (created);
CREATE INDEX job_event_log_2025_09_job_state_idx
    ON partitions.baku_metadata__job_event_log__2025_09 USING btree (job_state);
CREATE INDEX job_event_log_2025_09_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2025_09 USING btree (pipeline_id);
CREATE INDEX job_event_log_2025_09_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2025_09 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2025_10
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2025-10-01 00:00:00+00') TO ('2025-11-01 00:00:00+00');
CREATE INDEX job_event_log_2025_10_job_id_idx
    ON partitions.baku_metadata__job_event_log__2025_10 USING btree (job_id);
CREATE INDEX job_event_log_2025_10_created_idx
    ON partitions.baku_metadata__job_event_log__2025_10 USING btree (created);
CREATE INDEX job_event_log_2025_10_job_state_idx
    ON partitions.baku_metadata__job_event_log__2025_10 USING btree (job_state);
CREATE INDEX job_event_log_2025_10_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2025_10 USING btree (pipeline_id);
CREATE INDEX job_event_log_2025_10_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2025_10 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2025_11
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2025-11-01 00:00:00+00') TO ('2025-12-01 00:00:00+00');
CREATE INDEX job_event_log_2025_11_job_id_idx
    ON partitions.baku_metadata__job_event_log__2025_11 USING btree (job_id);
CREATE INDEX job_event_log_2025_11_created_idx
    ON partitions.baku_metadata__job_event_log__2025_11 USING btree (created);
CREATE INDEX job_event_log_2025_11_job_state_idx
    ON partitions.baku_metadata__job_event_log__2025_11 USING btree (job_state);
CREATE INDEX job_event_log_2025_11_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2025_11 USING btree (pipeline_id);
CREATE INDEX job_event_log_2025_11_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2025_11 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2025_12
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2025-12-01 00:00:00+00') TO ('2026-01-01 00:00:00+00');
CREATE INDEX job_event_log_2025_12_job_id_idx
    ON partitions.baku_metadata__job_event_log__2025_12 USING btree (job_id);
CREATE INDEX job_event_log_2025_12_created_idx
    ON partitions.baku_metadata__job_event_log__2025_12 USING btree (created);
CREATE INDEX job_event_log_2025_12_job_state_idx
    ON partitions.baku_metadata__job_event_log__2025_12 USING btree (job_state);
CREATE INDEX job_event_log_2025_12_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2025_12 USING btree (pipeline_id);
CREATE INDEX job_event_log_2025_12_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2025_12 USING btree (job_name asc, created desc);

------------------------------------------------------------------------------------------------------------------------
-- pipeline_event_log
------------------------------------------------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2025_01
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2025-01-01 00:00:00+00') TO ('2025-02-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2025_01_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_01 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2025_01_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_01 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2025_01_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_01 USING btree (created);
CREATE INDEX pipeline_event_log_2025_01_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_01 USING btree (pipeline_state);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2025_02
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2025-02-01 00:00:00+00') TO ('2025-03-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2025_02_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_02 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2025_02_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_02 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2025_02_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_02 USING btree (created);
CREATE INDEX pipeline_event_log_2025_02_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_02 USING btree (pipeline_state);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2025_03
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2025-03-01 00:00:00+00') TO ('2025-04-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2025_03_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_03 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2025_03_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_03 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2025_03_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_03 USING btree (created);
CREATE INDEX pipeline_event_log_2025_03_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_03 USING btree (pipeline_state);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2025_04
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2025-04-01 00:00:00+00') TO ('2025-05-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2025_04_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_04 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2025_04_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_04 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2025_04_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_04 USING btree (created);
CREATE INDEX pipeline_event_log_2025_04_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_04 USING btree (pipeline_state);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2025_05
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2025-05-01 00:00:00+00') TO ('2025-06-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2025_05_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_05 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2025_05_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_05 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2025_05_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_05 USING btree (created);
CREATE INDEX pipeline_event_log_2025_05_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_05 USING btree (pipeline_state);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2025_06
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2025-06-01 00:00:00+00') TO ('2025-07-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2025_06_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_06 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2025_06_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_06 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2025_06_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_06 USING btree (created);
CREATE INDEX pipeline_event_log_2025_06_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_06 USING btree (pipeline_state);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2025_07
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2025-07-01 00:00:00+00') TO ('2025-08-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2025_07_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_07 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2025_07_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_07 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2025_07_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_07 USING btree (created);
CREATE INDEX pipeline_event_log_2025_07_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_07 USING btree (pipeline_state);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2025_08
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2025-08-01 00:00:00+00') TO ('2025-09-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2025_08_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_08 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2025_08_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_08 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2025_08_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_08 USING btree (created);
CREATE INDEX pipeline_event_log_2025_08_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_08 USING btree (pipeline_state);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2025_09
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2025-09-01 00:00:00+00') TO ('2025-10-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2025_09_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_09 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2025_09_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_09 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2025_09_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_09 USING btree (created);
CREATE INDEX pipeline_event_log_2025_09_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_09 USING btree (pipeline_state);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2025_10
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2025-10-01 00:00:00+00') TO ('2025-11-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2025_10_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_10 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2025_10_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_10 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2025_10_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_10 USING btree (created);
CREATE INDEX pipeline_event_log_2025_10_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_10 USING btree (pipeline_state);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2025_11
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2025-11-01 00:00:00+00') TO ('2025-12-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2025_11_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_11 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2025_11_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_11 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2025_11_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_11 USING btree (created);
CREATE INDEX pipeline_event_log_2025_11_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_11 USING btree (pipeline_state);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2025_12
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2025-12-01 00:00:00+00') TO ('2026-01-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2025_12_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_12 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2025_12_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_12 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2025_12_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_12 USING btree (created);
CREATE INDEX pipeline_event_log_2025_12_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2025_12 USING btree (pipeline_state);

-- noqa: enable=all
