DROP TABLE IF EXISTS copy_table_append;
CREATE TABLE copy_table_append (
    id INTEGER,
    field_1 TEXT,
    field_2 TEXT,
    updated TIMESTAMP,
    etl_batch_id TEXT
);

DROP TABLE IF EXISTS copy_table_merge;
CREATE TABLE copy_table_merge (
    id INTEGER PRIMARY KEY,
    field_1 TEXT,
    field_2 TEXT,
    updated TIMESTAMP,
    etl_batch_id TEXT
);
