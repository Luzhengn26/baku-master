-- noqa: disable=all

DROP INDEX IF EXISTS baku_catalog.catalog_mapping_name_lookup_idx;

CREATE INDEX catalog_mapping_name_lookup_idx
    ON baku_catalog.catalog_mapping (pipeline_name, job_name)
    INCLUDE (updated, destination_id);

-- noqa: enable=all
