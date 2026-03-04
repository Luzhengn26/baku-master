CREATE TABLE IF NOT EXISTS {{ table_schema|default('ods', true) }}.{{ table_name }} (
    id              VARCHAR(4000),
    name            VARCHAR(4000),
    batch_id        VARCHAR(36) NOT NULL,
    etl_source_file VARCHAR(256),
    etl_updated     TIMESTAMP WITH TIME ZONE DEFAULT SYSDATE NOT NULL
)
DISTSTYLE AUTO
ENCODE AUTO;

ALTER TABLE {{ table_schema|default('ods', true) }}.{{ table_name }} OWNER TO {{ default_owner }};
