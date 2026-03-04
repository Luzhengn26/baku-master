CREATE TABLE device_with_super (
    id                      bigserial NOT NULL,
    dropped_column          character varying(64),
    n26_device_id           uuid NOT NULL UNIQUE,
    n26_user_id             uuid NOT NULL UNIQUE,
    public_key              text,
    private_key_passphrase  text DEFAULT 'ThisIsAPrivateKey',
    super_column            json,
    CONSTRAINT device_with_super_pkey PRIMARY KEY (id)
);
