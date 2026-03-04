-- noqa: disable=all
CREATE TYPE catalog_type AS ENUM (
    'API',
    'DynamoDB',
    'DataQuality',
    'File',
    'Kafka',
    'Kinesis',
    'S3',
    'Postgresql_Copy',
    'RDBMS',
    'Redshift_Copy',
    'Redshift_Varchar_lengths'
);

CREATE TYPE data_level AS ENUM ('level_1', 'level_2', 'level_3', 'level_4');

CREATE TYPE kafka_entity_type AS ENUM ('producer', 'consumer');

CREATE TYPE copy_status AS ENUM ('CONFIRMED', 'UNCONFIRMED');

CREATE TABLE baku_catalog.catalog_mapping (
    id                              BIGSERIAL NOT NULL,
    pipeline_name                   TEXT NOT NULL,
    pipeline_id                     UUID NOT NULL,    -- pipeline_id of the pipeline that generated this data
    job_name                        TEXT NOT NULL,
    job_id                          UUID NOT NULL,
    source_type                     catalog_type NOT NULL,
    source_id                       BIGINT NOT NULL,  -- references one of the *_catalog tables
    destination_type                catalog_type NOT NULL,
    destination_id                  BIGINT NOT NULL,
    created                         TIMESTAMPTZ NOT NULL,
    updated                         TIMESTAMPTZ NOT NULL,
    primary key (id),                                -- surrogate primary key
    constraint unique_data_mapping unique (pipeline_name, job_name, source_type, source_id, destination_type, destination_id)
);

CREATE INDEX IF NOT EXISTS catalog_mapping_name_lookup_source_id_idx
    ON baku_catalog.catalog_mapping USING btree(pipeline_name, job_name, source_id);

CREATE INDEX IF NOT EXISTS catalog_mapping_name_lookup_destination_id_id_idx
    ON baku_catalog.catalog_mapping USING btree(destination_type, destination_id);

CREATE INDEX IF NOT EXISTS catalog_mapping_name_lookup_idx
    ON baku_catalog.catalog_mapping USING btree(pipeline_name, job_name);


-- entities found by *-type==S3 and the id
CREATE TABLE baku_catalog.s3_catalog (
    id                  BIGSERIAL NOT NULL,
    pipeline_name       TEXT NOT NULL,
    pipeline_id         UUID NOT NULL,  -- pipeline_id of the pipeline that generated this data
    job_name            TEXT NOT NULL,
    job_id              UUID NOT NULL,
    bucket              TEXT NOT NULL,
    file_path           TEXT NOT NULL,
    data_level          data_level NOT NULL,
    batch_id            UUID NOT NULL,  -- to be written into files sometimes
    metadata            JSONB,          -- row count, sequence number
    source_type         catalog_type,   -- May be used to flag files without cataloged source and check consistency with catalog mapping.
    label               TEXT,
    is_active           BOOLEAN DEFAULT TRUE,
    created             TIMESTAMPTZ NOT NULL,
    updated             TIMESTAMPTZ NOT NULL,
    primary key (id)
);

-- there shouldn't be any duplicate entries allowed
CREATE UNIQUE INDEX unique_s3_idx
    ON baku_catalog.s3_catalog (bucket, file_path);

CREATE INDEX s3_catalog_id_is_active_idx
    ON baku_catalog.s3_catalog USING btree(id, is_active);

CREATE INDEX IF NOT EXISTS s3_catalog_name_lookup_idx
    ON baku_catalog.s3_catalog USING btree(pipeline_name, job_name);


-- entities found by *-type==File and the id
CREATE TABLE baku_catalog.file_catalog (
    id            BIGSERIAL NOT NULL,
    pipeline_name TEXT NOT NULL,
    pipeline_id   UUID NOT NULL,
    job_name      TEXT NOT NULL,
    job_id        UUID NOT NULL,
    bucket        TEXT NOT NULL,
    file_uri      TEXT NOT NULL,
    file_hash     TEXT NOT NULL,
    source_type   catalog_type NOT NULL,
    metadata      JSONB,
    batch_id      TEXT NOT NULL,
    label         TEXT,
    file_mtime    INTEGER DEFAULT 0,
    created       TIMESTAMPTZ NOT NULL,
    updated       TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (id)
);

-- there shouldn't be any duplicate entries allowed as per file name, hash and modified ts
CREATE UNIQUE INDEX unique_file_dl_uri_idx
ON baku_catalog.file_catalog (file_uri, file_hash, file_mtime);

-- entities found by *-type==kinesis and the id
CREATE TABLE baku_catalog.kinesis_catalog (
    id                  BIGSERIAL NOT NULL,
    pipeline_name       TEXT NOT NULL,
    pipeline_id         UUID NOT NULL,  -- pipeline_id of the pipeline that generated this data
    job_name            TEXT NOT NULL,
    job_id              UUID NOT NULL,
    stream_name         TEXT NOT NULL,
    shard_id            TEXT NOT NULL,
    min_sequence_num    TEXT NOT NULL,
    max_sequence_num    TEXT NOT NULL,
    num_records         INTEGER,
    created             TIMESTAMPTZ NOT NULL,
    updated             TIMESTAMPTZ NOT NULL,
    primary key (id)
);

CREATE INDEX IF NOT EXISTS kinesis_catalog_name_lookup_idx
    ON baku_catalog.kinesis_catalog USING btree(pipeline_name, job_name);

-- unique index would have to be on too many fields?
-- not sure how to constrain this a bit

CREATE TABLE baku_catalog.kafka_catalog (
    id               BIGSERIAL NOT NULL,
    pipeline_name    TEXT NOT NULL,
    pipeline_id      UUID NOT NULL,
    job_name         TEXT NOT NULL,
    job_id           UUID NOT NULL,
    entity_type      kafka_entity_type NOT NULL,  -- producer/consumer
    entity_id        TEXT NOT NULL,               -- consumer group id/producer client id
    topic            TEXT NOT NULL,               -- verbose
    partition_offset JSONB,                       -- stores list of dicts pushed/fetched in last run
    num_records      BIGINT DEFAULT 0,            -- stores num of messages produced/consumed
    created          TIMESTAMPTZ NOT NULL,
    updated          TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (id)
);

/*
About partition_offset::JSONB

Idea is to store TopicPartition-like object (from confluent_kafka python module) in
the catalog table and then use it for assignment on topic in the next pipeline run
Example:
[
    {"topic": "topic_name", "partition": 0, "offset": 34},
    {"topic": "topic_name", "partition": 1, "offset": 10},
    {"topic": "topic_name", "partition": 2, "offset": 42},
]
*/

CREATE INDEX IF NOT EXISTS kafka_catalog_name_lookup_idx
    ON baku_catalog.kafka_catalog USING BTREE(pipeline_name, job_name, topic, entity_id);


CREATE TABLE baku_catalog.redshift_copy_catalog (
    id                  BIGSERIAL NOT NULL,
    pipeline_name       TEXT NOT NULL,
    pipeline_id         UUID NOT NULL,
    job_name            TEXT NOT NULL,
    job_id              UUID NOT NULL,
    destination_table   TEXT NOT NULL,
    manifest_url        TEXT NOT NULL,
    created             TIMESTAMPTZ NOT NULL,
    updated             TIMESTAMPTZ NOT NULL,
    num_records_copied  BIGINT DEFAULT 0,
    confirmed_at        TIMESTAMPTZ,
    copy_id             BIGINT,
    copy_status         copy_status NOT NULL DEFAULT 'UNCONFIRMED',
    primary key (id)
);

CREATE INDEX IF NOT EXISTS redshift_copy_catalog_name_lookup_idx
    ON baku_catalog.redshift_copy_catalog USING btree(pipeline_name, job_name);

-- MIGRATION
-- stop pipelines with a copy step and make sure they have completed
-- UPDATE baku_catalog.redshift_copy_catalog SET copy_status = 'CONFIRMED';
-- RESTART PIPELINES

CREATE INDEX IF NOT EXISTS redshift_copy_catalog_confirmed
    ON baku_catalog.redshift_copy_catalog (copy_status) WHERE copy_status = 'UNCONFIRMED';

CREATE TABLE baku_catalog.postgresql_copy_catalog (
    id                  BIGSERIAL NOT NULL,
    pipeline_name       TEXT NOT NULL,
    pipeline_id         UUID NOT NULL,
    job_name            TEXT NOT NULL,
    job_id              UUID NOT NULL,
    db_config_name      TEXT,           -- the baku config being used
    destination_db_name TEXT,           -- the DB name within the host
    destination_table   TEXT NOT NULL,  -- fully qualified target table name
    copy_status         copy_status NOT NULL DEFAULT 'UNCONFIRMED',
    num_records_copied  BIGINT DEFAULT 0,
    confirmed_at        TIMESTAMPTZ,
    created             TIMESTAMPTZ NOT NULL,
    updated             TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (id)
);

CREATE INDEX IF NOT EXISTS postgresql_copy_catalog_name_lookup_idx
    ON baku_catalog.postgresql_copy_catalog USING btree(pipeline_name, job_name);


CREATE TABLE baku_catalog.rdbms_catalog (
    id                            BIGSERIAL NOT NULL,
    pipeline_name                 TEXT NOT NULL,
    pipeline_id                   UUID NOT NULL,
    job_name                      TEXT NOT NULL,
    job_id                        UUID NOT NULL,
    schema_name                   TEXT,
    table_name                    TEXT NOT NULL,
    fetch_start                   TEXT NOT NULL,
    fetch_end                     TEXT NOT NULL,
    fetch_type                    TEXT NOT NULL,  -- want to be able to distinguish between timestamp, integer
    num_records                   INTEGER,
    metadata                      JSONB,          -- considering to add DB type, DBname and so on here
    created                       TIMESTAMPTZ NOT NULL,
    updated                       TIMESTAMPTZ NOT NULL,
    source_latency                TEXT,
    fetch_end_audit_log_migration TEXT,
    primary key (id)
);

CREATE INDEX IF NOT EXISTS rdbms_catalog_name_lookup_idx
    ON baku_catalog.rdbms_catalog USING btree(pipeline_name, job_name);

CREATE TABLE baku_catalog.api_catalog (
    id                      BIGSERIAL NOT NULL,
    pipeline_name           TEXT NOT NULL,
    pipeline_id             UUID NOT NULL,
    job_name                TEXT NOT NULL,
    job_id                  UUID NOT NULL,
    url                     TEXT NOT NULL,
    query                   JSONB,
    request_body            JSONB,
    response_body           JSONB,
    request_headers         JSONB,
    response_headers        JSONB,
    metadata                JSONB,  -- any additional important information to the request.
    created                 TIMESTAMPTZ NOT NULL,
    updated                 TIMESTAMPTZ NOT NULL,
    primary key (id)
);

CREATE INDEX IF NOT EXISTS api_catalog_name_lookup_idx
    ON baku_catalog.api_catalog USING btree(pipeline_name, job_name);

-- a table to manage state of the fetch end search
CREATE TABLE IF NOT EXISTS baku_catalog.rdbms_state (
    pipeline_name TEXT NOT NULL,
    job_name      TEXT NOT NULL,
    fetch_end     TEXT NOT NULL,
    created       TIMESTAMPTZ NOT NULL,
    updated       TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (pipeline_name, job_name)
);

CREATE TABLE baku_catalog.run_sql_job_hash (
    pipeline_name TEXT NOT NULL,
    pipeline_id   UUID NOT NULL,
    job_name      TEXT NOT NULL,
    job_id        UUID NOT NULL,
    db_name       TEXT NOT NULL,
    query_hash    TEXT NOT NULL,
    created       TIMESTAMPTZ NOT NULL,
    updated       TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (pipeline_name, job_name)
);

CREATE TABLE baku_catalog.redshift_varchar_lengths_catalog (
    id                                BIGSERIAL NOT NULL,
    pipeline_name                     TEXT NOT NULL,
    pipeline_id                       UUID NOT NULL,
    job_name                          TEXT NOT NULL,
    job_id                            UUID NOT NULL,
    table_schema                      TEXT NOT NULL,
    table_name                        TEXT NOT NULL,
    column_name                       TEXT NOT NULL,
    original_character_maximum_length BIGINT NOT NULL,
    applied_character_maximum_length  BIGINT NOT NULL,
    actual_character_maximum_length   BIGINT,
    created                           TIMESTAMPTZ NOT NULL,
    updated                           TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (id)
);

CREATE INDEX IF NOT EXISTS redshift_varchar_lengths_catalog_schema_lookup_idx
    ON baku_catalog.redshift_varchar_lengths_catalog USING btree(table_schema);

CREATE TABLE baku_catalog.dynamodb_catalog (
    id                   BIGSERIAL NOT NULL,
    pipeline_name        TEXT NOT NULL,
    pipeline_id          UUID NOT NULL,
    job_name             TEXT NOT NULL,
    job_id               UUID NOT NULL,
    table_name           TEXT NOT NULL,
    latest_evaluated_key TEXT NOT NULL,
    metadata             JSONB,
    created              TIMESTAMPTZ NOT NULL,
    updated              TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (id)
);

CREATE INDEX IF NOT EXISTS dynamodb_catalog_name_lookup_idx
    ON baku_catalog.dynamodb_catalog (pipeline_name, job_name);

CREATE TABLE baku_catalog.data_quality_checks_log (
    id            BIGSERIAL NOT NULL,  -- unique id
    pipeline_name TEXT NOT NULL,       -- name of the baku pipeline
    pipeline_id   UUID NOT NULL,       -- unique id of the baku pipeline
    job_name      TEXT NOT NULL,       -- pipeline's job name
    job_id        UUID NOT NULL,       -- pipeline's job unique name
    table_schema  TEXT NOT NULL,       -- table schema in the DWH
    table_name    TEXT NOT NULL,       -- table name in the DWH
    dq_check_name TEXT NOT NULL,       -- name of a data quality check
    is_passed     BOOLEAN NOT NULL,    -- data quality check result
    metadata      JSONB,               -- data quality metadata
    created       TIMESTAMPTZ NOT NULL,
    updated       TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (id)
);

CREATE INDEX IF NOT EXISTS data_quality_checks_log_name_lookup_idx
    ON baku_catalog.data_quality_checks_log (pipeline_name, job_name, dq_check_name, is_passed);

-- noqa: enable=all
