CREATE TABLE IF NOT EXISTS {{ table_schema|default('ods', true) }}.{{ table_name }} (
    snapshot_time          TIMESTAMP,
    id                     TEXT,
    name                   TEXT,
    batch_id               VARCHAR(256) NOT NULL,
    etl_updated            TIMESTAMP WITH TIME ZONE DEFAULT SYSDATE NOT NULL
)
{% if distkey is defined -%}
DISTKEY ({{ distkey }})
{% elif diststyle is defined -%}
DISTSTYLE {{ diststyle.upper() }}
{% else -%}
DISTSTYLE AUTO
{% endif -%}
{% if sortkeys is defined and sortkeys not in ['none', 'auto'] -%}
SORTKEY ({{ sortkeys|join(', ') }})
{% else -%}
SORTKEY AUTO
{% endif -%}
ENCODE AUTO;

ALTER TABLE {{ table_schema|default('ods', true) }}.{{ table_name }} OWNER TO {{ default_owner }};
