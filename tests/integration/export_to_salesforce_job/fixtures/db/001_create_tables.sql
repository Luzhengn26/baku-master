CREATE SCHEMA IF NOT EXISTS salesforce_exports;

CREATE TABLE IF NOT EXISTS salesforce_exports.sf_account_export_blacklist(
    invalid_email VARCHAR(256),
    notes VARCHAR(32),
    expires_at TIMESTAMPTZ,
    created TIMESTAMPTZ
);
