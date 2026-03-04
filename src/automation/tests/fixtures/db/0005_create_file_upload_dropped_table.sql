CREATE TABLE file_upload_dropped (
    id         UUID        NOT NULL,
    column_a   TEXT        NOT NULL,
    column_b    TIMESTAMPTZ NOT NULL,
    column_c    TIMESTAMPTZ NOT NULL,

    CONSTRAINT file_upload_pkey PRIMARY KEY (id)
);
