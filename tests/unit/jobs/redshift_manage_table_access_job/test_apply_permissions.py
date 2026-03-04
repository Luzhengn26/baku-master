# Third Party Dependencies
import pytest


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "desired_group_table_mapping": {"group1": ['"public"."tableA"', '"public"."tableC"']},
            # Intentionally not quoting as quote uniforming will be taken care of in the _compare_tables function
            "current_group_table_mapping": {"group1": ["public.tableA", "public.tableB"]},
            "user_group_flag": "GROUP",
            "revoke_tables": {'"public"."tableB"'},
            "grant_tables": {'"public"."tableC"'},
            "grant_query_log": ['GRANT SELECT ON TABLE "public"."tableC" TO GROUP group1 ;'],
            "revoke_query_log": ['REVOKE ALL ON TABLE "public"."tableB" FROM GROUP group1 ;'],
            "dry_run": False,
            "schemas_exempt_from_revokes": [],
        },
        {
            "desired_group_table_mapping": {"group1": ['"public"."tableA"', '"public"."tableC"']},
            "current_group_table_mapping": {"group1": ['"public"."tableA"']},
            "user_group_flag": "GROUP",
            "revoke_tables": set(),
            "grant_tables": {'"public"."tableC"'},
            "grant_query_log": ['GRANT SELECT ON TABLE "public"."tableC" TO GROUP group1 ;'],
            "revoke_query_log": [],
            "dry_run": False,
            "schemas_exempt_from_revokes": [],
        },
        {
            "desired_group_table_mapping": {"group1": ["public.tableA"]},
            "current_group_table_mapping": {"group1": ["public.tableA", "public.tableC"]},
            "user_group_flag": "GROUP",
            "revoke_tables": {'"public"."tableC"'},
            "grant_tables": set(),
            "grant_query_log": [],
            "revoke_query_log": ['REVOKE ALL ON TABLE "public"."tableC" FROM GROUP group1 ;'],
            "dry_run": False,
            "schemas_exempt_from_revokes": [],
        },
        {
            "desired_user_table_mapping": {"user1": ['"public"."tableA"', '"public"."tableC"']},
            "current_user_table_mapping": {"user1": ['"public"."tableA"', '"public"."tableB"']},
            "user_group_flag": "USER",
            "revoke_tables": {'"public"."tableB"'},
            "grant_tables": {'"public"."tableC"'},
            "grant_query_log": ['GRANT SELECT ON TABLE "public"."tableC" TO user1 ;'],
            "revoke_query_log": ['REVOKE ALL ON TABLE "public"."tableB" FROM user1 ;'],
            "dry_run": False,
            "schemas_exempt_from_revokes": [],
        },
        {
            "desired_user_table_mapping": {"user1": ['"public"."tableA"']},
            "current_user_table_mapping": {"user1": ['"public"."tableA"']},
            "user_group_flag": "USER",
            "revoke_tables": set(),
            "grant_tables": {'"public"."tableC"'},
            "grant_query_log": ['GRANT SELECT ON TABLE "public"."tableC" TO user1 ;'],
            "revoke_query_log": [],
            "dry_run": False,
            "schemas_exempt_from_revokes": [],
        },
        {
            "desired_user_table_mapping": {"user1": ['"public.tableA"']},
            "current_user_table_mapping": {"user1": ['"public.tableA"', '"public.tableC"']},
            "user_group_flag": "USER",
            "revoke_tables": {'"public"."tableC"'},
            "grant_tables": set(),
            "grant_query_log": [],
            "revoke_query_log": ['REVOKE ALL ON TABLE "public"."tableC" FROM user1 ;'],
            "dry_run": False,
            "schemas_exempt_from_revokes": [],
        },
        # Test schema qualifying for managing revokes and grants
        {
            "desired_user_table_mapping": {"user1": ['"dbt_pii"."tableA"']},
            "current_user_table_mapping": {"user1": ['"dbt_pii"."tableA"', '"dbt_pii"."tableC"']},
            "user_group_flag": "USER",
            "revoke_tables": {'"dbt_pii"."tableC"'},
            "grant_tables": set(),
            "grant_query_log": [],
            "revoke_query_log": ['REVOKE ALL ON TABLE "dbt_pii"."tableC" FROM user1 ;'],
            "dry_run": False,
            "schemas_exempt_from_revokes": [],
        },
        # Test exempt schema - USER - no revoke should happen for
        {
            "desired_user_table_mapping": {"user1": ['"dbt_pii"."tableA"']},
            "current_user_table_mapping": {"user1": ['"dbt_pii"."tableA"', '"geneva_pii"."tableC"']},
            "user_group_flag": "USER",
            "revoke_tables": {'"geneva_pii"."tableC"'},
            "grant_tables": set(),
            "grant_query_log": [],
            "revoke_query_log": [],
            "dry_run": False,
            "schemas_exempt_from_revokes": ["geneva_pii"],
        },
    ],
)
def test_apply_permissions(mocker, test_set, manage_table_access_job, redshift_dwh):
    manage_table_access_job.handler = redshift_dwh
    manage_table_access_job.dry_run = test_set["dry_run"]
    manage_table_access_job.schema_name = [
        "dbt_intermediate",
        "dbt_tcs",
        "dbt_data_science_pii",
        "dbt_teleperformance",
        "dbt_pii",
        "dbt_bank_pii",
        "dbt_webhelp",
        "dbt_regulatory_reporting_pii",
        "dbt_staging",
        "dbt_statutory_reporting_pii",
        "etl_reporting",
        "etl_reporting_depr",
        "geneva_statutory_reporting_pii",
        "geneva_pii",
        "private",
        "zurich_bank_pii",
        "zurich_intermediate",
        "zurich_pii",
    ]
    manage_table_access_job.schemas_exempt_from_revokes = test_set["schemas_exempt_from_revokes"]

    mocker.patch.object(
        manage_table_access_job,
        "_compare_tables",
        return_value=[test_set["revoke_tables"], test_set["grant_tables"]],
    )
    mocker.patch.object(
        manage_table_access_job.handler,
        "execute",
        return_value=None,
    )
    if test_set["user_group_flag"] == "GROUP":
        grant_query_log, revoke_query_log = manage_table_access_job._apply_permissions(
            test_set["desired_group_table_mapping"], "GROUP"
        )
    else:
        grant_query_log, revoke_query_log = manage_table_access_job._apply_permissions(
            test_set["desired_user_table_mapping"], "USER"
        )

    assert grant_query_log == test_set["grant_query_log"]
    assert revoke_query_log == test_set["revoke_query_log"]
