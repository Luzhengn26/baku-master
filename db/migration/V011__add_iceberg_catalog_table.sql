-- noqa: disable=all
ALTER TYPE catalog_type ADD VALUE IF NOT EXISTS 'Iceberg_Copy';

CREATE TABLE IF NOT EXISTS baku_catalog.iceberg_copy_catalog (
    id                   BIGSERIAL NOT NULL,
    pipeline_name        TEXT NOT NULL,
    pipeline_id          UUID NOT NULL,
    job_name             TEXT NOT NULL,
    job_id               UUID NOT NULL,
    destination_database TEXT NOT NULL,
    destination_table    TEXT NOT NULL,
    created              TIMESTAMPTZ NOT NULL,
    updated              TIMESTAMPTZ NOT NULL,
    num_records_copied   BIGINT DEFAULT 0,
    primary key (id)
);

CREATE INDEX IF NOT EXISTS iceberg_copy_catalog_name_lookup_idx
    ON baku_catalog.iceberg_copy_catalog USING btree(pipeline_name, job_name);

-- noqa: enable=all
