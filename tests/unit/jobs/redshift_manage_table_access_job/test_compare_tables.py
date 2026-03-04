# Third Party Dependencies
import pytest


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "desired_entity": ["group1"],
            # This one gets quotes upon loading pipeline params during the actual job run
            "desired_tables": {'"public"."tableA"', '"public"."tableB"'},
            "user_group_flag": "GROUP",
            # It's a list in a list because the _get_table_privileges returns an sql set result which is a list of lists
            "current_tables": [["public.tableA"], ["public.tableB"]],
            "grant_tables": set(),
            "revoke_tables": set(),
            "dry_run": False,
        },
        {
            "desired_entity": ["group1"],
            "desired_tables": {'"public"."tableA"', '"public"."tableB"', '"public"."tableC"'},
            "user_group_flag": "GROUP",
            "current_tables": [["public.tableA"], ["public.tableB"]],
            "grant_tables": {'"public"."tableC"'},
            "revoke_tables": set(),
            "dry_run": False,
        },
        {
            "desired_entity": ["group1"],
            "desired_tables": {'"public"."tableA"', '"public"."tableB"'},
            "user_group_flag": "GROUP",
            "current_tables": [["public.tableA"], ["public.tableB"], ["public.tableC"]],
            "grant_tables": set(),
            "revoke_tables": {'"public"."tableC"'},
            "dry_run": False,
        },
        {
            "desired_entity": ["group1"],
            "desired_tables": {'"public"."tableA"', '"public"."tableB"', '"public"."tableD"'},
            "user_group_flag": "GROUP",
            "current_tables": [["public.tableA"], ["public.tableB"], ["public.tableC"]],
            "grant_tables": {'"public"."tableD"'},
            "revoke_tables": {'"public"."tableC"'},
            "dry_run": False,
        },
        {
            "desired_entity": ["user1"],
            "desired_tables": {'"public"."tableA"', '"public"."tableB"'},
            "user_group_flag": "USER",
            "current_tables": [["public.tableA"], ["public.tableB"]],
            "grant_tables": set(),
            "revoke_tables": set(),
            "dry_run": False,
        },
        {
            "desired_entity": ['"public"."user1"'],
            "desired_tables": {'"public"."tableA"', '"public"."tableB"', '"public"."tableC"'},
            "user_group_flag": "USER",
            "current_tables": [["public.tableA"], ["public.tableB"]],
            "grant_tables": {'"public"."tableC"'},
            "revoke_tables": set(),
            "dry_run": False,
        },
        {
            "desired_entity": ["user1"],
            "desired_tables": {'"public"."tableA"', '"public"."tableB"'},
            "user_group_flag": "USER",
            "current_tables": [["public.tableA"], ["public.tableB"], ["public.tableC"]],
            "grant_tables": set(),
            "revoke_tables": {'"public"."tableC"'},
            "dry_run": False,
        },
        {
            "desired_entity": ["user1"],
            "desired_tables": {'"public"."tableA"', '"public"."tableB"', '"public"."tableD"'},
            "user_group_flag": "USER",
            "current_tables": [["public.tableA"], ["public.tableB"], ["public.tableC"]],
            "grant_tables": {'"public"."tableD"'},
            "revoke_tables": {'"public"."tableC"'},
            "dry_run": False,
        },
    ],
)
def test_compare_tables(mocker, test_set, manage_table_access_job, redshift_dwh):
    manage_table_access_job.handler = redshift_dwh
    mocker.patch.object(
        manage_table_access_job,
        "_get_table_privileges",
        return_value=test_set["current_tables"],
    )
    mocker.patch.object(
        manage_table_access_job.handler,
        "execute",
        return_value=None,
    )
    revoke_tables, grant_tables = manage_table_access_job._compare_tables(
        test_set["desired_entity"], test_set["desired_tables"], test_set["user_group_flag"]
    )
    assert grant_tables == test_set["grant_tables"]
    assert revoke_tables == test_set["revoke_tables"]
