CREATE TABLE test_table
(
    column_a        INTEGER NOT NULL,
    column_b        VARCHAR(8) NOT NULL,
    column_c        BOOLEAN NOT NULL,
    CONSTRAINT single_pk_test
    PRIMARY KEY (column_a)
);
