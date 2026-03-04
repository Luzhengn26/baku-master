# Third Party Dependencies
import pytest


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "desired_table_mapping": {"group1": {"identity_type": "GROUP", "tables": ["public.tableA"]}},
            # At the beginning of the job, we quote the table names for uniformity
            "expected_groups_tables": {"group1": ['"public"."tableA"']},
            "expected_user_tables": {},
            "dry_run": False,
        },
        # Mix and mash quoting styles
        {
            "desired_table_mapping": {
                "group1": {"identity_type": "GROUP", "tables": ['"public".tableA', "public.tableB"]},
                "group2": {"identity_type": "GROUP", "tables": ["public.tableA", 'public."tableC"']},
            },
            "expected_groups_tables": {
                "group1": ['"public"."tableA"', '"public"."tableB"'],
                "group2": ['"public"."tableA"', '"public"."tableC"'],
            },
            "expected_user_tables": {},
            "dry_run": False,
        },
        {
            "desired_table_mapping": {"user1": {"identity_type": "USER", "tables": ["public.tableA"]}},
            "expected_groups_tables": {},
            "expected_user_tables": {"user1": ['"public"."tableA"']},
            "dry_run": False,
        },
        {
            "desired_table_mapping": {
                "user1": {"identity_type": "USER", "tables": ["public.tableA", "public.tableB"]},
                "user2": {"identity_type": "USER", "tables": ["public.tableC", "public.tableB"]},
            },
            "expected_groups_tables": {},
            "expected_user_tables": {
                "user1": ['"public"."tableA"', '"public"."tableB"'],
                "user2": ['"public"."tableC"', '"public"."tableB"'],
            },
            "dry_run": False,
        },
        {
            "desired_table_mapping": {
                "user1": {"identity_type": "USER", "tables": ["public.tableA", "public.tableB"]},
                "group1": {"identity_type": "GROUP", "tables": ["public.tableC", "public.tableB"]},
            },
            "expected_groups_tables": {"group1": ['"public"."tableC"', '"public"."tableB"']},
            "expected_user_tables": {"user1": ['"public"."tableA"', '"public"."tableB"']},
            "dry_run": False,
        },
    ],
)
def test_get_desired_mapping(mocker, test_set, manage_table_access_job, redshift_dwh):
    # Mock job's desired_table_mapping
    manage_table_access_job.desired_table_mapping = test_set["desired_table_mapping"]
    # Mock job's Redshift handler
    manage_table_access_job.handler = redshift_dwh
    # Patch handler's execute method so we could observe whether it was executed
    mocker.patch.object(
        manage_table_access_job.handler,
        "execute",
        return_value=None,
    )
    user_table, group_table = manage_table_access_job._get_desired_mapping()
    # Verify executed queries vs. expected
    assert user_table == test_set["expected_user_tables"]
    assert group_table == test_set["expected_groups_tables"]
