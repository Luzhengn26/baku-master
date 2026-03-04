# Third Party Dependencies
import pytest


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "current_groups_users": {"admins": ["userA"]},
            "desired_groups_users": {"admins": ["userA"]},
            "expected_result_query_log": [],
            "expected_result_dropped_users": {},
            "dry_run": False,
        },
        {
            "current_groups_users": {},
            "desired_groups_users": {"admins": ["userA"]},
            "expected_result_query_log": [],
            "expected_result_dropped_users": {},
            "dry_run": False,
        },
        {
            "current_groups_users": {"admins": ["userA"]},
            "desired_groups_users": {},
            "expected_result_query_log": ["ALTER GROUP admins DROP USER userA;"],
            "expected_result_dropped_users": {"admins": ["userA"]},
            "dry_run": False,
        },
        {
            "current_groups_users": {"admins": ["userA", "userB", "userC"]},
            "desired_groups_users": {"admins": ["userA"], "readers": ["userZ"]},
            "expected_result_query_log": ["ALTER GROUP admins DROP USER userB;", "ALTER GROUP admins DROP USER userC;"],
            "expected_result_dropped_users": {"admins": ["userB", "userC"]},
            "dry_run": False,
        },
        {
            "current_groups_users": {"admins": ["userA", "userB", "userC"]},
            "desired_groups_users": {"admins": ["userA"], "readers": ["userZ"]},
            "expected_result_query_log": ["ALTER GROUP admins DROP USER userB;", "ALTER GROUP admins DROP USER userC;"],
            "expected_result_dropped_users": {"admins": ["userB", "userC"]},
            "dry_run": True,
        },
        {
            "current_groups_users": {"metabase": ["userA", "userB", "userC"]},
            "desired_groups_users": {"admins": ["userA"], "readers": ["userZ"]},
            "expected_result_query_log": [
                "ALTER GROUP metabase DROP USER userA;",
                "ALTER GROUP metabase DROP USER userB;",
                "ALTER GROUP metabase DROP USER userC;",
            ],
            "expected_result_dropped_users": {"metabase": ["userA", "userB", "userC"]},
            "dry_run": False,
        },
    ],
)
def test_drop_undefined_users_from_groups(mocker, test_set, manage_user_groups_job, redshift_dwh):
    # Patch self._get_users_in_groups to mimic current cluster groups-users state
    mocker.patch.object(
        manage_user_groups_job,
        "_get_users_in_groups",
        return_value=test_set["current_groups_users"],
    )

    # Mock job's Redshift handler
    manage_user_groups_job.handler = redshift_dwh
    # Patch handler's execute method so we could observe whether it was executed
    mocker.patch.object(
        manage_user_groups_job.handler,
        "execute",
        return_value=None,
    )

    query_log, dropped_users = manage_user_groups_job._drop_undefined_users_from_groups(
        redshift_dwh, test_set["desired_groups_users"], test_set["dry_run"]
    )

    # Verify executed queries vs. expected
    assert query_log == test_set["expected_result_query_log"]
    assert dropped_users == test_set["expected_result_dropped_users"]

    # Make sure no query gets executed if dry_run is enabled
    if test_set["dry_run"]:
        assert not manage_user_groups_job.handler.execute.called
