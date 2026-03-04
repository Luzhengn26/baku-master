-- noqa: disable=all

------------------------------------------------------------------------------------------------------------------------
-- job_event_log
------------------------------------------------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2026_01
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2026-01-01 00:00:00+00') TO ('2026-02-01 00:00:00+00');
CREATE INDEX job_event_log_2026_01_job_id_idx
    ON partitions.baku_metadata__job_event_log__2026_01 USING btree (job_id);
CREATE INDEX job_event_log_2026_01_created_idx
    ON partitions.baku_metadata__job_event_log__2026_01 USING btree (created);
CREATE INDEX job_event_log_2026_01_job_state_idx
    ON partitions.baku_metadata__job_event_log__2026_01 USING btree (job_state);
CREATE INDEX job_event_log_2026_01_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2026_01 USING btree (pipeline_id);
CREATE INDEX job_event_log_2026_01_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2026_01 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2026_02
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2026-02-01 00:00:00+00') TO ('2026-03-01 00:00:00+00');
CREATE INDEX job_event_log_2026_02_job_id_idx
    ON partitions.baku_metadata__job_event_log__2026_02 USING btree (job_id);
CREATE INDEX job_event_log_2026_02_created_idx
    ON partitions.baku_metadata__job_event_log__2026_02 USING btree (created);
CREATE INDEX job_event_log_2026_02_job_state_idx
    ON partitions.baku_metadata__job_event_log__2026_02 USING btree (job_state);
CREATE INDEX job_event_log_2026_02_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2026_02 USING btree (pipeline_id);
CREATE INDEX job_event_log_2026_02_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2026_02 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2026_03
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2026-03-01 00:00:00+00') TO ('2026-04-01 00:00:00+00');
CREATE INDEX job_event_log_2026_03_job_id_idx
    ON partitions.baku_metadata__job_event_log__2026_03 USING btree (job_id);
CREATE INDEX job_event_log_2026_03_created_idx
    ON partitions.baku_metadata__job_event_log__2026_03 USING btree (created);
CREATE INDEX job_event_log_2026_03_job_state_idx
    ON partitions.baku_metadata__job_event_log__2026_03 USING btree (job_state);
CREATE INDEX job_event_log_2026_03_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2026_03 USING btree (pipeline_id);
CREATE INDEX job_event_log_2026_03_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2026_03 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2026_04
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2026-04-01 00:00:00+00') TO ('2026-05-01 00:00:00+00');
CREATE INDEX job_event_log_2026_04_job_id_idx
    ON partitions.baku_metadata__job_event_log__2026_04 USING btree (job_id);
CREATE INDEX job_event_log_2026_04_created_idx
    ON partitions.baku_metadata__job_event_log__2026_04 USING btree (created);
CREATE INDEX job_event_log_2026_04_job_state_idx
    ON partitions.baku_metadata__job_event_log__2026_04 USING btree (job_state);
CREATE INDEX job_event_log_2026_04_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2026_04 USING btree (pipeline_id);
CREATE INDEX job_event_log_2026_04_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2026_04 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2026_05
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2026-05-01 00:00:00+00') TO ('2026-06-01 00:00:00+00');
CREATE INDEX job_event_log_2026_05_job_id_idx
    ON partitions.baku_metadata__job_event_log__2026_05 USING btree (job_id);
CREATE INDEX job_event_log_2026_05_created_idx
    ON partitions.baku_metadata__job_event_log__2026_05 USING btree (created);
CREATE INDEX job_event_log_2026_05_job_state_idx
    ON partitions.baku_metadata__job_event_log__2026_05 USING btree (job_state);
CREATE INDEX job_event_log_2026_05_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2026_05 USING btree (pipeline_id);
CREATE INDEX job_event_log_2026_05_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2026_05 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2026_06
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2026-06-01 00:00:00+00') TO ('2026-07-01 00:00:00+00');
CREATE INDEX job_event_log_2026_06_job_id_idx
    ON partitions.baku_metadata__job_event_log__2026_06 USING btree (job_id);
CREATE INDEX job_event_log_2026_06_created_idx
    ON partitions.baku_metadata__job_event_log__2026_06 USING btree (created);
CREATE INDEX job_event_log_2026_06_job_state_idx
    ON partitions.baku_metadata__job_event_log__2026_06 USING btree (job_state);
CREATE INDEX job_event_log_2026_06_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2026_06 USING btree (pipeline_id);
CREATE INDEX job_event_log_2026_06_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2026_06 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2026_07
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2026-07-01 00:00:00+00') TO ('2026-08-01 00:00:00+00');
CREATE INDEX job_event_log_2026_07_job_id_idx
    ON partitions.baku_metadata__job_event_log__2026_07 USING btree (job_id);
CREATE INDEX job_event_log_2026_07_created_idx
    ON partitions.baku_metadata__job_event_log__2026_07 USING btree (created);
CREATE INDEX job_event_log_2026_07_job_state_idx
    ON partitions.baku_metadata__job_event_log__2026_07 USING btree (job_state);
CREATE INDEX job_event_log_2026_07_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2026_07 USING btree (pipeline_id);
CREATE INDEX job_event_log_2026_07_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2026_07 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2026_08
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2026-08-01 00:00:00+00') TO ('2026-09-01 00:00:00+00');
CREATE INDEX job_event_log_2026_08_job_id_idx
    ON partitions.baku_metadata__job_event_log__2026_08 USING btree (job_id);
CREATE INDEX job_event_log_2026_08_created_idx
    ON partitions.baku_metadata__job_event_log__2026_08 USING btree (created);
CREATE INDEX job_event_log_2026_08_job_state_idx
    ON partitions.baku_metadata__job_event_log__2026_08 USING btree (job_state);
CREATE INDEX job_event_log_2026_08_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2026_08 USING btree (pipeline_id);
CREATE INDEX job_event_log_2026_08_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2026_08 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2026_09
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2026-09-01 00:00:00+00') TO ('2026-10-01 00:00:00+00');
CREATE INDEX job_event_log_2026_09_job_id_idx
    ON partitions.baku_metadata__job_event_log__2026_09 USING btree (job_id);
CREATE INDEX job_event_log_2026_09_created_idx
    ON partitions.baku_metadata__job_event_log__2026_09 USING btree (created);
CREATE INDEX job_event_log_2026_09_job_state_idx
    ON partitions.baku_metadata__job_event_log__2026_09 USING btree (job_state);
CREATE INDEX job_event_log_2026_09_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2026_09 USING btree (pipeline_id);
CREATE INDEX job_event_log_2026_09_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2026_09 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2026_10
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2026-10-01 00:00:00+00') TO ('2026-11-01 00:00:00+00');
CREATE INDEX job_event_log_2026_10_job_id_idx
    ON partitions.baku_metadata__job_event_log__2026_10 USING btree (job_id);
CREATE INDEX job_event_log_2026_10_created_idx
    ON partitions.baku_metadata__job_event_log__2026_10 USING btree (created);
CREATE INDEX job_event_log_2026_10_job_state_idx
    ON partitions.baku_metadata__job_event_log__2026_10 USING btree (job_state);
CREATE INDEX job_event_log_2026_10_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2026_10 USING btree (pipeline_id);
CREATE INDEX job_event_log_2026_10_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2026_10 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2026_11
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2026-11-01 00:00:00+00') TO ('2026-12-01 00:00:00+00');
CREATE INDEX job_event_log_2026_11_job_id_idx
    ON partitions.baku_metadata__job_event_log__2026_11 USING btree (job_id);
CREATE INDEX job_event_log_2026_11_created_idx
    ON partitions.baku_metadata__job_event_log__2026_11 USING btree (created);
CREATE INDEX job_event_log_2026_11_job_state_idx
    ON partitions.baku_metadata__job_event_log__2026_11 USING btree (job_state);
CREATE INDEX job_event_log_2026_11_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2026_11 USING btree (pipeline_id);
CREATE INDEX job_event_log_2026_11_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2026_11 USING btree (job_name asc, created desc);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__job_event_log__2026_12
    PARTITION OF baku_metadata.job_event_log FOR VALUES FROM ('2026-12-01 00:00:00+00') TO ('2027-01-01 00:00:00+00');
CREATE INDEX job_event_log_2026_12_job_id_idx
    ON partitions.baku_metadata__job_event_log__2026_12 USING btree (job_id);
CREATE INDEX job_event_log_2026_12_created_idx
    ON partitions.baku_metadata__job_event_log__2026_12 USING btree (created);
CREATE INDEX job_event_log_2026_12_job_state_idx
    ON partitions.baku_metadata__job_event_log__2026_12 USING btree (job_state);
CREATE INDEX job_event_log_2026_12_pipeline_id_idx
    ON partitions.baku_metadata__job_event_log__2026_12 USING btree (pipeline_id);
CREATE INDEX job_event_log_2026_12_job_name_created_idx
    ON partitions.baku_metadata__job_event_log__2026_12 USING btree (job_name asc, created desc);

------------------------------------------------------------------------------------------------------------------------
-- pipeline_event_log
------------------------------------------------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2026_01
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2026-01-01 00:00:00+00') TO ('2026-02-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2026_01_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_01 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2026_01_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_01 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2026_01_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_01 USING btree (created);
CREATE INDEX pipeline_event_log_2026_01_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_01 USING btree (pipeline_state);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2026_02
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2026-02-01 00:00:00+00') TO ('2026-03-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2026_02_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_02 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2026_02_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_02 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2026_02_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_02 USING btree (created);
CREATE INDEX pipeline_event_log_2026_02_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_02 USING btree (pipeline_state);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2026_03
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2026-03-01 00:00:00+00') TO ('2026-04-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2026_03_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_03 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2026_03_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_03 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2026_03_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_03 USING btree (created);
CREATE INDEX pipeline_event_log_2026_03_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_03 USING btree (pipeline_state);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2026_04
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2026-04-01 00:00:00+00') TO ('2026-05-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2026_04_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_04 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2026_04_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_04 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2026_04_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_04 USING btree (created);
CREATE INDEX pipeline_event_log_2026_04_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_04 USING btree (pipeline_state);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2026_05
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2026-05-01 00:00:00+00') TO ('2026-06-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2026_05_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_05 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2026_05_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_05 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2026_05_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_05 USING btree (created);
CREATE INDEX pipeline_event_log_2026_05_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_05 USING btree (pipeline_state);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2026_06
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2026-06-01 00:00:00+00') TO ('2026-07-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2026_06_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_06 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2026_06_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_06 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2026_06_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_06 USING btree (created);
CREATE INDEX pipeline_event_log_2026_06_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_06 USING btree (pipeline_state);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2026_07
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2026-07-01 00:00:00+00') TO ('2026-08-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2026_07_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_07 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2026_07_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_07 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2026_07_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_07 USING btree (created);
CREATE INDEX pipeline_event_log_2026_07_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_07 USING btree (pipeline_state);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2026_08
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2026-08-01 00:00:00+00') TO ('2026-09-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2026_08_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_08 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2026_08_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_08 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2026_08_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_08 USING btree (created);
CREATE INDEX pipeline_event_log_2026_08_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_08 USING btree (pipeline_state);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2026_09
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2026-09-01 00:00:00+00') TO ('2026-10-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2026_09_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_09 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2026_09_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_09 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2026_09_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_09 USING btree (created);
CREATE INDEX pipeline_event_log_2026_09_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_09 USING btree (pipeline_state);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2026_10
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2026-10-01 00:00:00+00') TO ('2026-11-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2026_10_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_10 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2026_10_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_10 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2026_10_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_10 USING btree (created);
CREATE INDEX pipeline_event_log_2026_10_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_10 USING btree (pipeline_state);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2026_11
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2026-11-01 00:00:00+00') TO ('2026-12-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2026_11_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_11 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2026_11_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_11 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2026_11_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_11 USING btree (created);
CREATE INDEX pipeline_event_log_2026_11_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_11 USING btree (pipeline_state);

CREATE TABLE IF NOT EXISTS partitions.baku_metadata__pipeline_event_log__2026_12
    PARTITION OF baku_metadata.pipeline_event_log FOR VALUES FROM ('2026-12-01 00:00:00+00') TO ('2027-01-01 00:00:00+00');
CREATE INDEX pipeline_event_log_2026_12_pipeline_id_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_12 USING btree (pipeline_id);
CREATE INDEX pipeline_event_log_2026_12_pipeline_name_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_12 USING btree (pipeline_name);
CREATE INDEX pipeline_event_log_2026_12_created_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_12 USING btree (created);
CREATE INDEX pipeline_event_log_2026_12_pipeline_state_idx
    ON partitions.baku_metadata__pipeline_event_log__2026_12 USING btree (pipeline_state);

-- noqa: enable=all
