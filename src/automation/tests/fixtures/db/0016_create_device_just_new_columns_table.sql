CREATE TABLE device_just_new_columns (
    id                      bigserial NOT NULL PRIMARY KEY,
    n26_device_id           uuid NOT NULL UNIQUE,
    n26_user_id             uuid NOT NULL UNIQUE,
    public_key              text,
    private_key_passphrase  text DEFAULT 'ThisIsAPrivateKey'
);
