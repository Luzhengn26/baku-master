# Third Party Dependencies
import pytest


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "current_groups_users": {"admins": ["userA"]},
            "desired_groups_users": {"admins": ["userA"]},
            "expected_result_query_log": [],
            "expected_result_added_users": {},
            "dry_run": False,
        },
        {
            "current_groups_users": {"admins": []},
            "desired_groups_users": {"admins": ["userA"]},
            "expected_result_query_log": ["ALTER GROUP admins ADD USER userA;"],
            "expected_result_added_users": {"admins": ["userA"]},
            "dry_run": False,
        },
        {
            "current_groups_users": {"admins": ["userA"]},
            "desired_groups_users": {},
            "expected_result_query_log": [],
            "expected_result_added_users": {},
            "dry_run": False,
        },
        {
            "current_groups_users": {"admins": ["userA", "userB"], "n26_users": []},
            "desired_groups_users": {"admins": ["userA", "userE"], "n26_users": ["userZ"]},
            "expected_result_query_log": [
                "ALTER GROUP admins ADD USER userE;",
                "ALTER GROUP n26_users ADD USER userZ;",
            ],
            "expected_result_added_users": {"admins": ["userE"], "n26_users": ["userZ"]},
            "dry_run": False,
        },
        {
            "current_groups_users": {"admins": []},
            "desired_groups_users": {"admins": ["userA"], "n26_users": ["userZ"]},
            "expected_result_query_log": [
                "ALTER GROUP admins ADD USER userA;",
                "ALTER GROUP n26_users ADD USER userZ;",
            ],
            "expected_result_added_users": {"admins": ["userA"], "n26_users": ["userZ"]},
            "dry_run": False,
        },
    ],
)
def test_add_missing_users_to_groups(mocker, test_set, manage_user_groups_job, redshift_dwh):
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

    query_log, added_users = manage_user_groups_job._add_missing_users_to_groups(
        redshift_dwh, test_set["desired_groups_users"], test_set["dry_run"]
    )

    # Verify executed queries vs. expected
    assert query_log == test_set["expected_result_query_log"]
    assert added_users == test_set["expected_result_added_users"]

    # Make sure no query gets executed if dry_run is enabled
    if test_set["dry_run"]:
        assert not manage_user_groups_job.handler.execute.called
