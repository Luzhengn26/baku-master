CREATE TABLE test_table_dropped_column
(
    column_a        INTEGER NOT NULL,
    column_b        VARCHAR(8) NOT NULL,
    column_d        BOOLEAN NOT NULL,
    CONSTRAINT single_pk_test
    PRIMARY KEY (column_a)
);
