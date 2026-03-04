# Third Party Dependencies
import pytest


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "desired_groups": {"group1"},
            "current_groups": {"group1", "group2"},
            "created_groups": [],
            "created_group_query_log": [],
            "chunk": [["REVOKE ALL ON TableA FROM group2;"]],
            "revoked_groups": ["group2"],
            "revoked_group_query_log": ["REVOKE ALL ON TableA FROM group2;"],
            "dry_run": False,
        },
        {
            "desired_groups": {"group1", "group2"},
            "current_groups": {"group1"},
            "created_groups": ["group2"],
            "created_group_query_log": ["CREATE GROUP group2;"],
            "chunk": [[]],
            "revoked_groups": [],
            "revoked_group_query_log": [],
            "dry_run": False,
        },
        {
            "desired_groups": {"group1", "group2"},
            "current_groups": {"group1", "group3"},
            "created_groups": ["group2"],
            "created_group_query_log": ["CREATE GROUP group2;"],
            "chunk": [["REVOKE ALL ON TableA FROM group3;"]],
            "revoked_groups": ["group3"],
            "revoked_group_query_log": ["REVOKE ALL ON TableA FROM group3;"],
            "dry_run": False,
        },
    ],
)
def test_group_actions(mocker, test_set, manage_table_access_job, redshift_dwh):
    # Patch self._get_groups to mimic current cluster group state
    mocker.patch.object(
        manage_table_access_job,
        "_get_cluster_groups",
        return_value=test_set["current_groups"],
    )
    mocker.patch.object(
        manage_table_access_job,
        "_get_group_revoke_ddl",
        return_value=test_set["chunk"],
    )
    manage_table_access_job.handler = redshift_dwh
    manage_table_access_job.dry_run = test_set["dry_run"]
    manage_table_access_job.schema_name = [
        "dbt_pii",
        "dbt_bank_pii",
        "dbt_regulatory_reporting_pii",
        "etl_reporting",
        "geneva_pii",
        "private",
    ]
    mocker.patch.object(
        manage_table_access_job.handler,
        "execute",
        return_value=None,
    )
    create_group, revoke_group = manage_table_access_job._compare_groups(
        test_set["desired_groups"], test_set["current_groups"]
    )
    create_group_query_log, created_groups = manage_table_access_job._create_missing_redshift_groups(create_group)
    revoke_group_query_log, revoked_groups = manage_table_access_job._revoke_groups_access(revoke_group)
    assert created_groups == test_set["created_groups"]
    assert revoked_groups == test_set["revoked_groups"]
    assert revoke_group_query_log == test_set["revoked_group_query_log"]
    assert create_group_query_log == test_set["created_group_query_log"]
