-- noqa: disable=all

CREATE TABLE IF NOT EXISTS test_table (
    id BIGSERIAL NOT NULL PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS test_table_merge_pattern_landing (
    id                   BIGSERIAL NOT NULL PRIMARY KEY,
    small_varchar_column VARCHAR(2)
);

CREATE TABLE IF NOT EXISTS test_table_merge_pattern_current (
    id                   BIGSERIAL NOT NULL PRIMARY KEY,
    small_varchar_column VARCHAR(2)
);

CREATE TABLE IF NOT EXISTS test_table_merge_pattern_history (
    id                   BIGSERIAL NOT NULL PRIMARY KEY,
    small_varchar_column VARCHAR(2)
);

-- noqa: enable=all
