-- from https://github.com/n26/data-engineering-tools/blob/master/automation/limit-transaction-lifetime/pg-install-lrt.sql

CREATE SCHEMA IF NOT EXISTS prov_external;

CREATE OR REPLACE
FUNCTION prov_external.terminate_long_running_sessions(
    time_limit      integer DEFAULT 60,
    exclude_users   text    DEFAULT NULL
)
RETURNS TABLE (
    result      integer,    -- 1: terminated (safe to continue) | 0: could not terminate (there are still queries running)
    version     integer,    -- Version of this function
    message     text        -- For logging purposes
)
LANGUAGE plpgsql
SECURITY DEFINER
AS $BODY$

/*
    Function to terminate all long running transactions.
        time_limit      -   Maximum desired durantion of an active session (in seconds)
        exclude_users   -   String list of usernames to
    In addition to the usernames provided in the `exclude_users` arguments, all roles
    marked as `data_migrators` in the table `prov_level_0.roles` will be treated as
    exceptions in this process. The session through which the functions is being
    run is naturally excluded as well.
    The function returns 1 if all long running transactions could be terminated,
    0 if some sessions could not be terminated (because owned by users specified
    in the exclusion list, or users marked as data migrators or because the ter-
    mination command failed for some other technical reasons).
    In addition to the exit code, the functions also returns a stringified list of
    queries that could or could not be terminated with their individual exit code.
    In this case, an exit code `-1` signals that the query could not be terminated
    due to exclusion.
*/

DECLARE

    queries                 jsonb;
    version                 integer := 1;

    excluded_users_array    text[] := string_to_array(
        regexp_replace(exclude_users, '\s+', '', 'g'), ',');

BEGIN

    -- Sanity check on the provided time limit
    IF time_limit < 60 THEN
        RAISE EXCEPTION 'Invalid value for time_limit parameter: %', time_limit;
    END IF;

    /*
    Check if there are long running transactions owned by the data migrators.
    Those sessions cannot be terminated and state (0) is returned.
    */

    SELECT jsonb_agg(
        jsonb_build_object(
            'terminated',  -1,
            'query',       psa.query,
            'user',        psa.usename,
            'xact_start', to_char(xact_start::timestamp at time zone 'UTC', 'YYYY-MM-DD HH24:MI:SS+00'),
            'query_start', to_char(query_start::timestamp at time zone 'UTC', 'YYYY-MM-DD HH24:MI:SS+00')
        )
    ) INTO queries
      FROM pg_stat_activity psa
     WHERE psa.pid != pg_backend_pid()
       AND (    psa.usename = SESSION_USER::text
                OR psa.usename LIKE '%_migration'
                OR psa.usename = ANY(excluded_users_array)
     ) AND now() - psa.xact_start >= (interval '1 second') * time_limit
       AND psa.query NOT ILIKE 'VACUUM %'
       AND psa.state != 'idle';

    IF jsonb_array_length(queries) > 0 THEN
        RETURN QUERY
            SELECT 0, version, queries::text;
        RETURN;
    END IF;

    /*
    No long running transactions owned by data migrators:
        safe to terminate all long-running backends (if any).
    */

    SELECT jsonb_agg(
        jsonb_build_object(
            'terminated',  pg_terminate_backend(psa.pid)::integer,
            'query',       psa.query,
            'user',        psa.usename,
            'xact_start', to_char(xact_start::timestamp at time zone 'UTC', 'YYYY-MM-DD HH24:MI:SS+00'),
            'query_start', to_char(query_start::timestamp at time zone 'UTC', 'YYYY-MM-DD HH24:MI:SS+00')
        )
    ) INTO queries
      FROM pg_stat_activity psa
     WHERE psa.pid != pg_backend_pid()
       AND now() - psa.xact_start >= (interval '1 second') * time_limit
       AND psa.state != 'idle';

    RETURN QUERY
        SELECT COALESCE(min(c)::integer, 1), version, queries::text
          FROM (SELECT jsonb_array_elements(queries)->>'terminated' AS c) t;

END
$BODY$;

-- noqa:disable=all
CREATE FUNCTION prov_external.grant_privileges_to_baku(service text) RETURNS void AS $$
BEGIN
  EXECUTE format('GRANT USAGE ON SCHEMA prov_external TO %s_baku_bl_sr',
                 service, service);
  EXECUTE format('GRANT EXECUTE ON FUNCTION prov_external.terminate_long_running_sessions'
                 '(integer, text) TO %s_baku_bl_sr',
                 service, service);
END;
$$ LANGUAGE plpgsql;
-- noqa:enable=all

SELECT prov_external.grant_privileges_to_baku('test');

DROP FUNCTION prov_external.grant_privileges_to_baku(text);
