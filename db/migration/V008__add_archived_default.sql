-- noqa: disable=all

ALTER TABLE baku_metadata.pipeline_execution_queue_archive
ALTER COLUMN archived
SET DEFAULT CURRENT_TIMESTAMP;

-- noqa: enable=all
