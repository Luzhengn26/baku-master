CREATE TABLE table_with_same_schema
(
    column_a        INTEGER NOT NULL,
    column_b        VARCHAR(8) NOT NULL,
    CONSTRAINT single_pk_test
    PRIMARY KEY (column_a)
);
