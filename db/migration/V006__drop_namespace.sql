-- noqa: disable=all

-- baku_metadata.pipeline_control
ALTER TABLE baku_metadata.pipeline_control DROP COLUMN namespace;
ALTER TABLE baku_metadata.pipeline_control ADD CONSTRAINT pipeline_control_pkey PRIMARY KEY (pipeline_name);

-- baku_metadata.pipeline_control_history
ALTER TABLE baku_metadata.pipeline_control_history DROP COLUMN namespace;
ALTER TABLE baku_metadata.pipeline_control_history ADD CONSTRAINT pipeline_control_history_pkey PRIMARY KEY (history_created, pipeline_name);

-- baku_metadata.pipeline_locks
ALTER TABLE baku_metadata.pipeline_locks DROP COLUMN write_namespace;
ALTER TABLE baku_metadata.pipeline_locks ADD CONSTRAINT pipeline_locks_pkey PRIMARY KEY (lock_key, pipeline_name);

-- noqa: enable=all
