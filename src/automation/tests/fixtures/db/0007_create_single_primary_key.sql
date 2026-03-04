CREATE TABLE single_primary_key
(
    column_a        INTEGER NOT NULL,
    column_b        VARCHAR(8) NOT NULL,
    CONSTRAINT single_pk_test
    PRIMARY KEY (column_a)
);
