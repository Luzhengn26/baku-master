CREATE TYPE KEY_TYPE AS ENUM ('RSA', 'ECC');
CREATE TYPE pairing_status AS ENUM ('PAIRING', 'PAIRED', 'UNPAIRED', 'REPAIRING_PENDING');

CREATE TABLE device (
    id                      bigserial NOT NULL PRIMARY KEY,
    n26_device_id           uuid NOT NULL UNIQUE,
    n26_user_id             uuid NOT NULL UNIQUE,
    public_key              text,
    private_key_passphrase  text DEFAULT 'ThisIsAPrivateKey',
    status                  pairing_status NOT NULL,
    created                 timestamp with time zone NOT NULL,
    updated                 timestamp with time zone NOT NULL,
    key_type                key_type,
    initial_paired_on       timestamp with time zone,
    repaired_on             timestamp with time zone,
    verified                boolean,
    key                     character varying,
    value                   integer DEFAULT 5,
    is_deleted              boolean DEFAULT false,
    tags                    text[]
);
