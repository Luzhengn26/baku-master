# Third Party Dependencies
import pytest


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "desired_group_table_mapping": {"group1": ["tableA", "tableC"]},
            "current_group_table_mapping": {"group1": ["tableA", "tableB"]},
            "user_group_flag": "GROUP",
            "revoke_tables": {"tableB"},
            "grant_tables": {"tableC"},
            "grant_query_log": ["GRANT SELECT ON TABLE tableC TO GROUP group1 ;"],
            "revoke_query_log": ["REVOKE ALL ON TABLE tableB FROM GROUP group1 ;"],
            "dry_run": False,
        },
        {
            "desired_group_table_mapping": {"group1": ["tableA", "tableC"]},
            "current_group_table_mapping": {"group1": ["tableA"]},
            "user_group_flag": "GROUP",
            "revoke_tables": set(),
            "grant_tables": {"tableC"},
            "grant_query_log": ["GRANT SELECT ON TABLE tableC TO GROUP group1 ;"],
            "revoke_query_log": [],
            "dry_run": False,
        },
        {
            "desired_group_table_mapping": {"group1": ["tableA"]},
            "current_group_table_mapping": {"group1": ["tableA", "tableC"]},
            "user_group_flag": "GROUP",
            "revoke_tables": {"tableC"},
            "grant_tables": set(),
            "grant_query_log": [],
            "revoke_query_log": ["REVOKE ALL ON TABLE tableC FROM GROUP group1 ;"],
            "dry_run": False,
        },
        {
            "desired_user_table_mapping": {"user1": ["tableA", "tableC"]},
            "current_user_table_mapping": {"user1": ["tableA", "tableB"]},
            "user_group_flag": "USER",
            "revoke_tables": {"tableB"},
            "grant_tables": {"tableC"},
            "grant_query_log": ["GRANT SELECT ON TABLE tableC TO user1 ;"],
            "revoke_query_log": ["REVOKE ALL ON TABLE tableB FROM user1 ;"],
            "dry_run": False,
        },
        {
            "desired_user_table_mapping": {"user1": ["tableA", "tableC"]},
            "current_user_table_mapping": {"user1": ["tableA"]},
            "user_group_flag": "USER",
            "revoke_tables": set(),
            "grant_tables": {"tableC"},
            "grant_query_log": ["GRANT SELECT ON TABLE tableC TO user1 ;"],
            "revoke_query_log": [],
            "dry_run": False,
        },
        {
            "desired_user_table_mapping": {"user1": ["tableA"]},
            "current_user_table_mapping": {"user1": ["tableA", "tableC"]},
            "user_group_flag": "USER",
            "revoke_tables": {"tableC"},
            "grant_tables": set(),
            "grant_query_log": [],
            "revoke_query_log": ["REVOKE ALL ON TABLE tableC FROM user1 ;"],
            "dry_run": False,
        },
        # Test schema qualifying for managing revokes and grants
        {
            "desired_user_table_mapping": {"user1": ["dbt_pii.tableA"]},
            "current_user_table_mapping": {"user1": ["dbt_pii.tableA", "dbt_pii.tableC"]},
            "user_group_flag": "USER",
            "revoke_tables": {"dbt_pii.tableC"},
            "grant_tables": set(),
            "grant_query_log": [],
            "revoke_query_log": ["REVOKE ALL ON TABLE dbt_pii.tableC FROM user1 ;"],
            "dry_run": False,
        },
        # Test exempt schema - no revoke should happen
        {
            "desired_user_table_mapping": {"user1": ["dbt_pii.tableA"]},
            "current_user_table_mapping": {"user1": ["dbt_pii.tableA", "dbt_tcs.tableC"]},
            "user_group_flag": "USER",
            "revoke_tables": {},
            "grant_tables": set(),
            "grant_query_log": [],
            "revoke_query_log": [],
            "dry_run": False,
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
    manage_table_access_job.schemas_exempt_from_revokes = [
        "dbt_intermediate",
        "dbt_tcs",
        "dbt_data_science_pii",
        "dbt_teleperformance",
        "dbt_webhelp",
        "dbt_staging",
        "etl_reporting_depr",
        "geneva_statutory_reporting_pii",
        "zurich_bank_pii",
        "zurich_intermediate",
        "zurich_pii",
        "dbt",
    ]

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
