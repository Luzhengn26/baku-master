# Third Party Dependencies
import pytest


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "current_user": [["UserA"]],
            "revoke_sql": [["REVOKE ALL ON TableA FROM UserA;"]],
            "expected_result_query_log": ["REVOKE ALL ON TableA FROM UserA;"],
            "expected_result_revoked_users": set(["UserA"]),
            "dry_run": False,
        },
        {
            "current_user": [["UserA"]],
            "revoke_sql": [["REVOKE ALL ON TableA FROM UserA;"], ["REVOKE ALL ON TableB FROM UserA;"]],
            "expected_result_query_log": ["REVOKE ALL ON TableA FROM UserA;", "REVOKE ALL ON TableB FROM UserA;"],
            "expected_result_revoked_users": set(["UserA"]),
            "dry_run": False,
        },
        {
            "current_user": [["UserA"]],
            "revoke_sql": [],
            "expected_result_query_log": [],
            "expected_result_revoked_users": set(),
            "dry_run": False,
        },
    ],
)
def test_revoke_users_without_groups(mocker, test_set, manage_user_groups_job, redshift_dwh):
    # Patch self._get_users_in_groups to mimic current cluster groups-users state
    mocker.patch.object(
        manage_user_groups_job,
        "_get_users_not_in_group",
        return_value=test_set["current_user"],
    )

    mocker.patch.object(
        manage_user_groups_job,
        "_get_revoke_ddl",
        return_value=test_set["revoke_sql"],
    )

    # Mock job's Redshift handler
    manage_user_groups_job.handler = redshift_dwh
    # Patch handler's execute method so we could observe whether it was executed
    mocker.patch.object(
        manage_user_groups_job.handler,
        "execute",
        return_value=None,
    )

    query_log, revoked_users = manage_user_groups_job._revoke_users_without_groups(redshift_dwh, test_set["dry_run"])

    # Verify executed queries vs. expected
    assert revoked_users == test_set["expected_result_revoked_users"]
    assert query_log == test_set["expected_result_query_log"]

    # Make sure no query gets executed if dry_run is enabled
    if test_set["dry_run"]:
        assert not manage_user_groups_job.handler.execute.called
