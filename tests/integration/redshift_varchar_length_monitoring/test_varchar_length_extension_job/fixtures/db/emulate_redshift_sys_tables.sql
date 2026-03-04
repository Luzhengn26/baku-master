CREATE TABLE IF NOT EXISTS stl_load_errors (
    session         BIGINT,
    colname         VARCHAR(256),
    raw_field_value VARCHAR(1024),
    type            VARCHAR(128),
    starttime       TIMESTAMPTZ,
    col_length      INTEGER,
    tbl             INTEGER,
    err_code        INTEGER
);

CREATE TABLE IF NOT EXISTS svv_table_info (
    "table"       VARCHAR(256),
    schema        VARCHAR(256),
    created       TIMESTAMPTZ,
    table_id      INTEGER
);
