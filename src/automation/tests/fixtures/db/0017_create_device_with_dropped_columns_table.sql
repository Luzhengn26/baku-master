CREATE TABLE device_with_dropped_columns (
    id                      bigserial NOT NULL PRIMARY KEY,
    dropped_column          character varying(64),
    n26_device_id           uuid NOT NULL UNIQUE,
    n26_user_id             uuid NOT NULL UNIQUE,
    public_key              text,
    private_key_passphrase  text DEFAULT 'ThisIsAPrivateKey'
);
