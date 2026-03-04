-- Create admin schema and views for user permissions testing
CREATE SCHEMA IF NOT EXISTS admin;
CREATE SCHEMA IF NOT EXISTS public;

-- Create base tables for testing permissions
CREATE TABLE admin.test_table_1 (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100)
);

CREATE TABLE admin.test_table_2 (
    id SERIAL PRIMARY KEY,
    value INTEGER
);

CREATE TABLE public.public_table (
    id SERIAL PRIMARY KEY,
    data TEXT
);

-- Create schemas that should be excluded
CREATE SCHEMA IF NOT EXISTS dbt;
CREATE SCHEMA IF NOT EXISTS geneva;
CREATE SCHEMA IF NOT EXISTS dbt_test_empty;
CREATE SCHEMA IF NOT EXISTS salesforce_exports;
CREATE SCHEMA IF NOT EXISTS dev_test;
CREATE SCHEMA IF NOT EXISTS test_depr;

CREATE TABLE dbt.excluded_table (id SERIAL PRIMARY KEY);
CREATE TABLE geneva.excluded_table (id SERIAL PRIMARY KEY);

-- Create test users if they don't exist
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_user WHERE usename = 'test_user_with_permissions') THEN
        CREATE USER test_user_with_permissions WITH PASSWORD 'test_password';
    END IF;
    IF NOT EXISTS (SELECT FROM pg_user WHERE usename = 'test_user_no_permissions') THEN
        CREATE USER test_user_no_permissions WITH PASSWORD 'test_password';
    END IF;
    IF NOT EXISTS (SELECT FROM pg_user WHERE usename = 'test_user_mixed_permissions') THEN
        CREATE USER test_user_mixed_permissions WITH PASSWORD 'test_password';
    END IF;
END
$$;

-- Grant permissions to test users
GRANT SELECT ON admin.test_table_1 TO test_user_with_permissions;
GRANT SELECT ON admin.test_table_2 TO test_user_with_permissions;
GRANT SELECT, INSERT ON public.public_table TO test_user_with_permissions;

-- Mixed permissions user (some in excluded schemas)
GRANT SELECT ON admin.test_table_1 TO test_user_mixed_permissions;
GRANT SELECT ON dbt.excluded_table TO test_user_mixed_permissions;

-- Create the admin.v_get_obj_priv_by_user view to mimic Redshift's structure
CREATE OR REPLACE VIEW admin.v_get_obj_priv_by_user AS
SELECT
    u.usename,
    n.nspname AS schemaname,
    c.relname AS objectname,
    c.relkind AS objecttype,
    CASE WHEN HAS_TABLE_PRIVILEGE(u.usename, c.oid, 'SELECT') THEN 'true' ELSE 'false' END AS sel,
    CASE WHEN HAS_TABLE_PRIVILEGE(u.usename, c.oid, 'INSERT') THEN 'true' ELSE 'false' END AS ins,
    CASE WHEN HAS_TABLE_PRIVILEGE(u.usename, c.oid, 'UPDATE') THEN 'true' ELSE 'false' END AS upd,
    CASE WHEN HAS_TABLE_PRIVILEGE(u.usename, c.oid, 'DELETE') THEN 'true' ELSE 'false' END AS del,
    CASE
        WHEN HAS_TABLE_PRIVILEGE(u.usename, c.oid, 'SELECT') THEN 'SELECT'
        WHEN HAS_TABLE_PRIVILEGE(u.usename, c.oid, 'INSERT') THEN 'INSERT'
        WHEN HAS_TABLE_PRIVILEGE(u.usename, c.oid, 'UPDATE') THEN 'UPDATE'
        WHEN HAS_TABLE_PRIVILEGE(u.usename, c.oid, 'DELETE') THEN 'DELETE'
    END AS privilege_type
FROM
    pg_user AS u
CROSS JOIN pg_class AS c
INNER JOIN pg_namespace AS n ON n.oid = c.relnamespace
WHERE
    c.relkind IN ('r', 'v')  -- tables and views
    AND n.nspname NOT IN ('pg_catalog', 'information_schema')
    AND (
        HAS_TABLE_PRIVILEGE(u.usename, c.oid, 'SELECT')
        OR HAS_TABLE_PRIVILEGE(u.usename, c.oid, 'INSERT')
        OR HAS_TABLE_PRIVILEGE(u.usename, c.oid, 'UPDATE')
        OR HAS_TABLE_PRIVILEGE(u.usename, c.oid, 'DELETE')
    );
