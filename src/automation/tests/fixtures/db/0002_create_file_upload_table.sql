CREATE TABLE file_upload (
    id         UUID        NOT NULL,
    created    TIMESTAMPTZ NOT NULL,
    updated    TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    name       TEXT        NOT NULL,
    created_by TEXT        NOT NULL,

    CONSTRAINT file_upload_pkey PRIMARY KEY (id)
);
