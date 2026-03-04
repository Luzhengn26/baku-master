-- Create admin schema and views for group permissions testing
CREATE SCHEMA IF NOT EXISTS admin;
CREATE SCHEMA IF NOT EXISTS public;

-- Create base tables for testing group permissions
CREATE TABLE IF NOT EXISTS admin.group_test_table_1 (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100)
);

CREATE TABLE IF NOT EXISTS admin.group_test_table_2 (
    id SERIAL PRIMARY KEY,
    value INTEGER
);

CREATE TABLE IF NOT EXISTS public.group_public_table (
    id SERIAL PRIMARY KEY,
    data TEXT
);

-- Create schemas that should be excluded (if they don't already exist)
CREATE SCHEMA IF NOT EXISTS dbt;
CREATE SCHEMA IF NOT EXISTS geneva;
CREATE SCHEMA IF NOT EXISTS dbt_test_empty;
CREATE SCHEMA IF NOT EXISTS salesforce_exports;
CREATE SCHEMA IF NOT EXISTS dev_test;
CREATE SCHEMA IF NOT EXISTS test_depr;

CREATE TABLE IF NOT EXISTS dbt.group_excluded_table (id SERIAL PRIMARY KEY);
CREATE TABLE IF NOT EXISTS geneva.group_excluded_table (id SERIAL PRIMARY KEY);

-- Create test groups (roles) if they don't exist
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'test_group_with_permissions') THEN
        CREATE ROLE test_group_with_permissions;
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'test_group_no_permissions') THEN
        CREATE ROLE test_group_no_permissions;
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'test_group_mixed_permissions') THEN
        CREATE ROLE test_group_mixed_permissions;
    END IF;
END
$$;

-- Grant permissions to test groups
GRANT SELECT ON admin.group_test_table_1 TO test_group_with_permissions;
GRANT SELECT ON admin.group_test_table_2 TO test_group_with_permissions;
GRANT SELECT, INSERT ON public.group_public_table TO test_group_with_permissions;

-- Mixed permissions group (some in excluded schemas)
GRANT SELECT ON admin.group_test_table_1 TO test_group_mixed_permissions;
GRANT SELECT ON dbt.group_excluded_table TO test_group_mixed_permissions;

-- Create the admin.v_get_tbl_priv_by_group view to mimic Redshift's structure
-- This view matches the Redshift system view used for querying table-level privileges by group
CREATE OR REPLACE VIEW admin.v_get_tbl_priv_by_group AS
SELECT
    r.rolname AS groupname,
    n.nspname AS schemaname,
    c.relname AS object,
    c.relkind AS objecttype,
    CASE WHEN HAS_TABLE_PRIVILEGE(r.rolname, c.oid, 'SELECT') THEN 'true' ELSE 'false' END AS sel,
    CASE WHEN HAS_TABLE_PRIVILEGE(r.rolname, c.oid, 'INSERT') THEN 'true' ELSE 'false' END AS ins,
    CASE WHEN HAS_TABLE_PRIVILEGE(r.rolname, c.oid, 'UPDATE') THEN 'true' ELSE 'false' END AS upd,
    CASE WHEN HAS_TABLE_PRIVILEGE(r.rolname, c.oid, 'DELETE') THEN 'true' ELSE 'false' END AS del,
    CASE
        WHEN HAS_TABLE_PRIVILEGE(r.rolname, c.oid, 'SELECT') THEN 'SELECT'
        WHEN HAS_TABLE_PRIVILEGE(r.rolname, c.oid, 'INSERT') THEN 'INSERT'
        WHEN HAS_TABLE_PRIVILEGE(r.rolname, c.oid, 'UPDATE') THEN 'UPDATE'
        WHEN HAS_TABLE_PRIVILEGE(r.rolname, c.oid, 'DELETE') THEN 'DELETE'
    END AS privilege_type
FROM
    pg_roles AS r
CROSS JOIN pg_class AS c
INNER JOIN pg_namespace AS n ON n.oid = c.relnamespace
WHERE
    c.relkind IN ('r', 'v')  -- tables and views
    AND n.nspname NOT IN ('pg_catalog', 'information_schema')
    AND NOT r.rolsuper  -- exclude superusers
    AND r.rolcanlogin = false  -- only roles (groups), not users
    AND (
        HAS_TABLE_PRIVILEGE(r.rolname, c.oid, 'SELECT')
        OR HAS_TABLE_PRIVILEGE(r.rolname, c.oid, 'INSERT')
        OR HAS_TABLE_PRIVILEGE(r.rolname, c.oid, 'UPDATE')
        OR HAS_TABLE_PRIVILEGE(r.rolname, c.oid, 'DELETE')
    );
