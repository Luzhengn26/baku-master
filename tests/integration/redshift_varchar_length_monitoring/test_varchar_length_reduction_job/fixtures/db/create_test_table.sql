-- noqa: disable=all

CREATE TABLE test_schema.test_table (
    id BIGSERIAL NOT NULL PRIMARY KEY
);

CREATE TABLE test_table_merge_pattern_landing (
    id  BIGSERIAL NOT NULL PRIMARY KEY
);

CREATE TABLE test_table_merge_pattern_current (
    id  BIGSERIAL NOT NULL PRIMARY KEY
);

CREATE TABLE test_table_merge_pattern_history (
    id  BIGSERIAL NOT NULL PRIMARY KEY
);

-- noqa: enable=all
