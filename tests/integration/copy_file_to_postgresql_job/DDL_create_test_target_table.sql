CREATE SCHEMA IF NOT EXISTS public;
CREATE TABLE IF NOT EXISTS public.test_copy_last_file_version_table (
    id                      BIGINT,
    external_id             BIGINT,
    broken_field            BIGINT,
    etl_source_file         VARCHAR,
    etl_batch_id            VARCHAR
);
