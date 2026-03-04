CREATE TABLE table_abc
(
    audit_event_id      BIGINT,
    audit_rev_timestamp TIMESTAMP WITH TIME ZONE,
    audit_tbl_schema    VARCHAR(50),
    audit_tbl_name      VARCHAR(50),
    audit_operation     VARCHAR(4),

    column_a            INTEGER NOT NULL,
    column_b            VARCHAR(8) NOT NULL,
    column_c            BOOLEAN NOT NULL DEFAULT False,

    batch_id            VARCHAR(36) NOT NULL,
    etl_updated         TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);
