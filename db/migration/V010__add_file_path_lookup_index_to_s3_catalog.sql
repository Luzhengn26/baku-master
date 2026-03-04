-- noqa: disable=all

DROP INDEX CONCURRENTLY IF EXISTS baku_catalog.s3_catalog_name_lookup_idx;

CREATE INDEX CONCURRENTLY IF NOT EXISTS s3_catalog_file_path_lookup_idx
    ON baku_catalog.s3_catalog
    USING GIN (pipeline_name, job_name, file_path gin_trgm_ops);

-- noqa: enable=all
