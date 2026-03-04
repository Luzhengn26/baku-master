-- noqa: disable=all

CREATE TABLE IF NOT EXISTS etl_admin.gdpr_export_logs (
    id       BIGSERIAL PRIMARY KEY,
    user_id  VARCHAR(36) NOT NULL,
    created  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    started  TIMESTAMP NOT NULL,
    finished TIMESTAMP NOT NULL,
    metadata jsonb
);

-- noqa: enable=all
