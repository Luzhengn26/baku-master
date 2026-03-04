CREATE TABLE multiple_primary_key
(
    column_a        INTEGER NOT NULL,
    column_b        VARCHAR(8) NOT NULL,
    column_c        BOOLEAN NOT NULL,
    CONSTRAINT single_pk_test
    PRIMARY KEY (column_a, column_b)
);
