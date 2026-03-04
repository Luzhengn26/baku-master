-- noqa: disable=all

-- DROP TABLE IF EXISTS baku_metadata.pipeline_locks;
CREATE TABLE IF NOT EXISTS baku_metadata.pipeline_locks (
  lock_key              TEXT        NOT NULL,
  pipeline_name         TEXT        NOT NULL,
  write_namespace       TEXT        NOT NULL,
  pipeline_id           UUID        NOT NULL,
  created               TIMESTAMPTZ NOT NULL,
  updated               TIMESTAMPTZ NOT NULL,
  expires_at            TIMESTAMPTZ NOT NULL,
  CHECK ( expires_at > created ),
  PRIMARY KEY (lock_key, pipeline_name, write_namespace)
);

-- noqa: enable=all
